---
name: editar-video
description: Edita um vídeo vertical talking head do criador do canal do começo ao fim, uma etapa por vez (base e HOOK, vídeos de fundo, edição e prévia, ajustes e final), usando o motor deste repositório e o painel "Estúdio talking head" no Claude. Use quando ele mandar um vídeo novo, um HOOK, links do Instagram, pedir prévia, ajustes, vídeo final ou disser "confere o painel".
---

# Editar vídeo talking head

Responda sempre em português do Brasil. Faça **uma etapa por vez**, mostre o resultado e espere o criador antes de seguir,
a não ser que ele peça para emendar.

- Painel (página no Claude): https://claude.ai/artifact/StGWuQq5Pqxz1gtLcU4FcH — slug `d19cf5e8-efcf-46ae-9923-70926365753e`
- Banco do painel: um documento por vídeo em `projetos/<id>` (id = nome em minúsculas com hífens, ex.: `hyrox`)
- Documento do fluxo e do padrão visual (Claude Docs): https://claude.ai/artifact/T2nxqDj1YmZ4gx4rKzSx1m
- Motor: `motor/*.py`; cada vídeo vive em `projetos/<id>/` (fora do git: vídeos são grandes)

Antes da primeira etapa de uma sessão nova, rode `bash setup.sh` (instala o que faltar e baixa o modelo de recorte).

## Documento do painel (`projetos/<id>`)

| Campo | Quem escreve | Conteúdo |
|---|---|---|
| `titulo`, `criado`, `atualizado` | ambos | |
| `etapas.{base,fundos,edicao,final}` | Claude | `{status: pendente/andamento/pronto, nota}`: a nota é o que o criador lê no painel |
| `entrada` | painel | `{hook, links[], observacoes}` |
| `duracao`, `palavras` `[[w,s,e]]`, `clips` `[{cod,dur,orientacao,desc,thumb}]` | Claude | vindos de `sincronizar.py exportar` |
| `plano` | ambos | `hook, cenas, zooms, destaques, cta, correcoes, volume_trilha` (mesmo formato do plano.json) |
| `previa` | Claude | `{url, versao, nota, quando}` (url de asset `/_blob/...`) |
| `versoes` | Claude | histórico `[{versao, quando, nota}]` |
| `legenda_post` | ambos | legenda do Instagram |
| `pedido` | painel | `{tipo: passo1/baixar/previa/ajuste/final, nota, quando}`; ao atender, grave `pedido.atendido = true` |

Escreva com `db_write` op `merge` (com `ifVersion` da última leitura). Para ler: `db_get` com `as_file: true` e
`python3 motor/sincronizar.py importar <id> <arquivo>` aplica no plano.json o que ele mudou na trilha de edição.
Miniaturas e prévias vão para o painel com `upload_asset`; guarde as urls em `projetos/<id>/painel_assets.json`
(`{"thumbs": {cod: url}, "previa": {url, versao, nota, quando}}`) e rode `sincronizar.py exportar <id>`: o
`painel.json` gerado é o conteúdo para o `merge`.

## "Confere o painel"

1. `db_get` do projeto (as_file) → veja `pedido` e o que mudou (`importar`).
2. Atenda o pedido pela etapa correspondente abaixo, atualize `etapas`, `previa`, `versoes` e marque `pedido.atendido`.

## Etapa 1 — Base e HOOK

Entrada: vídeo principal (já sem pausas de respiração) e o texto do HOOK.

1. Crie o projeto no painel se não existir (`db_write` set com `etapas` pendentes, `entrada`, `plano` vazio, `versoes: []`).
2. `python3 motor/preparar.py <id> <video>` (rode em segundo plano; o recorte leva ~1 min por 10 s de vídeo na CPU).
   Gera principal_1080.mp4, mascara.mkv, palavras.json, transcricao.txt e plano.json com o enquadramento calculado.
3. Revise transcricao.txt: nomes próprios e marcas costumam sair errados (ex.: "Hirox" → HYROX). Procure também
   **buracos** de mais de 1 s entre frases (o Whisper às vezes pula frases curtas como "Número 6, descanso como serviço"):
   transcreva só o trecho de novo (faster-whisper com as amostras do audio16k.wav) e insira as palavras em
   palavras.json (guarde o original em palavras_whisper.json) **antes** de montar índices. Corrija em
   `plano.correcoes` (índice da palavra → texto; `null` esconde da legenda).
4. Confira o enquadramento num quadro de teste (`renderizar.py <id> teste.mp4 --ate 3`): topo da cabeça em 42–47% da
   altura, cabeça ~27% da largura, corpo 75–85% da largura, centralizado, **braços nunca cortados**, **sem microfone**.
5. HOOK: duas linhas em maiúsculas (`plano.hook.linhas`), fixo sem animação até `ate_palavra` (~4–5 s). Se o valor vier
   com ponto decimal (R$3.6), pergunte se prefere o formato brasileiro (R$3,6).
6. Exporte para o painel e marque `etapas.base = pronto`.

- Vídeo do avatar (HeyGen, "Avatar talking head"): entra como vídeo principal, igual a uma gravação. Ele exporta em
  25 fps; o `preparar.py` já converte para 30 fps.

## Etapa 2 — Vídeos de fundo

1. Links vêm da conversa ou de `entrada.links`. `python3 motor/baixar_fundos.py <id>` (yt-dlp; o Instagram limita
   downloads anônimos, o script tenta de novo a cada 90 s). O primeiro link é o `01` e entra nos primeiros segundos.
