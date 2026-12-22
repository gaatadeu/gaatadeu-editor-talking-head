"""Motor do vídeo longo (YouTube 16:9): plano em Python -> planos renderizados -> concat -> mix de áudio.

uso: python3 motor/montar.py <plano.py> [planos|audio|final|tudo] [--proxy] [--ate SEG]
O plano define: FALAS (cortes A-roll em ordem), BROLL, TEXTOS, SFX, MUSICA, CARTELAS (ver plano.py).
"""
import sys, os, json, math, subprocess, wave, glob, hashlib, re
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = "/tmp/claude-0/s/532775324199/scratchpad"
ED = f"{BASE}/edit"
FPS = 30
SR = 48000
PROXY = "--proxy" in sys.argv
W, H = (960, 540) if PROXY else (2560, 1440)
ATE = None
if "--ate" in sys.argv: ATE = float(sys.argv[sys.argv.index("--ate") + 1])
FONTES = "/home/user/gaatadeu-editor-talking-head/assets/fontes"
AMARELO = (250, 196, 30)

# ------------------------------------------------------------------ fontes de vídeo
def fonte_video(nome):
    """'p06' -> parte; 'b:<arquivo>' -> birols/extras; 'ig:<arquivo>' -> instagram."""
    if re.fullmatch(r"p0\d", nome):
        n = int(nome[1:])
        c = glob.glob(f"{BASE}/bruto/partes/*[Pp]arte[-_]0{n}.mov")
        return c[0]
    tipo, arq = nome.split(":", 1)
    if tipo == "b":
        for d in ("birols", "extras"):
            c = glob.glob(f"{BASE}/bruto/{d}/*{arq}*")
            if c: return sorted(c)[0]
    if tipo == "ig":
        return f"{BASE}/ig/{arq}.mp4"
    raise FileNotFoundError(nome)

_probe = {}
def probe(src):
    if src not in _probe:
        j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", src],
                                      capture_output=True, text=True).stdout)
        v = [s for s in j["streams"] if s["codec_type"] == "video"][0]
        rot = 0
        for sd in v.get("side_data_list", []):
            if "rotation" in sd: rot = int(sd["rotation"])
        w, h = v["width"], v["height"]
        if rot in (90, -90): w, h = h, w
        _probe[src] = dict(w=w, h=h, rot=rot, hdr=v.get("color_transfer") in ("arib-std-b67", "smpte2084"),
                           dur=float(j["format"]["duration"]))
    return _probe[src]

# ------------------------------------------------------------------ enquadramento com rosto
_rcache_path = f"{ED}/rostos_cache.json"
_rcache = json.load(open(_rcache_path)) if os.path.exists(_rcache_path) else {}

def rostos_em(src, t):
    k = f"{os.path.basename(src)}@{t:.1f}"
    if k not in _rcache:
        sys.path.insert(0, f"{ED}/motor")
        import rostos as R
        img = R.quadro(src, t, probe(src)["rot"])
        fs = R.rostos(img) if img is not None else []
        out = []
        for cx, cy, fw, s in fs:
            # careca (Ricardo) x cabelo escuro (Gabriel): brilho logo acima da testa
            x0 = int((cx - fw * 0.35) * R.W); x1 = int((cx + fw * 0.35) * R.W)
            y1 = int((cy - fw * 0.55 * R.W / R.H) * R.H); y0 = max(0, y1 - int(fw * 0.35 * R.W))
            reg = img[max(0, y0):max(1, y1), max(0, x0):max(1, x1)]
            lum = float(reg.mean()) if reg.size else 0
            out.append([float(cx), float(cy), float(fw), lum])
        _rcache[k] = out
    return _rcache[k]

def quem(fs):
    """rotula rostos: 'R' (mais claro acima da testa) e 'G'."""
    if len(fs) < 2: return {}
    a, b = sorted(fs, key=lambda f: f[3])[:1][0], sorted(fs, key=lambda f: f[3])[-1]
    return {"G": a, "R": b}

