# Cortes verticais de podcast

1. `analisar.py <video> <nome> <de> <ate>`: lê `cuts_<nome>.txt` (cortes de câmera, via `select='gt(scene,0.3)'`) e grava
   `tomadas_<nome>.json` (tipo de plano G/D/A, centro do rosto, banner).
2. `render_corte.py <config.json> [--legendas] [--ate S] [--so-audio]`: monta o corte 1080x1920 com gancho na faixa amarela,
   punch-ins, legendas com palavra de destaque, faixas, light leak, trilha (~-30 LUFS) e efeitos.
   Exemplos de config em `projetos/podcast-nextfit/configs/` (fora do git).
