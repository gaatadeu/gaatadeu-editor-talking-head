# Editor talking head

Plataforma para editar vídeos verticais (1080×1920) no formato talking head, em quatro etapas, dentro do Claude.

| Etapa | Você | O motor |
|---|---|---|
| 1. Base e HOOK | manda o vídeo já sem pausas e o HOOK | converte, remove o fundo, transcreve, calcula o enquadramento |
| 2. Vídeos de fundo | manda os links do Instagram | baixa, analisa cada vídeo e anota o que aparece |
| 3. Edição e prévia | revisa a prévia e a trilha de edição no painel | monta fundos, zooms, legendas, HOOK, destaques, CTA, música e efeitos |
| 4. Ajustes e final | pede ajustes ou aprova | refaz o que mudou e entrega o MP4 final + a legenda do post |

## Peças

- **Painel** (`painel/index.html`), publicado no Claude: etapas, HOOK, links, prévia, trilha de edição (linha do tempo
  com cenas, textos, zooms, sons e a fala clicável), desfazer/refazer, pedidos e legenda do post.
- **Motor** (`motor/`):
  - `preparar.py` — etapa 1
  - `baixar_fundos.py`, `folhas.py` — etapa 2
  - `renderizar.py` — prévia e final (`--ate`, `--so-audio`)
  - `sincronizar.py` — ponte entre a pasta do projeto e o painel
- **Assets**: fonte Bebas Neue, fundo de escritório, sons de whoosh e pop.
- **Skill** `/editar-video`: o passo a passo que o Claude segue.

## Começar numa sessão nova

```bash
bash setup.sh
```

Depois, na conversa: "novo vídeo" e mande o arquivo, ou "confere o painel".
