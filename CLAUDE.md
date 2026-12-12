# Editor talking head

Plataforma pessoal de um criador de conteúdo para editar vídeos verticais "talking head" (ele falando, fundo removido, vídeos de apoio
atrás, legendas e HOOK no estilo do canal). Fale sempre em português do Brasil.

- Fluxo completo, etapa por etapa: skill `/editar-video` (`.claude/skills/editar-video/SKILL.md`).
- Painel no Claude (etapas + trilha de edição): https://claude.ai/artifact/StGWuQq5Pqxz1gtLcU4FcH
  (código em `painel/index.html`; republicar com `publish_files` no slug `d19cf5e8-efcf-46ae-9923-70926365753e`).
- Documento do fluxo e do padrão visual: https://claude.ai/artifact/T2nxqDj1YmZ4gx4rKzSx1m
- Motor em `motor/` (Python + FFmpeg). Vídeos de trabalho em `projetos/<id>/`, fora do git.
- Instalação numa sessão nova: `bash setup.sh`.

Regras que não mudam: braços nunca cortados, sem microfone em cena, fundo sempre rodando, texto queimado dos vídeos de
fundo nunca visível perto da legenda, efeitos sutis, música ~17 dB abaixo da voz (bem de fundo).
