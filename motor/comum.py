"""Caminhos e utilidades compartilhadas pelo motor da plataforma."""
import json, os, subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ASSETS = RAIZ / 'assets'
MODELOS = RAIZ / 'modelos'
PROJETOS = RAIZ / 'projetos'
FONTE = str(ASSETS / 'fontes' / 'BebasNeue-Regular.ttf')
SONS = ASSETS / 'sons'
FUNDO_ESCRITORIO = str(ASSETS / 'fundos' / 'escritorio.webp')
MODELO_RVM = MODELOS / 'rvm_mobilenetv3_fp32.onnx'
URL_RVM = 'https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx'

W, H, FPS = 1080, 1920, 30

# Padrões de estilo aprovados (ver documento "Fluxo de edição talking head")
PADRAO = {
    'volume_trilha': 0.0285,   # trilha ~17 dB abaixo da voz (HYROX -4,5 dB, Panobianco -8 dB)
    'trilha_inicio': 0.0,
    'topo_cabeca': 0.455,      # topo da cabeça em ~45% da altura, como nos vídeos de referência
}


def duracao(arq):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', str(arq)]))


def tamanho(arq):
    s = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                 'stream=width,height:stream_side_data=rotation', '-of', 'json', str(arq)])
    st = json.loads(s)['streams'][0]
    w, h = st['width'], st['height']
    rot = next((abs(int(d.get('rotation', 0))) for d in st.get('side_data_list', []) if 'rotation' in d), 0)
    return (h, w) if rot in (90, 270) else (w, h)


def ler_json(arq, padrao=None):
    try:
        return json.load(open(arq, encoding='utf-8'))
    except FileNotFoundError:
        return padrao


def salvar_json(arq, obj):
    tmp = f'{arq}.tmp'
    json.dump(obj, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, arq)


def pasta_projeto(nome_ou_caminho):
    p = Path(nome_ou_caminho)
    return p if p.is_dir() else PROJETOS / nome_ou_caminho
