"""Corte vertical de podcast a partir de uma configuração JSON.

Uso: python3 render_corte.py config.json [--ate S]
Config: segs [[de,ate]...] (tempo do original; os primeiros `n_gancho` formam a abertura),
tomadas (json do analisar.py), punch [[de,ate,zoom]], faixas [{seg,de,ate,linhas,tam}],
destaque [...], une {palavra: proxima}, corr {palavra: nova}, corr_t [[t, palavra, nova|null]],
musica, musica_ini (s da música no início do corte), musica_db, saida.
"""
import json, subprocess, sys, random, os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

C = json.load(open(sys.argv[1]))
ATE = float(sys.argv[sys.argv.index('--ate') + 1]) if '--ate' in sys.argv else 1e9
TRAB = os.path.dirname(os.path.abspath(sys.argv[1]))
SRC = '/home/user/gaatadeu-editor-talking-head/projetos/podcast-nextfit/bruto/podcast.mov'
PJ = '/home/user/gaatadeu-editor-talking-head/projetos/podcast-nextfit/podcast.json'
BEBAS = '/home/user/gaatadeu-editor-talking-head/assets/fontes/BebasNeue-Regular.ttf'
SONS = '/home/user/gaatadeu-editor-talking-head/assets/sons'
INTER_SB = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
INTER_XB = '/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf'
W, H, FPS = 1080, 1920, 30
AMARELO = (250, 196, 30)

SEGS = [tuple(x) for x in C['segs']]
NG = C.get('n_gancho', 1)
OFF = np.concatenate([[0], np.cumsum([b - a for a, b in SEGS])])
DUR = float(OFF[-1])
TOM = json.load(open(C['tomadas']))
PUNCH = C.get('punch', [])
ZA = C.get('zoom_aberto', 1.7)

def enquadra(ts, si):
    t = next((o for o in TOM if o['de'] <= ts < o['ate']), TOM[-1])
    tipo = t['tipo']; z = ZA if tipo == 'A' else 1.0
    for a, b, zz in PUNCH:
        if a <= ts < b:
            if tipo == 'G': z = zz
            elif tipo == 'A': z = ZA * (1 + (zz - 1) * 0.6)
    if si < NG and tipo == 'G': z = max(z, 1.12)
    return t['cx'] + (40 if tipo == 'G' else 0), t['cy'], z, tipo

# ---------- legendas ----------
S = json.load(open(PJ))
todas = [(w[0], w[1], w[2].strip()) for s in S for w in s['w']]
CORR = C.get('corr', {}); CORR_T = C.get('corr_t', [])
def corrige(s, w):
    for kt, kw, v in CORR_T:
        if kw == w and abs(kt - s) < 0.06: return v
    return CORR.get(w, w)
DESTAQUE = set(C.get('destaque', [])); UNE = C.get('une', {})
LEG = []
for i, (a, b) in enumerate(SEGS):
    ws = [x for x in todas if a - 0.05 <= x[0] < b - 0.05]
    p2 = []; j = 0
    while j < len(ws):
        s, e, w = ws[j]
        if w == 'R' and j + 2 < len(ws) and ws[j + 1][2] == '$':
            p2.append((s, ws[j + 2][1], 'R$ ' + ws[j + 2][2])); j += 3; continue
        c = corrige(s, w)
        if c: p2.append((s, e, c))
        j += 1
    at = []
    for n, (s, e, w) in enumerate(p2):
        at.append((s, e, w))
        prox = p2[n + 1] if n + 1 < len(p2) else None
        txt = ' '.join(x[2] for x in at)
        tem_dest = any(x[2] in DESTAQUE for x in at)
        junta = (prox is not None and prox[2] in DESTAQUE and not tem_dest and len(at) < 4 and w[-1] not in '.,?!:'
                 and prox[0] - e < 0.4) or (w in UNE and prox is not None and prox[2].startswith(UNE[w]))
        if junta: continue
        if (w[-1] in '.,?!:' or len(txt) >= 16 or len(at) >= 3 or prox is None or prox[0] - e > 0.4 or tem_dest):
            LEG.append({'s': OFF[i] + max(at[0][0] - a, 0), 'e': OFF[i] + min(at[-1][1], b) - a, 'w': [x[2] for x in at]})
            at = []
LEG.sort(key=lambda L: L['s'])
for x, y in zip(LEG, LEG[1:]):
    if y['s'] - x['e'] < 0.6: x['e'] = y['s']
LEG[-1]['e'] = min(LEG[-1]['e'] + 0.5, DUR)
if '--legendas' in sys.argv:
    for L in LEG: print(round(L['s'], 2), round(L['e'], 2), L['w'])
    print('DUR', DUR); sys.exit()

def f(path, sz): return ImageFont.truetype(path, sz)
F_N, F_D = f(INTER_SB, 50), f(INTER_XB, 84)
Y_LEG = int(0.66 * H)
def sombra_texto(im, xy, txt, fnt, cor, anchor='mm'):
    while ImageDraw.Draw(im).textlength(txt, font=fnt) > W - 260: fnt = ImageFont.truetype(fnt.path, fnt.size - 2)
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(sh)
    d.text((xy[0] + 2, xy[1] + 5), txt, font=fnt, fill=(0, 0, 0, 170), anchor=anchor, stroke_width=4, stroke_fill=(0, 0, 0, 170))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    ImageDraw.Draw(im).text(xy, txt, font=fnt, fill=cor, anchor=anchor)
