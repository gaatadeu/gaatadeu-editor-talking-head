"""Analisa um trecho: tomadas (cortes de câmera), tipo (G=Gabriel close, D=Douglas close, A=aberto), centro e banner."""
import sys, json, subprocess, numpy as np
sys.path.insert(0, '/home/user/gaatadeu-editor-talking-head/motor/longo')
from rostos import rostos, W, H
src, nome, t0, t1 = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
cuts = [t0] + [float(x) for x in open(f'cuts_{nome}.txt').read().split()] + [t1]
fps = 4
p = subprocess.Popen(["ffmpeg","-v","error","-ss",str(t0),"-t",str(t1-t0),"-i",src,"-vf",f"fps={fps},scale={W}:{H}",
                      "-f","rawvideo","-pix_fmt","bgr24","-"],stdout=subprocess.PIPE)
fr = []; i = 0
while True:
    b = p.stdout.read(W*H*3)
    if len(b) < W*H*3: break
    img = np.frombuffer(b, np.uint8).reshape(H, W, 3)
    reg = img[int(.74*H):int(.92*H), int(.20*W):int(.75*W)].astype(int)
    ban = float(((reg[...,2] > 110) & (reg[...,0] > 130) & (reg[...,1] < 70)).mean())
    fr.append((t0 + i/fps, [[float(x) for x in o] for o in rostos(img)], ban)); i += 1
out = []
for a, b in zip(cuts, cuts[1:]):
    fs = [x for x in fr if a + 0.15 < x[0] < b - 0.15] or [min(fr, key=lambda x: abs(x[0]-(a+b)/2))]
    nf = np.median([len(x[1]) for x in fs]); ws = [o[2] for x in fs for o in x[1]]
    larg = float(np.median(ws)) if ws else 0
    if nf >= 2 or (ws and larg < 0.07):
        tipo = 'A'; xs = [max(x[1], key=lambda o: o[0]) for x in fs if x[1]]
    else:
        xs = [max(x[1], key=lambda o: o[2]) for x in fs if x[1]]
        tipo = 'G' if xs and np.median([o[0] for o in xs]) > 0.5 else 'D'
    cx = float(np.median([o[0] for o in xs]) * 1920) if xs else 1110
    cy = float(np.median([o[1] for o in xs]) * 1080) if xs else 300
    ban = [x[0] for x in fs if x[2] > 0.25]
    out.append({'de': a, 'ate': b, 'tipo': tipo, 'cx': round(cx), 'cy': round(cy), 'larg': round(larg, 3),
                'banner': [round(min(ban), 2), round(max(ban), 2)] if ban else None})
json.dump(out, open(f'tomadas_{nome}.json', 'w'), indent=1)
for o in out: print(o)