def enquadrar(src, t0, t1, modo):
    """devolve (cx, cy, z) em frações; modo: wide | med | close:R | close:G | (cx,cy,z)"""
    if isinstance(modo, (tuple, list)): return tuple(modo)
    if modo == "wide": return (0.5, 0.5, 1.0)
    amostras = [t0 + (t1 - t0) * f for f in (0.25, 0.6)]
    fss = [rostos_em(src, t) for t in amostras]
    fss = [f for f in fss if f]
    if not fss: return (0.5, 0.45, 1.25 if modo == "med" else 1.0)
    if modo == "med":
        xs = [f[0] for fs in fss for f in fs]; ys = [f[1] for fs in fss for f in fs]
        cx = (min(xs) + max(xs)) / 2; cy = float(np.mean(ys))
        span = max(xs) - min(xs) + 0.10
        z = max(1.0, min(1.55, 1 / max(span * 1.25, 0.55)))
        return (cx, cy + 0.30 / z, z)       # rostos a ~1/3 do topo
    pessoa = modo.split(":")[1]
    cand = [quem(fs).get(pessoa) for fs in fss]
    cand = [c for c in cand if c]
    if not cand:
        return enquadrar(src, t0, t1, "med")
    cx = float(np.mean([c[0] for c in cand])); cy = float(np.mean([c[1] for c in cand]))
    z = 1.5
    return (cx, cy + 0.26 / z, z)

# ------------------------------------------------------------------ cor
TONE = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
        "zscale=t=bt709:m=bt709:r=tv:d=error_diffusion,format=yuv420p")
GRADE = "eq=contrast=1.05:saturation=1.08:gamma=0.99,colorbalance=rs=-0.015:bs=0.02:rh=0.015:bh=-0.012"