def legenda_rgba(ws):
    im = Image.new('RGBA', (W, 400), (0, 0, 0, 0))
    eh = lambda w: w in DESTAQUE or any(w.startswith(v) and k in ws for k, v in UNE.items())
    norm = [w for w in ws if not eh(w)]; dest = [w for w in ws if eh(w)]
    limpa = lambda t: t.strip(' ,.:;')
    if dest:
        tn = limpa(' '.join(norm)); td = limpa(' '.join(dest))
        fd = F_D
        if tn: sombra_texto(im, (W / 2, 140), tn, F_N, (255, 255, 255, 255))
        sombra_texto(im, (W / 2, 230 if tn else 200), td, fd, AMARELO + (255,))
    else:
        sombra_texto(im, (W / 2, 200), limpa(' '.join(ws)), F_N, (255, 255, 255, 255))
    return np.array(im), bool(dest)
for L in LEG: L['img'], L['dest'] = legenda_rgba(L['w'])

def faixa(linhas, tam, cy):
    tam = int(tam * 0.8)
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); fn = f(BEBAS, tam)
    for txt in linhas:
        while d.textlength(txt, font=fn) > W - 260: tam -= 2; fn = f(BEBAS, tam)
    alt = tam * 0.98
    for j, txt in enumerate(linhas):
        pass
    for j, txt in enumerate(linhas):
        y = cy + (j - (len(linhas) - 1) / 2) * alt
        w = d.textlength(txt, font=fn); x0, x1 = (W - w) / 2 - 18, (W + w) / 2 + 18
        bb = d.textbbox((W / 2, y), txt, font=fn, anchor='mm')
        y0, y1 = min(y - tam * 0.47, bb[1] - 10), max(y + tam * 0.44, bb[3] + 8)
        r = random.Random(txt); pts = []
        for i in range(17): pts.append((x0 + (x1 - x0) * i / 16, y0 + r.uniform(-5, 4)))
        for i in range(7): pts.append((x1 + r.uniform(-4, 7), y0 + (y1 - y0) * i / 6))
        for i in range(17): pts.append((x1 - (x1 - x0) * i / 16, y1 + r.uniform(-4, 5)))
        for i in range(7): pts.append((x0 + r.uniform(-7, 4), y1 - (y1 - y0) * i / 6))
        d.polygon(pts, fill=AMARELO + (255,))
        d.text((W / 2, y), txt, font=fn, fill=(12, 12, 12, 255), anchor='mm')
    return np.array(im)

def tseg(i, ts): return float(OFF[i] + ts - SEGS[i][0])
YF = int(0.13 * H)
FAIXAS = []
for fx in C.get('faixas', []):
    FAIXAS.append((tseg(fx['seg'], fx['de']), tseg(fx['seg'], fx['ate']), faixa(fx['linhas'], fx.get('tam', 116), YF)))
FLASH = [float(OFF[NG])] + [s for s, _, _ in FAIXAS]

yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
def leak(img, p):
    cx = W * (-0.3 + 1.6 * p); cy = H * (0.25 + 0.3 * p)
    d = np.sqrt(((xx - cx) / (W * 0.55)) ** 2 + ((yy - cy) / (H * 0.45)) ** 2)
    m = np.clip(1 - d, 0, 1) ** 1.5 * np.sin(np.pi * p) * 0.95
    out = 255 - (255 - img.astype(np.float32)) * (1 - m[..., None] * np.array([1.0, 0.59, 0.2], np.float32))
    return out.astype(np.uint8)
