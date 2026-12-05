"""Depth map for one photo (Depth Anything V2 Small, runs locally on the Mac's GPU via MPS, free).

  depth_one.py <photo> <out_depth.png> [max_px]

Writes a 16-bit PNG the size of the (resized) photo, near = white. Run with the Python that has
torch + transformers (the D'Almeida video venv: ~/projects/dalmeida-videos/.venv/bin/python).
"""
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps
from transformers import pipeline

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
max_px = int(sys.argv[3]) if len(sys.argv) > 3 else 2400
img = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
img.thumbnail((max_px, max_px))
dev = "mps" if torch.backends.mps.is_available() else "cpu"
pipe = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=dev)
d = pipe(img)["predicted_depth"].squeeze().float().cpu().numpy()
d = (d - d.min()) / max(1e-6, d.max() - d.min())
Image.fromarray((d * 65535).astype(np.uint16)).resize(img.size, Image.BICUBIC).save(dst)
img.save(dst.with_name(dst.stem.replace("_depth", "") + "_photo.jpg"), quality=93)
print(dst)
