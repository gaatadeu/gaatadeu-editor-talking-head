# Plano: The Simple Gym Moema com Ricardo Lapa — vídeo completo (YouTube 16:9)
import sys
sys.path.insert(0, "/tmp/claude-0/s/532775324199/scratchpad/edit/motor")
from util import fala, achar

FALAS, BROLL, TEXTOS, SFX, MUSICA = [], [], [], [], []
SEC = {}
R = ["wide", "close:R", "med", "close:R"]      # Ricardo falando muito
G = ["wide", "med"]                             # conversa / Gabriel
P = ["med", "close:R"]                          # teaser

def sec(nome): SEC[nome] = len(FALAS)
def add(*a, **k): FALAS.extend(fala(*a, **k))
def gap(d): FALAS.append(("gap", d))
def capitulo(n, titulo, fonte, ini, vel=0.5):
    """cartela de capítulo: 2.6 s só de B-roll + whoosh"""
    i = len(FALAS); gap(2.6)
    BROLL.append((("#", i, 0), 2.6, fonte, ini, vel))
    TEXTOS.append((("#", i, 0.15), 2.3, "capitulo", [f"PARTE {n}", titulo]))
    SFX.append((("#", i, -0.35), "k_whoosh", -13))
    SFX.append((("#", i, 0.15), "k_impact", -17))
def pop(anc, dur, txt, tam=150, pos="baixo", som=True):
    TEXTOS.append((anc, dur, "pop", txt if isinstance(txt, list) else [txt], {"tam": tam, "pos": pos}))
    if som: SFX.append((anc, "k_impact", -20, 1.2))
def br(anc, dur, fonte, ini, vel=0.5, cx=0.5, z=1.0):
    BROLL.append((anc, dur, fonte, ini, vel, cx, z))

# ================================================================ 0. TEASER
sec("teaser")
add("p01", 97.8, 99.7, P)                          # tem nada igual em SP
add("p01", 106.5, 107.7, P)                        # eu já fui taxista
add("p04", 78.0, 82.7, P)                          # eu era carvoeiro desde 8 anos
add("p06", 349.9, 356.6, P)                        # 1º da América Latina
add("p06", 726.1, 741.6, P)                        # 9 milhões / 1.400 alunos / só ligar a câmera
add("p07", 415.9, 422.0, ["med", "close:G"])       # aposta do milhão
add("p07", 434.3, 436.3, ["close:R"])              # é desesperador
add("p08", 1.6, 7.5, ["med"])                      # vai cair pra trás
i = len(FALAS); gap(4.6)                           # cartela título
br(("#", i, 0), 4.6, "b:10_50_38", 0.5, 0.5)
TEXTOS.append((("#", i, 0.5), 4.0, "titulo", ["THE SIMPLE GYM", "MOEMA · COM RICARDO LAPA"]))
SFX.append((("#", i, -3.2), "k_riser", -14))
SFX.append((("#", i, 0.5), "k_braam", -10))

# ================================================================ 1. CHEGADA
sec("intro")
add("p01", 3.0, 21.9, G)
add("p01", 24.7, 29.6, G)
add("p01", 30.1, 38.2, G)
add("p01", 70.5, 84.2, R)
add("p01", 90.6, 99.7, G)
add("p01", 100.2, 112.6, G)
br(("p01", 3.1), 3.4, "b:Birol-01", 0.3, 0.5)
TEXTOS.append((("p01", 3.4), 3.0, "local", ["The Simple Gym · Moema, São Paulo"]))
TEXTOS.append((("p01", 31.0), 4.5, "nome", ["RICARDO LAPA", "Fundador da BOOM Fit Club · sócio da The Simple Gym"]))
br(("p01", achar("p01", "Fugate", 78)), 2.4, "ig:ig09_00001", 0.2, 1.0)
br(("p01", achar("p01", "Bumfit", 80)), 2.0, "ig:ig09_00001", 24.0, 1.0)
br(("p01", achar("p01", "vou mostrar um pouco", 90)), 3.0, "b:10_07_23", 0.3, 0.5)

# ================================================================ 2. A ACADEMIA
capitulo(1, "A ACADEMIA", "b:10_51_31", 0.5)
sec("tour")
add("p02", 2.7, 16.7, G)
add("p02", achar("p02", "tudo de forma", 47), 54.2, R)
add("p02", 127.5, 147.7, R)
add("p02", 165.0, 174.9, G)
add("p03", 15.6, 27.2, G)
add("p03", 38.4, 40.2, G)
br(("p02", achar("p02", "a galera organica", 12)), 2.8, "b:Birol-01", 4.0, 0.5)
br(("p02", achar("p02", "primeiro andar", 126)), 3.2, "b:10_51_41", 0.2, 0.5)
br(("p02", achar("p02", "Pilates", 132)), 3.2, "b:10_40_30", 0.3, 0.5)
br(("p02", 143.0), 3.0, "b:10_41_02", 0.5, 0.5)
br(("p02", 146.0), 1.6, "b:10_41_14", 0.5, 0.5)
br(("p02", achar("p02", "Essa maquina", 166)), 3.4, "b:10_35_06", 0.3, 0.5)
br(("p03", 15.7), 3.0, "b:10_51_31", 3.0, 0.5)
br(("p03", 38.5), 1.7, "b:10_34_05", 0.3, 1.0)

