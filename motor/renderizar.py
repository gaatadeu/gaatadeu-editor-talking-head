"""Renderiza um vídeo talking head a partir de um plano de edição (plano.json).

PASSO 3/4 — prévia e vídeo final.

Uso: python3 motor/renderizar.py <projeto> [saida.mp4] [--ate SEGUNDOS] [--so-audio]
  --ate S      renderiza só os primeiros S segundos (teste rápido)
  --so-audio   reaproveita cache/video_sem_audio.mp4 e refaz só a mixagem (ajustes de música/efeitos: ~2 min)
A pasta do projeto precisa ter: plano.json, principal_1080.mp4, mascara.mkv, palavras.json, a trilha e fundos/.
"""
import json, os, subprocess, sys, random
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import W, H, FPS, FONTE, SONS, FUNDO_ESCRITORIO, PADRAO, pasta_projeto
from PIL import Image, ImageDraw, ImageFont

AMARELO = (250, 196, 30)
TRANS = 0.10          # meia duração da transição com desfoque (s)
EMPURRA_FUNDO = 0.06  # zoom lento do fundo ao longo de cada cena
ZOOM_ROSTO = 1.12

pasta = pasta_projeto(sys.argv[1])
saida = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else str(pasta / 'previa.mp4')
os.chdir(pasta)
ate = float(sys.argv[sys.argv.index('--ate') + 1]) if '--ate' in sys.argv else None
so_audio = '--so-audio' in sys.argv  # reaproveita cache/video_sem_audio.mp4 e refaz só a mixagem
P = json.load(open('plano.json'))

# ---------- palavras com correções ----------
pal = json.load(open(P['palavras']))
for k, v in P.get('correcoes', {}).items():
    pal[int(k)]['w'] = v
def ini(i): return pal[i]['s']
def fim(i): return pal[i]['e']
dur_total = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', P['principal']]))
if ate: dur_total = min(dur_total, ate)
N = int(round(dur_total * FPS))

# ---------- cenas de fundo ----------
cenas = P['cenas']
for k, c in enumerate(cenas):
    c['t0'] = 0.0 if k == 0 else ini(c['de'])
for k, c in enumerate(cenas):
    c['t1'] = cenas[k + 1]['t0'] if k + 1 < len(cenas) else dur_total + 0.5

def arquivo_clip(cod):
    return next(os.path.join(P['pasta_fundos'], f) for f in sorted(os.listdir(P['pasta_fundos'])) if f.startswith(cod + '_'))

os.makedirs('cache', exist_ok=True)
def prepara_cena(k, c):
    """Gera cache/cena_k.mp4 em 1080x1920/30fps cobrindo [t0-TRANS, t1+TRANS]."""
    out = f'cache/cena_{k:02d}.mp4'
    d = c['t1'] - c['t0'] + 2 * TRANS + 0.2
    z, ay = c.get('zoom', 1.0), c.get('ancora_y', 0.5)
    if c['clip'] == 'escritorio':
        img = cv2.imread(P.get('fundo_escritorio') or FUNDO_ESCRITORIO)
        if img is None: img = cv2.cvtColor(np.array(Image.open(P.get('fundo_escritorio') or FUNDO_ESCRITORIO).convert('RGB')), cv2.COLOR_RGB2BGR)
        ih, iw = img.shape[:2]
        s = max(W / iw, H / ih); img = cv2.resize(img, (int(iw * s + .5), int(ih * s + .5)), interpolation=cv2.INTER_LANCZOS4)
        y0 = (img.shape[0] - H) // 2; x0 = (img.shape[1] - W) // 2
        img = cv2.GaussianBlur(img[y0:y0 + H, x0:x0 + W], (0, 0), 4)
        cv2.imwrite('cache/escritorio.png', img)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', 'cache/escritorio.png', '-t', f'{d:.3f}', '-r', str(FPS),
                        '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
        return out
    src = arquivo_clip(c['clip'])
    L = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src]))
    em = max(0.0, min(c.get('em', 0.0) - TRANS, L - d - 0.05))
    if c.get('modo') == 'caixa':
        # vídeo horizontal inteiro numa faixa acima da cabeça, sobre uma cópia desfocada e escurecida dele mesmo
        cy = int(c.get('caixa_y', 0.12) * H)
        vf = (f"[0:v]fps={FPS},split[a][b];"
              f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=70,eq=brightness=-0.25[bg];"
              f"[b]scale={W}*{z}:-2,crop={W}:min(ih\\,{int(W * 9 / 16)})[fg];"
              f"[bg][fg]overlay=0:{cy},setsar=1[v]")
        args = ['-filter_complex', vf, '-map', '[v]']
    else:
        vf = (f"scale={W}*{z}:{H}*{z}:force_original_aspect_ratio=increase,"
              f"crop={W}:{H}:(iw-{W})*{c.get('ancora_x', 0.5)}:(ih-{H})*{ay},fps={FPS},setsar=1")
        args = ['-vf', vf]
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{em:.3f}', '-i', src, '-t', f'{d:.3f}', *args, '-an',
                    '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
    return out

