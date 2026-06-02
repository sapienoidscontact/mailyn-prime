"""Convert favicon.jpg to icon.ico and icon.png for Electron."""
from PIL import Image
from pathlib import Path

src     = Path(__file__).parent.parent / 'frontend' / 'public' / 'favicon.jpg'
out_ico = Path(__file__).parent.parent / 'installer-assets' / 'icon.ico'
out_png = Path(__file__).parent.parent / 'installer-assets' / 'icon.png'

img = Image.open(src).convert('RGBA')

# Save 256x256 PNG (electron-builder fallback)
img.resize((256, 256), Image.LANCZOS).save(out_png, format='PNG')
print(f'PNG written to {out_png}')

# Build ICO with explicit sizes list — Pillow needs each size as a separate Image
sizes = [16, 32, 48, 64, 128, 256]
frames = [img.resize((s, s), Image.LANCZOS) for s in sizes]
# Save using the largest as base, passing smaller ones as append_images
frames[-1].save(
    out_ico,
    format='ICO',
    append_images=frames[:-1],
    sizes=[(s, s) for s in sizes],
)
print(f'ICO  written to {out_ico}')
