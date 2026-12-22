"""Detecta rostos (YuNet) num quadro do vídeo: devolve [(cx, cy, w) em frações do quadro], da esquerda p/ direita."""
import cv2, subprocess, numpy as np, sys
M = "/home/user/gaatadeu-editor-talking-head/modelos/face_detection_yunet_2023mar.onnx"
W, H = 1280, 720
_det = None
import threading
_lock = threading.Lock()

def quadro(src, t, rot=0):
    vf = ("transpose=2," if rot == -90 else "") + f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}"
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", src, "-frames:v", "1", "-vf", vf,
                        "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True)
    return np.frombuffer(p.stdout, np.uint8).reshape(H, W, 3) if len(p.stdout) == W * H * 3 else None

def rostos(img, conf=0.6):
    global _det
    with _lock:
        if _det is None:
            _det = cv2.FaceDetectorYN.create(M, "", (W, H), conf, 0.3, 50)
        _, f = _det.detect(img)
    if f is None: return []
    out = [((x + w / 2) / W, (y + h / 2) / H, w / W, float(s)) for x, y, w, h, *_, s in f]
    return sorted([o for o in out if o[2] > 0.012], key=lambda o: o[0])

if __name__ == "__main__":
    img = quadro(sys.argv[1], float(sys.argv[2]))
    print(rostos(img))
