"""Ponte entre a pasta do projeto (motor) e o painel (página no Claude, banco `projetos/<id>`).

  python3 motor/sincronizar.py exportar <projeto>
      Gera projetos/<projeto>/painel.json com o que o painel precisa: duração, palavras, clips (com miniaturas),
      plano editável e prévia. O Claude grava esse conteúdo no banco do painel (db_write, op "merge").

  python3 motor/sincronizar.py importar <projeto> <arquivo_do_db_get>
      Lê o documento salvo pelo painel (db_get com as_file) e aplica no motor: plano.json (só os campos editáveis),
      entrada.json (HOOK, links, observações) e legenda_post.txt.

  python3 motor/sincronizar.py web <projeto> <video.mp4>
      Gera uma cópia leve (540x960) para tocar no painel: <video>_web.mp4.

Miniaturas e prévias ficam em painel_assets.json ({"thumbs": {cod: url}, "previa": url}), preenchido pelo
Claude depois de enviá-las ao painel com upload_asset.
"""
import json, subprocess, sys
from pathlib import Path
from comum import pasta_projeto, ler_json, salvar_json, duracao

EDITAVEIS = ['hook', 'cenas', 'zooms', 'destaques', 'cta', 'correcoes', 'volume_trilha']


def exportar(pasta):
    plano = ler_json(pasta / 'plano.json', {}) or {}
    pal = ler_json(pasta / 'palavras.json', []) or []
    assets = ler_json(pasta / 'painel_assets.json', {}) or {}
    thumbs = assets.get('thumbs', {})
    clips = [dict(cod=c['cod'], dur=c.get('dur'), orientacao=c.get('orientacao'), desc=c.get('desc', ''),
                  thumb=thumbs.get(c['cod'], '')) for c in ler_json(pasta / 'clips.json', []) or []]
    doc = {
        'titulo': plano.get('titulo', pasta.name),
        'duracao': round(duracao(pasta / 'principal_1080.mp4'), 2) if (pasta / 'principal_1080.mp4').exists() else None,
        'palavras': [[p['w'], p['s'], p['e']] for p in pal],
        'clips': clips,
        'plano': {k: plano[k] for k in EDITAVEIS if k in plano},
    }
    if assets.get('previa'):
        doc['previa'] = assets['previa']
    salvar_json(pasta / 'painel.json', doc)
    print(f"painel.json: {len(doc['palavras'])} palavras, {len(clips)} clips, {len(doc['plano'].get('cenas', []))} cenas,"
          f" {len(json.dumps(doc, ensure_ascii=False)) / 1024:.0f} KB")


def ler_doc_db(arq):
    """Aceita o JSON do documento puro ou a saída do db_get (uma linha JSON por objeto)."""
    txt = Path(arq).read_text(encoding='utf-8')
    try:
        objs = [json.loads(txt)]
    except json.JSONDecodeError:
        objs = [json.loads(l) for l in txt.splitlines() if l.strip().startswith('{')]
    for o in objs:
        for cand in (o, o.get('data') if isinstance(o, dict) else None):
            if isinstance(cand, dict) and ('plano' in cand or 'entrada' in cand):
                return cand
    raise SystemExit('documento do painel não encontrado em ' + str(arq))


def importar(pasta, arq):
    doc = ler_doc_db(arq)
    plano = ler_json(pasta / 'plano.json', {}) or {}
    mud = []
    for k in EDITAVEIS:
        if k in doc.get('plano', {}) and doc['plano'][k] != plano.get(k):
            plano[k] = doc['plano'][k]; mud.append(k)
    salvar_json(pasta / 'plano.json', plano)
    if doc.get('entrada'):
        salvar_json(pasta / 'entrada.json', doc['entrada'])
    if doc.get('legenda_post'):
        (pasta / 'legenda_post.txt').write_text(doc['legenda_post'], encoding='utf-8')
    pedido = doc.get('pedido') or {}
    print('alterado no plano:', ', '.join(mud) or 'nada')
    if pedido:
        print(f"pedido do painel: {pedido.get('tipo')} — {pedido.get('nota', '')}")


def web(pasta, video):
    v = Path(video); out = v.with_name(v.stem + '_web.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(v), '-vf', 'scale=540:960', '-c:v', 'libx264', '-crf', '27',
                    '-preset', 'veryfast', '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '96k', str(out)], check=True)
    print(out, f'{out.stat().st_size / 1e6:.1f} MB')


if __name__ == '__main__':
    cmd, pasta = sys.argv[1], pasta_projeto(sys.argv[2])
    {'exportar': lambda: exportar(pasta), 'importar': lambda: importar(pasta, sys.argv[3]),
     'web': lambda: web(pasta, sys.argv[3])}[cmd]()
