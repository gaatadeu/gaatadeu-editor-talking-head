"""PASSO 2 — analisa os vídeos de fundo para escolher os takes.

Uso: python3 motor/folhas.py <projeto>
Gera em projetos/<projeto>/:
  folhas/NN.jpg   folha de contato com 12 quadros e o segundo de cada um (para escolher o trecho de cada cena)
  thumbs/NN.jpg   miniatura vertical 180x320 de cada vídeo (usada no painel)
  clips.json      [{cod, arquivo, dur, largura, altura, orientacao}]
Depois de olhar as folhas, preencha "desc" de cada clip em clips.json (o que aparece e em que segundos):
é o que o painel mostra ao trocar o fundo de uma cena.
"""
import os, subprocess, sys
from comum import pasta_projeto, duracao, tamanho, ler_json, salvar_json, FUNDO_ESCRITORIO


def miniatura(src, t, out, w=180, h=320):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.2f}', '-i', str(src), '-frames:v', '1', '-vf',
                    f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}', '-q:v', '4', str(out)],
                   check=True)


def folha(src, dur, out):
    n = 12
    vf = (f"fps={n / max(dur, 0.5):.4f},scale=240:-2,"
          f"drawtext=text='%{{pts\\:hms}}':x=6:y=6:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6,tile=6x2")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(src), '-vf', vf, '-frames:v', '1', '-q:v', '4', str(out)],
                   check=True)


if __name__ == '__main__':
    pasta = pasta_projeto(sys.argv[1])
    for d in ('folhas', 'thumbs'):
        (pasta / d).mkdir(exist_ok=True)
    antigos = {c['cod']: c for c in ler_json(pasta / 'clips.json', []) or []}
    clips = []
    for f in sorted(os.listdir(pasta / 'fundos')):
        if not f.endswith('.mp4'):
            continue
        cod = f.split('_')[0]; src = pasta / 'fundos' / f
        dur = duracao(src); w, h = tamanho(src)
        folha(src, dur, pasta / 'folhas' / f'{cod}.jpg')
        miniatura(src, min(dur * 0.33, max(0, dur - 0.2)), pasta / 'thumbs' / f'{cod}.jpg')
        c = {'cod': cod, 'arquivo': f, 'dur': round(dur, 2), 'largura': w, 'altura': h,
             'orientacao': 'vertical' if h > w else 'horizontal', 'desc': antigos.get(cod, {}).get('desc', '')}
        clips.append(c)
        print(f"{cod}: {dur:5.1f}s {w}x{h} {c['orientacao']}", flush=True)
    miniatura(FUNDO_ESCRITORIO, 0, pasta / 'thumbs' / 'escritorio.jpg')
    clips.append({'cod': 'escritorio', 'arquivo': None, 'dur': None, 'orientacao': 'vertical',
                  'desc': 'Fundo fixo de escritório (reserva), levemente desfocado'})
    salvar_json(pasta / 'clips.json', clips)
    print('folhas prontas:', len(clips) - 1, 'vídeos', flush=True)