for k, c in enumerate(cenas):
    if c['t0'] < dur_total:
        c['arq'] = prepara_cena(k, c)
print('cenas prontas', flush=True)

class Leitor:
    def __init__(self, arq): self.cap = cv2.VideoCapture(arq); self.i = -1; self.ult = None
    def quadro(self, idx):
        while self.i < idx:
            ok, f = self.cap.read()
            if not ok: break
            self.ult = f; self.i += 1
        return self.ult
leitores = {}
def quadro_cena(k, t):
    c = cenas[k]
    if k not in leitores: leitores[k] = Leitor(c['arq'])
    idx = int(round((t - c['t0'] + TRANS) * FPS))
    f = leitores[k].quadro(max(0, idx))
    # empurra o fundo lentamente (zoom in)
    p = (t - c['t0']) / max(0.1, c['t1'] - c['t0'])
    s = 1 + EMPURRA_FUNDO * min(1, max(0, p))
    M = np.float32([[s, 0, W / 2 * (1 - s)], [0, s, H / 2 * (1 - s)]])
    return cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

def fundo(t):
    k = max(i for i, c in enumerate(cenas) if c['t0'] <= t)
    f = quadro_cena(k, t)
    # transição com desfoque: mistura com a cena vizinha perto do corte
    for viz, corte in ((k - 1, cenas[k]['t0']), (k + 1, cenas[k]['t1'])):
        if 0 <= viz < len(cenas) and corte > 0 and abs(t - corte) < TRANS and 'arq' in cenas[viz]:
            g = quadro_cena(viz, t)
            depois = 0.5 + 0.5 * (t - corte) / TRANS     # 0 -> antes do corte, 1 -> depois
            peso_atual = depois if viz < k else 1 - depois
            sig = 1 + 14 * (1 - abs(t - corte) / TRANS)
            f = cv2.addWeighted(cv2.GaussianBlur(f, (0, 0), sig), peso_atual, cv2.GaussianBlur(g, (0, 0), sig), 1 - peso_atual, 0)
    return f

# ---------- zoom no rosto ----------
def suave(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
zooms = [(ini(a), fim(b - 1)) for a, b in P.get('zooms', [])]
def zoom(t):
    z = 1.0
    for a, b in zooms:
        if a - 0.25 <= t <= b + 0.35:
            z = max(z, 1 + (ZOOM_ROSTO - 1) * suave((t - a + 0.25) / 0.25) * (1 - suave((t - b) / 0.35)))
    return z

# ---------- textos ----------
def fonte(sz): return ImageFont.truetype(FONTE, sz)
def faixa_amarela(linhas, tam, centro_y, sem=None):
    """Texto preto em faixa amarela de borda irregular (uma faixa por linha). Retorna RGBA HxW."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = fonte(tam)
    # linha longa: diminui a fonte até a faixa caber com margem de 60 px de cada lado
    larg = max([d.textlength(t, font=f) for t in linhas] or [0])
    if larg > W - 152:
        tam = int(tam * (W - 152) / larg); f = fonte(tam)
    alt = tam * 0.98
    for j, txt in enumerate(linhas):
        cy = centro_y + (j - (len(linhas) - 1) / 2) * alt
        w = d.textlength(txt, font=f); x0, x1 = (W - w) / 2 - 16, (W + w) / 2 + 16
        y0, y1 = cy - tam * 0.47, cy + tam * 0.44
        r = random.Random(txt); pts = []
        for i in range(17): pts.append((x0 + (x1 - x0) * i / 16, y0 + r.uniform(-5, 4)))
        for i in range(7): pts.append((x1 + r.uniform(-4, 7), y0 + (y1 - y0) * i / 6))
        for i in range(17): pts.append((x1 - (x1 - x0) * i / 16, y1 + r.uniform(-4, 5)))
        for i in range(7): pts.append((x0 + r.uniform(-7, 4), y1 - (y1 - y0) * i / 6))
        d.polygon(pts, fill=AMARELO + (255,))
        d.text((W / 2, cy), txt, font=f, fill=(12, 12, 12, 255), anchor='mm')
    return np.array(im)

def topico_img(numero, titulo, tam=60, centro_y=int(0.125 * H)):
    """Selo discreto de tópico: número em quadrado amarelo + título branco numa tarja escura translúcida.
    Margem mínima de 140 px nas laterais (a fonte diminui se o título for longo)."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    titulo = titulo.upper(); numero = str(numero)
    while True:
        f = fonte(tam); lado = int(tam * 1.18); esp = int(tam * 0.32); pad = int(tam * 0.42)
        larg_t = d.textlength(titulo, font=f); total = pad + lado + esp + larg_t + pad
        if total <= W - 280 or tam <= 36: break
        tam -= 2
    x0 = (W - total) / 2; y0 = centro_y - lado / 2 - pad * 0.45; y1 = centro_y + lado / 2 + pad * 0.45
    d.rounded_rectangle((x0, y0, x0 + total, y1), radius=int((y1 - y0) * 0.28), fill=(10, 10, 10, 150))
    bx = x0 + pad
    d.rounded_rectangle((bx, centro_y - lado / 2, bx + lado, centro_y + lado / 2), radius=int(lado * 0.18), fill=AMARELO + (255,))
    d.text((bx + lado / 2, centro_y + tam * 0.03), numero, font=f, fill=(12, 12, 12, 255), anchor='mm')
    d.text((bx + lado + esp, centro_y + tam * 0.03), titulo, font=f, fill=(255, 255, 255, 255), anchor='lm')
    return np.array(im)

def legenda_img(txt):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f = fonte(60)
    y = int(0.75 * H)
    sombra = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sombra)
    ds.text((W / 2 + 3, y + 4), txt, font=f, fill=(0, 0, 0, 200), anchor='mm', stroke_width=3, stroke_fill=(0, 0, 0, 200))
    from PIL import ImageFilter
    sombra = sombra.filter(ImageFilter.GaussianBlur(4))
    im = Image.alpha_composite(sombra, im); d = ImageDraw.Draw(im)
    d.text((W / 2, y), txt, font=f, fill=(255, 255, 255, 255), anchor='mm')
    return np.array(im)