# branding e preço (musculação)
add("p04", 0.7, 24.0, R)
add("p04", 25.4, 43.5, R)
br(("p04", 0.8), 3.0, "b:10_24_08", 0.5, 0.5)
br(("p04", 9.7), 2.8, "b:10_24_18", 0.5, 0.5)
br(("p04", 27.0), 3.0, "b:10_22_55", 1.0, 0.5)
pop(("p04", achar("p04", "800 reais", 18)), 3.4, "DE R$ 200 PARA R$ 800")

# ================================================================ 3. A HISTÓRIA
capitulo(2, "DE CARVOEIRO A REFERÊNCIA", "b:10_24_54", 0.3)
sec("historia")
add("p04", 70.1, 89.4, R)
add("p05", 6.6, 25.6, R)
add("p05", 43.3, 60.2, R)
add("p05", 74.9, 90.7, R)
add("p05", 100.7, 112.6, R)
TEXTOS.append((("p05", achar("p05", "morro do macaco", 8)), 3.4, "local", ["Morro do Macaco · Vila Isabel, RJ"]))
pop(("p05", achar("p05", "Com 30 anos eu me formei", 84)), 2.4, "FORMADO AOS 30", 130)
TEXTOS.append((("p05", achar("p05", "Post 6", 100)), 3.0, "local", ["Barra da Tijuca, RJ"]))

add("p06", 45.6, 58.4, R)
add("p06", 73.8, 78.1, R)
add("p06", 115.1, 127.8, R)
pop(("p06", achar("p06", "100 reais", 73)), 3.2, "DE R$ 100 A R$ 400 POR SÉRIE", 120)
pop(("p06", achar("p06", "em 2017", 116)), 3.0, "2017 · TREINO ONLINE", 120)

# ================================================================ 4. PANDEMIA
capitulo(3, "A PANDEMIA", "ig:ig09_00001", 30.0, 1.0)
sec("pandemia")
add("p06", 204.5, 226.8, R)
add("p06", 226.8, 253.9, R)
add("p06", achar("p06", "fizemos assim", 255), 265.0, R)
add("p06", achar("p06", "quando o governo fechou", 311), 329.7, R)
pop(("p06", achar("p06", "tempo recorde", 259)), 3.0, "200 VÍDEOS EM 3 DIAS", 130)
br(("p06", achar("p06", "fizemos assim", 255) + 2.0), 3.0, "ig:ig09_00001", 30.5, 1.0)
sec("virada")
add("p06", 349.9, 365.0, R)
pop(("p06", achar("p06", "bati primeiro", 352)), 3.2, "Nº 1 DA AMÉRICA LATINA", 140)
pop(("p06", achar("p06", "55 mil clientes", 357)), 2.8, "55 MIL CLIENTES", 140)

# ================================================================ 5. FOGUETE -> BOOM
capitulo(4, "DA FOGUETE À BOOM", "ig:ig09_00001", 0.3, 1.0)
sec("foguete")
add("p06", 394.7, 418.0, R)
add("p06", 426.1, 449.2, R)
add("p06", 478.1, 502.6, R)
add("p06", 503.7, 523.9, G)
add("p06", 553.4, 559.3, R)
pop(("p06", achar("p06", "em 2020 virou", 409)), 3.0, "2020 · ACADEMIA FOGUETE", 120)
br(("p06", achar("p06", "aluguei um", 478)), 3.0, "ig:ig03_00005", 2.0, 1.0)
br(("p06", achar("p06", "minha casa virou", 495)), 3.0, "ig:ig09_00001", 12.0, 1.0)
br(("p06", achar("p06", "eles fazem amizade", 519)), 2.6, "ig:ig09_00001", 66.0, 1.0)
br(("p06", 509.0), 2.6, "ig:ig09_00001", 69.0, 1.0)
br(("p06", 553.6), 3.0, "ig:ig09_00001", 81.0, 1.0)
pop(("p06", achar("p06", "meio milhao de alunos", 554)), 3.0, "+ MEIO MILHÃO DE ALUNOS", 130)

# ================================================================ 6. COMO NASCEU A SIMPLE
capitulo(5, "COMO NASCEU A SIMPLE", "b:10_20_08", 0.3)
sec("simple")
add("p06", 671.0, 688.1, R)
add("p06", 712.1, 724.3, R)
add("p06", 726.1, 752.2, R)
add("p06", 863.4, 887.8, R)
add("p06", 905.5, 917.6, R)
add("p06", 935.8, 968.5, R)
pop(("p06", achar("p06", "9 milhoes", 727)), 3.0, "R$ 9 MILHÕES", 150)
pop(("p06", achar("p06", "1.400 alunos", 735)), 2.6, "1.400 ALUNOS", 130, som=False)
br(("p06", achar("p06", "monta uma sala", 870)), 3.2, "b:10_20_08", 2.0, 0.5)
br(("p06", achar("p06", "num telao", 877)), 2.6, "ig:ig09_00001", 78.0, 1.0)
br(("p06", 906.0), 3.0, "b:10_24_18", 2.5, 0.5)
br(("p06", achar("p06", "a geracao Z", 940)), 3.0, "ig:ig06_00001", 8.0, 1.0)

