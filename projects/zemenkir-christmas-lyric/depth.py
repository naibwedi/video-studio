"""Depth map for the background (Depth Anything V2 Small, Apache-2.0).
Writes assets/bg.png (2720x1530 colour) and assets/depth.png (16-bit, near = bright)."""
from PIL import Image
import numpy as np
from transformers import pipeline
img = Image.open('flow-source/bgA.jpg').convert('RGB')
img.save('assets/bg.png')
pipe = pipeline('depth-estimation', model='depth-anything/Depth-Anything-V2-Small-hf', device='cpu')
d = np.array(pipe(img)['predicted_depth'].squeeze(), dtype=np.float32)
d = np.array(Image.fromarray(d).resize(img.size, Image.BICUBIC))
d = (d - d.min()) / (d.max() - d.min())
Image.fromarray((d * 65535).astype(np.uint16)).save('assets/depth.png')
Image.fromarray((d * 255).astype(np.uint8)).resize((680, 383)).save('build/depth-preview.png')
print('depth ok', d.shape)
