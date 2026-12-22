"""Utilitários para escrever o plano: cortes por palavra, remoção de pausas e busca de frases."""
import json, re, unicodedata

PAL = json.load(open("/tmp/claude-0/s/532775324199/scratchpad/edit/palavras.json"))

def _n(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))

def achar(part, frase, perto=0.0, depois=True):
    """tempo de início da frase (sequência de palavras) mais próxima de `perto` (se depois=True, a partir dele)."""
    alvo = _n(frase).split()
    ws = PAL[part]
    nomes = [_n(w[2]) for w in ws]
    best = None
    for i in range(len(ws) - len(alvo) + 1):
        if all(nomes[i + j].startswith(alvo[j][:max(3, len(alvo[j]) - 1)]) or nomes[i + j] == alvo[j] for j in range(len(alvo))):
            t = ws[i][0]
            if depois and t < perto - 1: continue
            if best is None or abs(t - perto) < abs(best - perto): best = t
    if best is None:
        if len(alvo) > 1:
            return achar(part, alvo[-1], perto, depois)
        raise ValueError(f"não achei '{frase}' em {part} perto de {perto}")
    if abs(best - perto) > 25: print(f"AVISO: '{frase}' em {part} achado em {best:.1f}, longe de {perto}")
    return best

def fim_de(part, frase, perto=0.0):
    t = achar(part, frase, perto)
    alvo = _n(frase).split()
    ws = PAL[part]
    i = [k for k, w in enumerate(ws) if w[0] == t][0]
    return ws[i + len(alvo) - 1][1]

def palavras(part, a, b):
    return [w for w in PAL[part] if w[0] >= a - 0.05 and w[1] <= b + 0.05]

def texto(part, a, b):
    return " ".join(w[2] for w in palavras(part, a, b))

_ciclo = [0]
def fala(part, a, b, modos=None, gap=0.55, pre=0.10, pos=0.16, tirar=()):
    """Corte de a até b (tempos aproximados), em pedaços separados por pausas > gap.
    tirar: [(x, y)] trechos a remover. modos: lista p/ alternar enquadramento ('wide','med','close:R','close:G')."""
    ws = [w for w in palavras(part, a, b) if not any(x <= w[0] < y for x, y in tirar)]
    if not ws: raise ValueError(f"vazio {part} {a}-{b}")
    blocos = [[ws[0]]]
    for w in ws[1:]:
        prev = blocos[-1][-1]
        removido = any(prev[1] <= x and y <= w[0] + 0.01 for x, y in tirar)
        if w[0] - prev[1] > gap or removido: blocos.append([w])
        else: blocos[-1].append(w)
    modos = modos or ["wide", "med"]
    out = []
    for bl in blocos:
        m = modos[_ciclo[0] % len(modos)]; _ciclo[0] += 1
        ini = max(bl[0][0] - pre, 0); fim = bl[-1][1] + pos
        if out and out[-1][0] == part and ini < out[-1][2]:
            ini = out[-1][2]
        out.append((part, round(ini, 3), round(fim, 3), m))
    return out
