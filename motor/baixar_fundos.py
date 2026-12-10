"""PASSO 2 — baixa os vídeos de fundo (links do Instagram) com o yt-dlp.

Uso: python3 motor/baixar_fundos.py <projeto> [links.txt]
Sem links.txt, lê projetos/<projeto>/entrada.json -> "links". Cada vídeo vira fundos/NN_<id>.mp4, na ordem dos links
(o 01 é o primeiro link, que o usuário costuma querer nos primeiros segundos). Links já baixados são pulados.
O Instagram limita downloads anônimos: em caso de falha, tenta de novo a cada 90 s (até 4 vezes).
"""
import re, subprocess, sys, time
from comum import pasta_projeto, ler_json


def id_do_link(url):
    m = re.search(r'/(?:reel|reels|p|tv)/([A-Za-z0-9_-]+)', url)
    return m.group(1) if m else re.sub(r'\W+', '', url)[-12:]


def baixar(url, destino):
    return subprocess.run(['yt-dlp', '-q', '--no-warnings', '-f', 'bv*[ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b',
                           '--merge-output-format', 'mp4', '-o', str(destino), url]).returncode == 0


if __name__ == '__main__':
    pasta = pasta_projeto(sys.argv[1])
    if len(sys.argv) > 2:
        links = [l.strip() for l in open(sys.argv[2], encoding='utf-8') if l.strip()]
    else:
        links = (ler_json(pasta / 'entrada.json', {}) or {}).get('links', [])
    if not links:
        sys.exit('nenhum link: passe links.txt ou preencha entrada.json')
    (pasta / 'fundos').mkdir(exist_ok=True)
    pendentes = []
    for n, url in enumerate(links, 1):
        destino = pasta / 'fundos' / f'{n:02d}_{id_do_link(url)}.mp4'
        if destino.exists():
            continue
        pendentes.append((n, url, destino))
    for tentativa in range(5):
        falhas = []
        for n, url, destino in pendentes:
            print(f'baixando {n:02d} {url}', flush=True)
            if not baixar(url, destino):
                falhas.append((n, url, destino))
        if not falhas:
            break
        pendentes = falhas
        if tentativa < 4:
            print(f'{len(falhas)} falharam (limite do Instagram); nova tentativa em 90 s', flush=True)
            time.sleep(90)
    else:
        print('NÃO BAIXADOS:', ', '.join(f'{n:02d}' for n, _, _ in pendentes), flush=True)
    print('PASSO 2 (download) PRONTO', flush=True)
