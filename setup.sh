#!/usr/bin/env bash
# Prepara uma sessão nova: dependências do motor e modelo de recorte. Pode rodar mais de uma vez.
set -e
cd "$(dirname "$0")"
command -v ffmpeg >/dev/null || (apt-get update -qq && apt-get install -y -qq ffmpeg)
python3 -m pip install -q --disable-pip-version-check numpy opencv-python-headless pillow onnxruntime faster-whisper yt-dlp
mkdir -p modelos projetos
[ -s modelos/rvm_mobilenetv3_fp32.onnx ] || curl -sSfL -o modelos/rvm_mobilenetv3_fp32.onnx \
  https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx
python3 -c "import cv2, PIL, onnxruntime, faster_whisper; print('motor pronto')"
