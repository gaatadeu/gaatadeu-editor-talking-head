"""PASSO 1 — prepara o vídeo principal de um projeto.

Uso: python3 motor/preparar.py <projeto> <video_original> [--modelo medium] [--pular-recorte] [--pular-transcricao]

Gera dentro de projetos/<projeto>/:
  principal_1080.mp4  vídeo em 1080x1920 / 30 fps (o original não é alterado)
  audio16k.wav        áudio mono 16 kHz para a transcrição
  mascara.mkv         recorte do apresentador (alpha em tons de cinza), via Robust Video Matting
  palavras.json       transcrição com tempo por palavra [{w, s, e}]
  transcricao.txt     transcrição por frase, para revisar
  plano.json          plano de edição inicial (enquadramento calculado; cenas vazias)
"""
import subprocess, sys, time, wave
import numpy as np
from comum import (W, H, FPS, MODELO_RVM, URL_RVM, PADRAO, FUNDO_ESCRITORIO, pasta_projeto, ler_json,
                   salvar_json, duracao)


def converter(orig, pasta):
    out = pasta / 'principal_1080.mp4'
    print('convertendo para 1080x1920 / 30 fps...', flush=True)
    vf = f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(orig), '-vf', vf, '-c:v', 'libx264', '-crf', '14',
                    '-preset', 'medium', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', str(out)], check=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(out), '-vn', '-ac', '1', '-ar', '16000',
                    str(pasta / 'audio16k.wav')], check=True)
    return out


def recortar(pasta):
    import onnxruntime as ort
    if not MODELO_RVM.exists():
        MODELO_RVM.parent.mkdir(exist_ok=True)
        subprocess.run(['curl', '-sSfL', '-o', str(MODELO_RVM), URL_RVM], check=True)
    sess = ort.InferenceSession(str(MODELO_RVM), providers=['CPUExecutionProvider'])
    rec = [np.zeros([1, 1, 1, 1], np.float32)] * 4
    dr = np.array([0.25], np.float32)
    rd = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', str(pasta / 'principal_1080.mp4'), '-f', 'rawvideo',
                           '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    wr = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-c:v', 'ffv1', '-pix_fmt', 'gray', str(pasta / 'mascara.mkv')],
                          stdin=subprocess.PIPE)
    total = int(duracao(pasta / 'principal_1080.mp4') * FPS)
    n, t0 = 0, time.time()
    while True:
        buf = rd.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        x = np.frombuffer(buf, np.uint8).reshape(H, W, 3).transpose(2, 0, 1)[None].astype(np.float32) / 255
        _, pha, *rec = sess.run(None, {'src': x, 'r1i': rec[0], 'r2i': rec[1], 'r3i': rec[2], 'r4i': rec[3],
                                       'downsample_ratio': dr})
        wr.stdin.write((pha[0, 0] * 255).clip(0, 255).astype(np.uint8).tobytes())
        n += 1
        if n % 150 == 0:
            v = n / (time.time() - t0)
            print(f'recorte: {n}/{total} quadros ({v:.1f} q/s, faltam ~{(total - n) / v / 60:.0f} min)', flush=True)
    wr.stdin.close(); wr.wait()
    print('recorte pronto:', n, 'quadros', flush=True)


def transcrever(pasta, modelo):
    from faster_whisper import WhisperModel
    print(f'transcrevendo com o modelo {modelo}...', flush=True)
    m = WhisperModel(modelo, device='cpu', compute_type='int8')
    wf = wave.open(str(pasta / 'audio16k.wav'))
    a = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    segs, _ = m.transcribe(a, language='pt', word_timestamps=True, vad_filter=False, beam_size=5)
    palavras, linhas = [], []
    for s in segs:
        for w in s.words:
            palavras.append({'w': w.word.strip(), 's': round(w.start, 2), 'e': round(w.end, 2)})
        linhas.append(f'[{s.start:6.2f}-{s.end:6.2f}] {s.text.strip()}')
        print(linhas[-1], flush=True)
    salvar_json(pasta / 'palavras.json', palavras)
    (pasta / 'transcricao.txt').write_text('\n'.join(linhas) + '\n', encoding='utf-8')


def enquadramento(pasta):
    """Mede o recorte e calcula quanto descer/mover o apresentador para bater com os vídeos de referência:
    topo da cabeça em ~45% da altura, corpo centralizado e braços inteiros."""
    cap = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(pasta / 'mascara.mkv'), '-vf', 'fps=1', '-f', 'rawvideo',
                          '-pix_fmt', 'gray', '-'], capture_output=True).stdout
    q = np.frombuffer(cap, np.uint8).reshape(-1, H, W)
    topos, centros, larguras = [], [], []
    for m in q:
        linhas = np.where((m > 128).sum(1) > 20)[0]
        if not len(linhas):
            continue
        topos.append(linhas[0])
        meio = m[min(H - 1, linhas[0] + 900)] > 128   # linha na altura do peito
        xs = np.where(meio)[0]
        if len(xs):
            centros.append((xs[0] + xs[-1]) / 2); larguras.append(xs[-1] - xs[0])
    topo = float(np.median(topos)); cx = float(np.median(centros)) if centros else W / 2
    alvo = PADRAO['topo_cabeca'] * H
    ap = {'desce_px': int(round(alvo - topo)), 'centro_zoom_y': int(round(alvo + 200)),
          'desloca_px_x': int(round(W / 2 - cx)) if abs(W / 2 - cx) > 20 else 0}
    larg = float(np.median(larguras)) if larguras else 0
    print(f'enquadramento: topo da cabeça em {topo:.0f}px -> {alvo:.0f}px; centro x {cx:.0f}; '
          f'largura do corpo {larg / W:.0%} da tela', flush=True)
    if larg > 0.92 * W:
        print('ATENÇÃO: o corpo ocupa quase toda a largura; confira se os braços aparecem inteiros.', flush=True)
    return ap


def plano_inicial(pasta, ap):
    p = ler_json(pasta / 'plano.json', {}) or {}
    p.update({'titulo': p.get('titulo', pasta.name), 'principal': 'principal_1080.mp4', 'mascara': 'mascara.mkv',
              'palavras': 'palavras.json', 'trilha': p.get('trilha', 'audio/trilha.mp3'),
              'fundo_escritorio': FUNDO_ESCRITORIO, 'pasta_fundos': 'fundos', 'apresentador': ap})
    for k, v in {'correcoes': {}, 'hook': {'linhas': [], 'ate_palavra': 12},
                 'cenas': [{'de': 0, 'clip': 'escritorio'}], 'zooms': [], 'destaques': [],
                 'cta': {'texto': ['COMENTA:', '“QUERO”'], 'de': None},
                 'volume_trilha': PADRAO['volume_trilha'], 'trilha_inicio': PADRAO['trilha_inicio']}.items():
        p.setdefault(k, v)
    salvar_json(pasta / 'plano.json', p)


if __name__ == '__main__':
    pasta = pasta_projeto(sys.argv[1]); pasta.mkdir(parents=True, exist_ok=True)
    orig = sys.argv[2]
    modelo = sys.argv[sys.argv.index('--modelo') + 1] if '--modelo' in sys.argv else 'medium'
    converter(orig, pasta)
    if '--pular-recorte' not in sys.argv:
        recortar(pasta)
    if '--pular-transcricao' not in sys.argv:
        transcrever(pasta, modelo)
    plano_inicial(pasta, enquadramento(pasta))
    print('PASSO 1 PRONTO', pasta, flush=True)