# legendas: grupos curtos de palavras
grupos = []; atual = []
validas = [(i, p) for i, p in enumerate(pal) if p['w']]
for n, (i, p) in enumerate(validas):
    atual.append((i, p))
    txt = ' '.join(q['w'] for _, q in atual)
    prox = validas[n + 1][1] if n + 1 < len(validas) else None
    # nome próprio de duas palavras (João Pessoa, Smart Fit, Planet Fitness) não se separa entre duas legendas
    nome = prox is not None and p['w'][0].isupper() and prox['w'][0].isupper() and p['w'][-1] not in '.,?!' and len(atual) < 5
    quebra = (p['w'][-1] in '.,?!' or ((len(txt) >= 18 or len(atual) >= 4) and not nome) or prox is None or prox['s'] - p['e'] > 0.35)
    if quebra:
        grupos.append({'s': atual[0][1]['s'], 'e': p['e'], 'txt': txt.upper().strip(' .,')})
        atual = []
for g, h in zip(grupos, grupos[1:]):
    if h['s'] - g['e'] < 0.5: g['e'] = h['s']
leg_cache = {}

hook = P.get('hook') or {}
hook_img = faixa_amarela(hook.get('linhas') or [], 92, int(0.30 * H))
hook_ate = ini(hook['ate_palavra']) if hook.get('linhas') else 0.0
destaques = [dict(d, s=ini(d['de']), e=fim(d['ate'] - 1), img=faixa_amarela(d['texto'], 118, int(0.29 * H))) for d in P.get('destaques', [])]
cta = P.get('cta') or {}
cta_s = ini(cta['de']) if cta.get('de') is not None else 1e9
cta_img = faixa_amarela(cta.get('texto') or [], 120, int(0.29 * H))

# selos de tópico: sobem com fade na abertura de cada item e saem sozinhos
topicos = [dict(tp, s=ini(tp['de']), dur=tp.get('dur', 4.0), img=topico_img(tp['numero'], tp['titulo'])) for tp in P.get('topicos', [])]

def cola_topico(base, tp, t):
    x = t - tp['s']
    if not 0 <= x < tp['dur']: return
    ent = suave(x / 0.35); sai = suave((tp['dur'] - x) / 0.4)
    op = min(ent, sai); dy = int(28 * (1 - ent))
    rgba = tp['img']
    if dy: rgba = np.roll(rgba, dy, axis=0)
    a = rgba[..., 3:4].astype(np.float32) / 255 * op
    base[:] = (base * (1 - a) + rgba[..., 2::-1] * a).astype(np.uint8)

def cola(base, rgba, escala=1.0):
    if escala != 1.0:
        M = np.float32([[escala, 0, W / 2 * (1 - escala)], [0, escala, 0.29 * H * (1 - escala)]])
        rgba = cv2.warpAffine(rgba, M, (W, H))
    a = rgba[..., 3:4].astype(np.float32) / 255
    base[:] = (base * (1 - a) + rgba[..., 2::-1] * a).astype(np.uint8)