2. `python3 motor/folhas.py <id>`: olhe cada `folhas/NN.jpg` (com mais de ~15 vídeos, divida as folhas entre 3 agentes
   em paralelo, cada um gravando um JSON de descrições) e escreva em `clips.json` → `desc` o que aparece e em que
   segundos, inclusive **textos queimados** (legendas, títulos) e onde estão.
   Quando ele manda os links agrupados por trecho da fala ("Recovery:", "Alunos 50+:"...), guarde o grupo de cada
   código em `entrada.json → secoes` e use cada grupo só no seu trecho.
   Para reaproveitar vídeos de outro projeto: `ln -sfn ../<outro>/fundos projetos/<id>/fundos` e copie o `clips.json`.
   Confira os segundos exatos de cada take com quadros soltos (`-ss`), não só pela folha: as descrições têm folga de ~0,5 s.
3. Envie `thumbs/*.jpg` com `upload_asset` (até 25 por chamada), exporte e marque `etapas.fundos = pronto`.
   Documento grande (muitas palavras/clips): grave o JSON num arquivo do projeto e use `db_write_files` (merge).

## Etapa 3 — Edição e prévia

Monte `plano.json`:
- `cenas`: `{de: índice da palavra, clip, em: segundo inicial no clip, zoom?, ancora_y?, som?: "whoosh"}`. Fundo sempre
  presente e ligado ao que está sendo dito; troca a cada 1–2,5 s; os takes **mais chamativos nos primeiros segundos**.
  Texto queimado no clip nunca pode aparecer perto da legenda (≈75% da altura): use `zoom` 1.3–1.5 com `ancora_y`
  0 (topo) ou 1 (base) para tirá-lo do quadro, ou escolha outro trecho. Vídeos horizontais: `"modo": "caixa"` mostra o quadro inteiro numa faixa acima da cabeça (`caixa_y` 0.12) sobre uma cópia desfocada; sem isso são cortados ao centro (`ancora_x` move o corte).
  Sem clip que combine: `"clip": "escritorio"` (fundo fixo, levemente desfocado).
- `zooms`: `[[de, ate)]` em índices de palavra, só nas frases de ênfase (5–8 por minuto).
- Evite takes com pessoa falando para a câmera, telas com texto, paredes com frases e cartelas de logo; confira na
  folha da prévia e troque antes de mandar.
- `destaques`: 2 ou 3 números/frases mais fortes, `{texto: [...], de, ate}` (faixa amarela, com pop).
- `cta`: `{texto: ["COMENTA:", "“QUERO”"], de}` nos últimos 3–5 s.
- `topicos` (vídeos em lista, "7 tendências", "5 erros"...): `[{de, numero, titulo, dur?}]`, um por item, `de` = palavra
  que abre o item. Selo discreto no alto (12,5% da altura): número em quadrado amarelo + título branco em tarja escura
  translúcida, margem ≥140 px nas laterais, sobe com fade e sai após `dur` (padrão 4 s). Títulos curtos (até ~26 letras).
- Palavras com hífen que o Whisper separa ("bem -estar", "check -up"): junte em `correcoes` (a anterior recebe a
  palavra inteira, a seguinte fica `""`).
- Whoosh só nas trocas de destaque (no máximo um efeito chamativo a cada 8–10 s).
- Música: gere com o Kairogen (`generate_audio` kind music, instrumental, ~duração + 4 s; ~10 créditos) no clima do
  assunto — o padrão aprovado é **enérgico e forte**, batida marcada do começo ao fim. Salve em `audio/trilha.mp3`.
  Se houver silêncio no começo, ajuste `trilha_inicio`. Volume padrão `volume_trilha` 0.0285 (≈17 dB abaixo da voz, baixado 8 dB no vídeo da Panobianco;
  com ducking); o motor já abaixa mais 4 dB a música e os efeitos no CTA final.

Renderize: `python3 motor/renderizar.py <id> projetos/<id>/previa_vN.mp4` (~9 min para 70 s; em segundo plano). Antes de
mostrar, confira uma folha de quadros (`ffmpeg ... -vf "fps=1/2.5,scale=270:480,tile=7x4"`) procurando texto queimado,
corte de braço, legenda colidindo e transições. Mande a prévia com `SendUserFile` (display render), gere a versão
leve (`sincronizar.py web`), envie ao painel com `upload_asset`, atualize `previa`, `versoes` e `etapas.edicao`.

## Etapa 4 — Ajustes e final

- Ajuste pelo que ele pedir na conversa ou no painel (`importar`). Mudou só música/efeitos: `--so-audio` (~2 min).
- Toda decisão de estilo nova entra no documento do fluxo (Claude Docs) **e** nos padrões do motor (`comum.PADRAO`,
  renderizar.py) para valer nos próximos vídeos.
- Aprovado: entregue o MP4 final 1080×1920 com `SendUserFile` e marque `etapas.final = pronto`.
- Legenda do post: curta, com SEO e palavras-chave do vídeo, CTA igual ao do vídeo e **no máximo 5 hashtags**; use só
  números que ele fala no vídeo. Grave em `legenda_post`.

## Padrão visual (resumo; detalhes no documento do fluxo)

Fonte Bebas Neue. HOOK e destaques: maiúsculas pretas em faixa amarela (#FAC41E) de borda irregular, uma faixa por linha,
acima da cabeça. Legendas: brancas com sombra leve, 2–4 palavras, ~75% da altura sobre a camiseta. Transição de fundo com
desfoque rápido; zoom lento no fundo; efeitos sutis, sem poluir. Mais vídeos e imagens reais do que grafismos.