def vf_fonte(src, cx, cy, z, speed=1.0, blur_fill=False):
    p = probe(src)
    sw, sh = p["w"], p["h"]
    rot = "transpose=2," if p["rot"] == -90 else ("transpose=1," if p["rot"] == 90 else "")
    pos = f"setpts=(PTS-STARTPTS)/{speed},fps={FPS}"
    cor = (TONE + "," + GRADE) if p["hdr"] else ("format=yuv420p," + GRADE)
    if sw / sh < 1.5 or blur_fill:
        # vertical/quadrado: quadro inteiro no centro sobre cópia desfocada
        fg_h = H
        return (f"{rot}{pos},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                f"boxblur=40:3,eq=brightness=-0.08[bg];[b]scale=-2:{fg_h}:flags=lanczos[fg];"
                f"[bg][fg]overlay=(W-w)/2:0,{cor}")
    ch = sh / z; cw = ch * 16 / 9
    if cw > sw: cw = sw; ch = cw * 9 / 16
    x = min(max(cx * sw - cw / 2, 0), sw - cw); y = min(max(cy * sh - ch / 2, 0), sh - ch)
    cw, ch, x, y = (int(v) // 2 * 2 for v in (cw, ch, x, y))
    return f"{rot}crop={cw}:{ch}:{x}:{y},scale={W}:{H}:flags=lanczos,{pos},{cor}"

# ------------------------------------------------------------------ gráficos (PNG)
def fnt(nome, tam):
    if nome == "bebas": return ImageFont.truetype(f"{FONTES}/BebasNeue-Regular.ttf", tam)
    c = glob.glob(f"/usr/share/fonts/**/{nome}*", recursive=True)
    return ImageFont.truetype(sorted(c, key=len)[0], tam)

def S(v): return int(v * W / 2560)

def png_texto(item, path):
    tipo = item["tipo"]; txt = item["texto"]
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def sombra(img, r=10, a=0.6):
        al = img.split()[3].filter(ImageFilter.GaussianBlur(S(r)))
        b = Image.new("RGBA", img.size, (0, 0, 0, 0)); b.putalpha(al.point(lambda v: int(v * a)))
        return Image.alpha_composite(b, img)
    if tipo == "nome":          # lower third: NOME (bebas) + descrição; barra amarela
        f1 = fnt("bebas", S(110)); f2 = fnt("Inter-SemiBold", S(40))
        x0, y0 = S(150), int(H * 0.70)
        d.rectangle((x0, y0, x0 + S(14), y0 + S(170)), fill=AMARELO + (255,))
        d.text((x0 + S(44), y0 - S(8)), txt[0], font=f1, fill=(255, 255, 255, 255))
        if len(txt) > 1:
            d.text((x0 + S(48), y0 + S(112)), txt[1], font=f2, fill=(255, 255, 255, 235))
        im = sombra(im)
    elif tipo == "local":       # tag de local no canto
        f = fnt("Inter-SemiBold", S(44))
        t = "📍 " if False else ""
        tw = d.textlength(txt[0], font=f)
        x0, y0 = S(150), S(130)
        d.rounded_rectangle((x0 - S(26), y0 - S(20), x0 + tw + S(26), y0 + S(64)), S(14), fill=(0, 0, 0, 150))
        d.text((x0, y0), txt[0], font=f, fill=(255, 255, 255, 255))
    elif tipo == "pop":         # número/frase de impacto: faixa amarela, texto preto (padrão do canal)
        f = fnt("bebas", S(item.get("tam", 150)))
        pos = item.get("pos", "baixo")
        y = int(H * {"baixo": 0.74, "cima": 0.13, "meio": 0.42}[pos])
        for i, linha in enumerate(txt):
            tw = d.textlength(linha, font=f); th = S(item.get("tam", 150))
            cx = W / 2 if item.get("x", "centro") == "centro" else S(150) + tw / 2
            yy = y + i * int(th * 1.02)
            pad = S(28)
            d.polygon([(cx - tw / 2 - pad, yy - S(6)), (cx + tw / 2 + pad, yy - S(14)), (cx + tw / 2 + pad * 0.8, yy + th * 0.92),
                       (cx - tw / 2 - pad * 0.8, yy + th * 0.98)], fill=AMARELO + (255,))
            d.text((cx, yy + th * 0.46), linha, font=f, fill=(0, 0, 0, 255), anchor="mm")
        im = sombra(im, 8, 0.4)
    elif tipo == "legenda":     # frase dita, branca, base
        f = fnt("Inter-Bold", S(64))
        for i, linha in enumerate(txt):
            d.text((W / 2, int(H * 0.86) + i * S(78)), linha, font=f, fill=(255, 255, 255, 255), anchor="mm",
                   stroke_width=S(3), stroke_fill=(0, 0, 0, 200))
        im = sombra(im, 6, 0.5)
    elif tipo == "capitulo":    # cartela de capítulo sobre o vídeo
        f1 = fnt("Inter-Medium", S(44)); f2 = fnt("bebas", S(200))
        d.rectangle((0, 0, W, H), fill=(0, 0, 0, 110))
        d.text((W / 2, H * 0.40), txt[0], font=f1, fill=AMARELO + (255,), anchor="mm")
        d.text((W / 2, H * 0.53), txt[1], font=f2, fill=(255, 255, 255, 255), anchor="mm")
        im = sombra(im, 12, 0.5)
    elif tipo == "titulo":      # cartela título do vídeo
        f1 = fnt("bebas", S(260)); f2 = fnt("Inter-Medium", S(56))
        d.rectangle((0, 0, W, H), fill=(0, 0, 0, 90))
        for i, l in enumerate(txt[:-1]):
            d.text((W / 2, H * 0.42 + i * S(250)), l, font=f1, fill=(255, 255, 255, 255), anchor="mm")
        d.text((W / 2, H * 0.42 + (len(txt) - 1) * S(250) - S(40)), txt[-1], font=f2, fill=AMARELO + (255,), anchor="mm")
        im = sombra(im, 14, 0.6)
    elif tipo == "lista":       # tópicos (ex.: unidades)
        f = fnt("bebas", S(96))
        for i, l in enumerate(txt):
            d.text((S(170), int(H * 0.22) + i * S(110)), l, font=f, fill=(255, 255, 255, 255), stroke_width=S(2),
                   stroke_fill=(0, 0, 0, 160))
        im = sombra(im, 10, 0.6)
    im.save(path)

# ------------------------------------------------------------------ linha do tempo
def carregar_plano(path):
    ns = {}
    exec(open(path).read(), ns)
    return ns

def linha_do_tempo(P):
    """Converte FALAS em segmentos com tempo de timeline; devolve (segs, mapa src->timeline)."""
    segs = []; t = 0.0
    for i, c in enumerate(P["FALAS"]):
        if c[0] == "gap":
            n = int(round(c[1] * FPS)); dur = n / FPS
            segs.append(dict(i=i, part="gap", a=0, b=dur, modo="wide", t=t, dur=dur, n=n)); t += dur
            continue
        part, a, b = c[0], c[1], c[2]
        modo = c[3] if len(c) > 3 else ("wide" if i % 2 == 0 else "med")
        n = int(round((b - a) * FPS)); dur = n / FPS
        segs.append(dict(i=i, part=part, a=a, b=a + dur, modo=modo, t=t, dur=dur, n=n))
        t += dur
    return segs, t

def src2tl(segs, part, ts):
    for s in segs:
        if s["part"] == part and s["a"] - 0.02 <= ts <= s["b"] + 0.02:
            return s["t"] + (ts - s["a"])
    cand = [(min(abs(ts - s["a"]), abs(ts - s["b"])), s) for s in segs if s["part"] == part]
    d, s = min(cand, key=lambda x: x[0])
    if d < 2.0:
        return s["t"] if abs(ts - s["a"]) < abs(ts - s["b"]) else s["t"] + s["dur"] - 0.5
    raise ValueError(f"tempo {part}@{ts} não está em nenhum corte")

def resolve_t(segs, ancora):
    """âncora: número (timeline) ou ('p06', 123.4) (tempo na fonte) ou ('#', i, off) (início do corte i + off)"""
    if isinstance(ancora, (int, float)): return float(ancora)
    if ancora[0] == "#": return segs[ancora[1]]["t"] + (ancora[2] if len(ancora) > 2 else 0)
    return src2tl(segs, ancora[0], ancora[1])

def planos(P):
    segs, total = linha_do_tempo(P)
    # B-roll: [(âncora, dur, fonte, ini, vel, cx?)]
    brolls = []
    for b in P.get("BROLL", []):
        t0 = resolve_t(segs, b[0]); dur = b[1]
        n0 = int(round(t0 * FPS)); n1 = n0 + int(round(dur * FPS))
        brolls.append(dict(n0=n0, n1=n1, src=b[2], ini=b[3], vel=b[4] if len(b) > 4 else 1.0,
                           cx=b[5] if len(b) > 5 else 0.5, z=b[6] if len(b) > 6 else 1.0))
    brolls.sort(key=lambda x: x["n0"])
    # planos = cortes A divididos pelos B-rolls
    from concurrent.futures import ThreadPoolExecutor as TP
    import threading
    def pre(s):
        if s["part"] != "gap" and s["modo"] != "wide" and not isinstance(s["modo"], (list, tuple)):
            src = fonte_video(s["part"])
            for tt in (s["a"] + (s["b"] - s["a"]) * f for f in (0.25, 0.6)):
                k = f"{os.path.basename(src)}@{tt:.1f}"
                if k not in _rcache: rostos_em(src, tt)
    with TP(4) as ex: list(ex.map(pre, segs))
    json.dump(_rcache, open(_rcache_path, "w"))
    shots = []
    for s in segs:
        n0 = int(round(s["t"] * FPS)); n1 = n0 + s["n"]
        cuts = {n0, n1}
        for b in brolls:
            if b["n1"] > n0 and b["n0"] < n1:
                cuts.add(max(n0, b["n0"])); cuts.add(min(n1, b["n1"]))
        cs = sorted(cuts)
        fr = None
        for x0, x1 in zip(cs, cs[1:]):
            bb = [b for b in brolls if b["n0"] <= x0 and b["n1"] >= x1]
            if bb:
                b = bb[-1]
                shots.append(dict(n0=x0, n1=x1, tipo="B", src=b["src"], ini=b["ini"] + (x0 - b["n0"]) / FPS * b["vel"],
                                  vel=b["vel"], cx=b["cx"], z=b["z"]))
            else:
                if s["part"] == "gap":
                    shots.append(dict(n0=x0, n1=x1, tipo="P")); continue
                if fr is None:
                    src = fonte_video(s["part"])
                    fr = enquadrar(src, s["a"], s["b"], s["modo"])
                shots.append(dict(n0=x0, n1=x1, tipo="A", src=s["part"], ini=s["a"] + (x0 - n0) / FPS, cx=fr[0], cy=fr[1], z=fr[2]))
    return segs, shots, total

def textos(P, segs):
    out = []
    for j, t in enumerate(P.get("TEXTOS", [])):
        t0 = resolve_t(segs, t[0])
        item = dict(t0=t0, t1=t0 + t[1], tipo=t[2], texto=t[3], **(t[4] if len(t) > 4 else {}))
        out.append(item)
    return out

def render_shot(k, sh, txts, outdir):
    n = sh["n1"] - sh["n0"]
    out = f"{outdir}/s{k:04d}.mp4"
    chave = hashlib.md5(json.dumps([sh, [(t["t0"], t["t1"], t["tipo"], t["texto"]) for t in txts], W, H]).encode()).hexdigest()[:10]
    if os.path.exists(out) and os.path.exists(out + ".k") and open(out + ".k").read() == chave:
        return out
    if sh["tipo"] == "P":
        ins = ["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={FPS}:d={n / FPS + 0.1:.3f}"]
        src = None
    elif sh["tipo"] == "A":
        src = fonte_video(sh["src"]); spd = 1.0; cx, cy, z = sh["cx"], sh["cy"], sh["z"]
    else:
        src = fonte_video(sh["src"]); spd = sh["vel"]; cx, cy, z = sh["cx"], 0.5, sh["z"]
    if src:
        srcdur = n / FPS * spd + 0.2
        vf = vf_fonte(src, cx, cy, z, spd)
        ins = ["-ss", f"{sh['ini']:.3f}", "-t", f"{srcdur:.3f}", "-i", src]
    else:
        vf = "format=yuv420p"
    fil = f"[0:v]{vf}[v0]"
    last = "v0"
    t_sh = sh["n0"] / FPS
    for j, t in enumerate(txts):
        ins += ["-loop", "1", "-framerate", str(FPS), "-t", f"{n / FPS + 0.1:.3f}", "-i", t["png"]]
        a = max(0.0, t["t0"] - t_sh); b = min(n / FPS, t["t1"] - t_sh)
        fi = 0.18 if t["t0"] >= t_sh else 0; fo = 0.18 if t["t1"] <= t_sh + n / FPS else 0
        chain = f"[{j + 1}:v]format=rgba"
        if fi: chain += f",fade=t=in:st={a:.3f}:d={fi}:alpha=1"
        if fo: chain += f",fade=t=out:st={max(a, b - fo):.3f}:d={fo}:alpha=1"
        fil += f";{chain}[g{j}];[{last}][g{j}]overlay=enable='between(t,{a:.3f},{b:.3f})':format=auto[o{j}]"
        last = f"o{j}"
    fil += f";[{last}]format=yuv420p[vout]"
    enc = (["-c:v", "libx264", "-preset", "ultrafast", "-crf", "26"] if PROXY else
           ["-c:v", "libx264", "-preset", "fast", "-crf", "17", "-profile:v", "high", "-x264-params", "aq-mode=3"])
    cmd = ["ffmpeg", "-v", "error", "-y"] + ins + ["-filter_complex", fil, "-map", "[vout]", "-frames:v", str(n), "-an",
           "-r", str(FPS)] + enc + ["-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-colorspace", "bt709", "-video_track_timescale", "15360", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"shot {k}: {r.stderr[-800:]}")
    # garante número exato de quadros (fonte curta): completa congelando o último
    got = int(subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v", "-show_entries",
                              "stream=nb_read_packets", "-of", "csv=p=0", out], capture_output=True, text=True).stdout.strip() or 0)
    if got < n:
        tmp = out + ".tmp.mp4"; os.rename(out, tmp)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-vf", f"tpad=stop_mode=clone:stop={n - got}",
                        "-frames:v", str(n)] + enc + ["-pix_fmt", "yuv420p", "-video_track_timescale", "15360", out], check=True)
        os.remove(tmp)
    open(out + ".k", "w").write(chave)
    return out