def suave(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def cola(base, rgba, y0=0, alpha=1.0, escala=1.0, cy=None):
    if escala != 1.0:
        cy = cy if cy is not None else rgba.shape[0] / 2
        M = np.float32([[escala, 0, W / 2 * (1 - escala)], [0, escala, cy * (1 - escala)]])
        rgba = cv2.warpAffine(rgba, M, (rgba.shape[1], rgba.shape[0]))
    h = rgba.shape[0]; reg = base[y0:y0 + h]
    a = rgba[..., 3:4].astype(np.float32) / 255 * alpha
    reg[:] = (reg * (1 - a) + rgba[..., :3] * a).astype(np.uint8)
def pop(x): return 1.0 if x >= 1 else 0.82 + 0.18 * suave(x) + 0.07 * np.sin(np.pi * min(1, x))

VM = os.path.join(TRAB, C['nome'] + '_mudo.mp4')
if '--so-audio' not in sys.argv:
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                            '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', VM],
                           stdin=subprocess.PIPE)
    for si, (a, b) in enumerate(SEGS):
        if OFF[si] > ATE: break
        nq = int(round(OFF[si + 1] * FPS)) - int(round(OFF[si] * FPS))
        dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{a:.3f}', '-i', SRC, '-t', f'{b - a + 0.2:.3f}', '-r', str(FPS),
                                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
        for k in range(nq):
            buf = dec.stdout.read(1920 * 1080 * 3)
            if len(buf) < 1920 * 1080 * 3: buf = ult
            ult = buf
            ts = a + k / FPS; t = float(OFF[si] + k / FPS)
            if t > ATE: break
            fr = np.frombuffer(buf, np.uint8).reshape(1080, 1920, 3)
            cx, fy, z, tipo = enquadra(ts, si)
            ch = 1080 / z; cw = ch * 9 / 16
            x0 = min(max(cx - cw / 2, 0), 1920 - cw)
            y0 = min(max(fy - 0.30 * ch, 0), 1080 - ch) if z > 1.4 else (1080 - ch) * 0.35
            M = np.float32([[W / cw, 0, -x0 * W / cw], [0, H / ch, -y0 * H / ch]])
            img = cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LANCZOS4)
            if z > 1.15:
                bl = cv2.GaussianBlur(img, (0, 0), 1.6 if z < 1.5 else 2.2)
                img = cv2.addWeighted(img, 1.4, bl, -0.4, 0)
            img = np.ascontiguousarray(img)
            for fl in FLASH:
                if fl - 0.2 <= t < fl + 0.35: img = leak(img, (t - fl + 0.2) / 0.55)
            for s, e, rg in FAIXAS:
                if s <= t < e: cola(img, rg, 0, suave((e - t) / 0.18), pop((t - s) / 0.2), cy=YF)
            for L in LEG:
                if L['s'] <= t < L['e']:
                    x = (t - L['s']) / 0.14; al = suave(x); rg = L['img']
                    if x < 1: rg = cv2.GaussianBlur(rg, (0, 0), 0.1 + 7 * (1 - al))
                    cola(img, rg, Y_LEG - 200, al, pop(x) if L['dest'] else 0.96 + 0.04 * al)
                    break
            if t > DUR - 0.3: img = (img * max(0, (DUR - t) / 0.3)).astype(np.uint8)
            enc.stdin.write(img.tobytes())
        dec.kill()
    enc.stdin.close(); enc.wait()

# ---------- áudio ----------
lista = []
for i, (a, b) in enumerate(SEGS):
    d = b - a; arq = os.path.join(TRAB, f"{C['nome']}_seg{i}.wav")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.3f}', '-t', f'{d:.3f}', '-i', SRC, '-vn', '-ac', '2', '-ar', '48000',
                    '-af', f'afade=t=in:d=0.015,afade=t=out:st={d - 0.03:.3f}:d=0.03', '-c:a', 'pcm_s16le', arq], check=True)
    lista.append(f"file '{arq}'")
open(os.path.join(TRAB, C['nome'] + '_lista.txt'), 'w').write('\n'.join(lista))
VOZ = os.path.join(TRAB, C['nome'] + '_voz.wav')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', os.path.join(TRAB, C['nome'] + '_lista.txt'),
                '-c', 'copy', VOZ], check=True)
mi = C.get('musica_ini', 0.0); mdb = C.get('musica_db', -15.5)
fx = [FLASH[0]] + FLASH[1:]
ins = ['-i', VOZ, '-i', C['musica'], '-i', f'{SONS}/whoosh.wav', '-i', f'{SONS}/pop.wav']
fc = [f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000,afade=t=out:st={DUR - 0.6:.2f}:d=0.6[voz]",
      f"[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim={mi}:{mi + DUR + 1},asetpts=PTS-STARTPTS,volume={mdb}dB,"
      f"afade=t=in:d=0.3,afade=t=out:st={DUR - 1.6:.2f}:d=1.6[mus]",
      f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.28,asplit={len(fx)}" + ''.join(f'[w{i}]' for i in range(len(fx))),
      f"[3:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.3,asplit={len(FAIXAS)}" + ''.join(f'[p{i}]' for i in range(len(FAIXAS)))]
mix = ['[voz]', '[mus]']
for i, t in enumerate(fx):
    ms = int(max(t - 0.25, 0) * 1000); fc.append(f'[w{i}]adelay={ms}|{ms}[W{i}]'); mix.append(f'[W{i}]')
for i, (s, _, _) in enumerate(FAIXAS):
    ms = int(s * 1000) + 40; fc.append(f'[p{i}]adelay={ms}|{ms}[P{i}]'); mix.append(f'[P{i}]')
fc.append(''.join(mix) + f'amix=inputs={len(mix)}:normalize=0:duration=first,alimiter=limit=0.84[out]')
AUD = os.path.join(TRAB, C['nome'] + '_audio.wav')
subprocess.run(['ffmpeg', '-v', 'error', '-y'] + ins + ['-filter_complex', ';'.join(fc), '-map', '[out]', '-c:a', 'pcm_s16le', AUD], check=True)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', VM, '-i', AUD, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac',
                '-b:a', '192k', '-shortest', '-movflags', '+faststart', C['saida']], check=True)
print('OK', C['saida'], round(DUR, 2))
