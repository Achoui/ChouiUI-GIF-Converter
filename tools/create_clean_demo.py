from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "media" / "clean-inventory-overlay-demo.gif"
OUT.parent.mkdir(parents=True, exist_ok=True)

# A neutral content layer keeps the README evidence focused on the inventory
# geometry. Real conversions still use the GIF selected by the user.
frames = []
for shade in (15, 17, 15):
    frame = Image.new("RGB", (374, 211), (shade, shade + 1, shade + 3))
    draw = ImageDraw.Draw(frame)
    draw.rectangle((1, 1, 372, 209), outline=(31, 33, 38), width=2)
    frames.append(frame)

frames[0].save(
    OUT,
    save_all=True,
    append_images=frames[1:],
    duration=[180, 180, 180],
    loop=0,
    optimize=False,
)
print(OUT)