def etapa_planos(P, nome):
    segs, shots, total = planos(P)
    txts = textos(P, segs)
    gdir = f"{ED}/graf_{'p' if PROXY else 'f'}"; os.makedirs(gdir, exist_ok=True)
    for j, t in enumerate(txts):
        t["png"] = f"{gdir}/t{hashlib.md5(json.dumps([t['tipo'], t['texto'], {k: v for k, v in t.items() if k not in ('t0', 't1', 'png')}], default=str).encode()).hexdigest()[:10]}.png"
        if not os.path.exists(t["png"]): png_texto(t, t["png"])
    outdir = f"{ED}/shots_{'p' if PROXY else 'f'}"; os.makedirs(outdir, exist_ok=True)
    if ATE: shots = [s for s in shots if s["n0"] / FPS < ATE]
    jobs = []
    for k, sh in enumerate(shots):
        a, b = sh["n0"] / FPS, sh["n1"] / FPS
        jobs.append((k, sh, [t for t in txts if t["t1"] > a and t["t0"] < b]))
    print(f"{len(shots)} planos, {total:.1f}s", flush=True)
    feitos = [0]
    def run(j):
        r = render_shot(j[0], j[1], j[2], outdir)
        feitos[0] += 1
        if feitos[0] % 20 == 0: print(f"  {feitos[0]}/{len(jobs)}", flush=True)
        return r
    with ThreadPoolExecutor(3 if not PROXY else 4) as ex:
        arqs = list(ex.map(run, jobs))
    lst = f"{ED}/concat_{nome}.txt"
    open(lst, "w").write("".join(f"file '{a}'\n" for a in arqs))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    f"{ED}/video_{nome}.mp4"], check=True)
    json.dump(dict(total=total, shots=len(shots), segs=segs), open(f"{ED}/tl_{nome}.json", "w"), default=float)
    print("vídeo ok", flush=True)

