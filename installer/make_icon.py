"""Generates installer/icon.ico (teal rounded square with a white M)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "icon.ico"
SIZE = 256
img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)
draw.rounded_rectangle((10, 10, SIZE - 10, SIZE - 10), radius=60, fill=(15, 118, 110, 255))
# subtle lighter highlight arc at the top
draw.rounded_rectangle((22, 22, SIZE - 22, SIZE - 22), radius=50, outline=(255, 255, 255, 46), width=6)
font_path = Path(r"C:\Windows\Fonts\segoeuib.ttf")
font = ImageFont.truetype(str(font_path), 150) if font_path.is_file() else ImageFont.load_default()
bbox = draw.textbbox((0, 0), "M", font=font)
w, h = bbox[2] - bbox[0], bbox[3] - bbox[1]
draw.text(((SIZE - w) / 2 - bbox[0], (SIZE - h) / 2 - bbox[1]), "M", font=font, fill=(255, 255, 255, 255))
img.save(OUT, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")