# números e internacional
add("p06", 1156.1, 1158.3, G)
add("p06", 1201.0, 1238.5, R)
pop(("p06", achar("p06", "82 paises", 1213)), 3.0, "82 PAÍSES", 150)
br(("p06", achar("p06", "Colombo e Mexico", 1228)), 3.0, "ig:ig09_00001", 82.0, 1.0)

# musculação
add("p06", 1669.0, 1679.2, G)
br(("p06", 1669.2), 3.0, "b:10_34_05", 0.3, 0.5)

# ================================================================ 7. ANDAR DE CIMA / RECOVERY
capitulo(6, "CONVIVÊNCIA E RECOVERY", "b:09_23_18", 0.3)
sec("recovery")
add("p07", 9.9, 30.9, G)
add("p07", 39.6, 56.1, G)
add("p07", 75.1, 97.0, R)
add("p07", 139.8, 158.4, R)
add("p07", 249.8, 267.0, G)
add("p07", 399.5, 422.0, G)
add("p07", 426.0, 445.5, R)
TEXTOS.append((("p07", 11.9), 7.0, "lista", ["RIO · 4 UNIDADES", "NITERÓI EM BREVE", "SÃO PAULO · MOEMA", "VILA NOVA E JARDINS", "SANTA CATARINA", "BELO HORIZONTE"]))
br(("p07", 11.9), 7.0, "b:10_24_08", 0.0, 0.5)
br(("p07", 40.0), 3.0, "b:09_23_13", 0.3, 0.5)
br(("p07", 46.0), 3.0, "b:10_34_25", 0.3, 0.5)
br(("p07", 52.5), 3.0, "b:09_23_27", 0.5, 0.5)
br(("p07", 140.0), 3.0, "b:09_22_07", 0.5, 0.5)
br(("p07", 150.0), 3.0, "b:10_26_00", 1.0, 0.5)
br(("p07", 426.3), 3.0, "b:09_22_20", 0.5, 0.5)
br(("p07", 430.0), 3.0, "b:09_22_43", 0.5, 0.5)
pop(("p07", achar("p07", "quanto voces acham", 256)), 3.4, "QUANTO VOCÊ ACHA QUE CUSTA?", 120, "cima")

# ================================================================ 8. PREÇO E FINAL
capitulo(7, "QUANTO CUSTA?", "b:10_50_38", 3.0)
sec("final")
add("p08", 8.1, 26.3, G)
sec("preco")
add("p08", 31.5, 56.8, G)
add("p08", 56.8, 84.6, G)
add("p08", 99.5, 115.2, G)
pop(("p08", achar("p08", "527", 33)), 4.5, "A PARTIR DE R$ 527/MÊS", 150, "baixo")
pop(("p08", achar("p08", "597", 66)), 3.0, "TODAS AS UNIDADES · R$ 597", 120)
pop(("p08", achar("p08", "697", 72)), 3.0, "R$ 697", 140)
i = len(FALAS); gap(3.0)
br(("#", i, 0), 3.0, "b:10_51_31", 1.0, 0.5)

# ================================================================ MÚSICA
# (início, fim, faixa, início na faixa, ganho dB, fade in, fade out)
MUSICA += [
    (("#", SEC["teaser"]), ("#", SEC["intro"], 0.6), "m1_abertura", 0.0, 4.0, 0.3, 1.2),
    (("#", SEC["intro"], 0.0), ("#", SEC["historia"] - 1, 0.0), "m2_tour", 10.0, 0.0, 1.5, 2.0),
    (("#", SEC["historia"] - 1, 0.0), ("#", SEC["pandemia"] - 1, 0.6), "m3_historia", 0.0, 0.0, 1.0, 2.0),
    (("#", SEC["pandemia"] - 1, 0.0), ("#", SEC["virada"], 0.3), "m5_tensao", 0.0, 0.0, 0.5, 0.8),
    (("#", SEC["virada"], 0.0), ("#", SEC["simple"] - 1, 0.6), "m4_virada", 14.0, 0.0, 0.2, 2.0),
    (("#", SEC["simple"] - 1, 0.0), ("#", SEC["recovery"] - 1, 0.6), "m2_tour", 20.0, 0.0, 1.0, 2.0),
    (("#", SEC["recovery"] - 1, 0.0), ("#", SEC["final"] - 1, 0.6), "m6_recovery", 20.0, 0.0, 1.0, 2.0),
    (("#", SEC["final"] - 1, 0.0), None, "m8_final", 0.0, 0.0, 0.5, 3.0),
]
DUCK_DB = -14