# ------------------------------------------------------------------ áudio
def ler_wav(p):
    w = wave.open(p); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    return x.reshape(-1, w.getnchannels())

def db(g): return 10 ** (g / 20)

def audio_parte(part):
    out = f"{ED}/audio/{part}_proc.wav"
    if not os.path.exists(out):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", fonte_video(part), "-vn", "-ac", "2", "-ar", str(SR), "-af",
                        "highpass=f=75,afftdn=nf=-32:tn=1,acompressor=threshold=-22dB:ratio=3:attack=8:release=150:makeup=2,"
                        "loudnorm=I=-15:TP=-2:LRA=8", out], check=True)
    return out

def etapa_audio(P, nome):
    segs, total = linha_do_tempo(P)
    n = int(total * SR) + SR
    voz = np.zeros((n, 2), np.float32); fala = np.zeros(n, np.float32)
    cache = {}
    for s in segs:
        if s["part"] == "gap": continue
        if s["part"] not in cache: cache[s["part"]] = ler_wav(audio_parte(s["part"]))
        x = cache[s["part"]][int(s["a"] * SR): int(s["a"] * SR) + int(s["dur"] * SR)].copy()
        f = int(0.012 * SR); x[:f] *= np.linspace(0, 1, f)[:, None]; x[-f:] *= np.linspace(1, 0, f)[:, None]
        g = db(s.get("g", 0))
        a = int(s["t"] * SR); voz[a:a + len(x)] += x * g
        if not P.get("SEM_DUCK", {}).get(s["i"]): fala[a:a + len(x)] = 1
    # áudio ambiente de B-roll com som (opcional)
    for b in P.get("BROLL_SOM", []):
        t0 = resolve_t(segs, b[0]); src = fonte_video(b[1])
        tmp = f"{ED}/audio/bs_{hashlib.md5(str(b).encode()).hexdigest()[:8]}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(b[2]), "-t", str(b[3]), "-i", src, "-vn", "-ac", "2",
                        "-ar", str(SR), "-af", "loudnorm=I=-18:TP=-2", tmp], check=True)
        x = ler_wav(tmp) * db(b[4] if len(b) > 4 else 0); a = int(t0 * SR); voz[a:a + len(x)] += x[: n - a]
    mus = np.zeros((n, 2), np.float32)
    for m in P.get("MUSICA", []):
        # (âncora_ini, âncora_fim, arquivo, src_ini, ganho_db, fade_in, fade_out, loop?)
        t0 = resolve_t(segs, m[0]); t1 = resolve_t(segs, m[1]) if m[1] is not None else total
        x = ler_wav(f"{ED}/musica/{m[2]}.wav")
        rms = np.sqrt(np.mean(x[int(SR * 5):int(SR * 40)] ** 2)) + 1e-9
        x = x * (db(-20) / rms)
        L = int((t1 - t0) * SR); si = int(m[3] * SR)
        seg = x[si:si + L]
        while len(seg) < L:  # loop com crossfade
            cf = int(1.5 * SR); rest = x[int(SR * 4):]
            tail = seg[-cf:] * np.linspace(1, 0, cf)[:, None]; head = rest[:cf] * np.linspace(0, 1, cf)[:, None]
            seg = np.concatenate([seg[:-cf], tail + head, rest[cf:]])
        seg = seg[:L].copy() * db(m[4])
        fi = int(m[5] * SR); fo = int(m[6] * SR)
        if fi: seg[:fi] *= np.linspace(0, 1, fi)[:, None]
        if fo: seg[-fo:] *= np.linspace(1, 0, fo)[:, None]
        a = int(t0 * SR); mus[a:a + L] += seg[: n - a]
    sfx = np.zeros((n, 2), np.float32)
    for e in P.get("SFX", []):
        t0 = resolve_t(segs, e[0]); x = ler_wav(e[1] if e[1].startswith("/") else f"{ED}/musica/{e[1]}.wav")
        if len(e) > 3 and e[3]: x = x[: int(e[3] * SR)].copy(); k = int(0.05 * SR); x[-k:] *= np.linspace(1, 0, k)[:, None]
        x = x * db(e[2]); a = max(0, int(t0 * SR)); sfx[a:a + len(x)] += x[: n - a]
    from scipy.ndimage import uniform_filter1d
    env = uniform_filter1d(fala, int(0.35 * SR))
    duck = 1 - env * (1 - db(P.get("DUCK_DB", -17)))
    mix = voz + mus * duck[:, None] + sfx * (1 - env * (1 - db(-6)))[:, None]
    mix = mix[: int(total * SR)]
    pk = np.max(np.abs(mix))
    if pk > 0.95: mix = np.tanh(mix / pk * 1.15) / np.tanh(1.15) * 0.95
    w = wave.open(f"{ED}/mix_{nome}.wav", "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes()); w.close()
    print("áudio ok", flush=True)

def etapa_final(P, nome, saida):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{ED}/video_{nome}.mp4", "-i", f"{ED}/mix_{nome}.wav",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-af",
                    "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-shortest", "-movflags", "+faststart", saida], check=True)
    print("final ok", saida, flush=True)

if __name__ == "__main__":
    plano = sys.argv[1]; etapa = sys.argv[2]
    P = carregar_plano(plano)
    nome = os.path.basename(plano)[:-3] + ("_proxy" if PROXY else "")
    if etapa in ("planos", "tudo"): etapa_planos(P, nome)
    if etapa in ("audio", "tudo"): etapa_audio(P, nome)
    if etapa in ("final", "tudo"):
        etapa_final(P, nome, f"{ED}/{nome}.mp4")