def pop(t, s):  # pequena entrada com escala
    x = (t - s) / 0.15
    return 1.0 if x >= 1 else 0.8 + 0.2 * suave(x) + 0.06 * np.sin(np.pi * x)

# ---------- render ----------
if not so_audio:
    pri = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', P['principal'], '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    msk = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', P['mascara'], '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-pix_fmt', 'yuv420p', 'cache/video_sem_audio.mp4'], stdin=subprocess.PIPE)
    dy, cy = P['apresentador']['desce_px'], P['apresentador']['centro_zoom_y']
    dx = P['apresentador'].get('desloca_px_x', 0)
    for n in range(N):
        t = n / FPS
        fr = np.frombuffer(pri.stdout.read(W * H * 3), np.uint8).reshape(H, W, 3)
        al = np.frombuffer(msk.stdout.read(W * H), np.uint8).reshape(H, W)
        z = zoom(t)
        M = np.float32([[z, 0, W / 2 * (1 - z) + z * dx], [0, z, cy * (1 - z) + z * dy]])
        fr = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR)
        al = cv2.warpAffine(al, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
        a = (al.astype(np.float32) / 255)[..., None]
        out = (fr * a + fundo(t) * (1 - a)).astype(np.uint8)
        if t < hook_ate: cola(out, hook_img)
        for d in destaques:
            if d['s'] <= t < d['e'] and not t < hook_ate: cola(out, d['img'], pop(t, d['s']))
        if t >= cta_s: cola(out, cta_img, pop(t, cta_s))
        for tp in topicos: cola_topico(out, tp, t)
        for g in grupos:
            if g['s'] <= t < g['e']:
                if g['txt'] not in leg_cache: leg_cache[g['txt']] = legenda_img(g['txt'])
                cola(out, leg_cache[g['txt']]); break
        enc.stdin.write(out.tobytes())
        if n % 300 == 0: print(f'{n}/{N} quadros', flush=True)
    enc.stdin.close(); enc.wait()

# ---------- áudio: voz + trilha baixa + efeitos ----------
sons = [(c['t0'], c['som']) for c in cenas if c.get('som') and c['t0'] < dur_total]
sons += [(d['s'], 'pop') for d in destaques if d['s'] < dur_total] + ([(cta_s, 'pop')] if cta_s < dur_total else [])
# entradas: 0 = vídeo montado, 1 = principal (voz), 2 = trilha, 3.. = efeitos
trilha = ['-i', P['trilha']] if P.get('trilha') and os.path.exists(P['trilha']) else ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo']
if trilha[0] == '-f': print('AVISO: sem trilha (audio/trilha.mp3); o vídeo sai só com voz e efeitos', flush=True)
cmd = ['ffmpeg', '-v', 'error', '-y', '-i', 'cache/video_sem_audio.mp4', '-i', P['principal']] + trilha
vol_m = P.get('volume_trilha', PADRAO['volume_trilha']); ini_m = P.get('trilha_inicio', 0.0)
fim_t0 = min(cta_s, dur_total) - 1.0  # começa a baixar 1 s antes do CTA
# trilha: corta o silêncio inicial, entra cheia e abaixa sozinha quando a voz está presente (ducking)
filtros = [f'[1:a]asplit=2[voz][vsc]',
           f'[2:a]atrim=start={ini_m:.2f},asetpts=PTS-STARTPTS,volume={vol_m},'
           # no trecho do CTA (fim) a trilha cai mais 4 dB em 1 s, porque ali sobra música nas pausas
           f"volume='if(lt(t,{fim_t0:.2f}),1,if(lt(t,{fim_t0 + 1:.2f}),1-0.37*(t-{fim_t0:.2f}),0.63))':eval=frame,"
           f'afade=t=in:d=0.15,afade=t=out:st={dur_total - 2.5:.2f}:d=2.5,atrim=0:{dur_total:.3f}[m0]',
           f'[m0][vsc]sidechaincompress=threshold=0.02:ratio=2.5:attack=30:release=350:makeup=1[m]']
rotulos = ['[voz]', '[m]']
for j, (ts, nome) in enumerate(sons):
    cmd += ['-i', str(SONS / f'{nome}.wav')]
    vol = 0.22 if nome == 'whoosh' else 0.30
    if ts >= fim_t0: vol *= 0.6  # efeitos do final mais baixos
    atraso = max(0, int((ts - (0.2 if nome == 'whoosh' else 0)) * 1000))
    filtros.append(f'[{j + 3}:a]volume={vol},adelay={atraso}|{atraso}[s{j}]'); rotulos.append(f'[s{j}]')
filtros.append(''.join(rotulos) + f'amix=inputs={len(rotulos)}:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11[a]')
cmd += ['-filter_complex', ';'.join(filtros), '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
        '-t', f'{dur_total:.3f}', saida]
subprocess.run(cmd, check=True)
print('PRONTO', saida, flush=True)
