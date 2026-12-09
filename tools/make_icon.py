"""Gera assets/icon.png e assets/icon.ico (trajetória em zigue-zague sobre fundo azul)."""
import os

from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")


def draw(size=512):
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([s * 0.04, s * 0.04, s * 0.96, s * 0.96], radius=s * 0.2, fill=(29, 78, 216, 255))
    d.rounded_rectangle([s * 0.16, s * 0.16, s * 0.84, s * 0.84], radius=s * 0.1, outline=(255, 255, 255, 120),
                        width=max(2, s // 90))
    pts = []
    rows = 6
    for i in range(rows):
        y = s * (0.24 + 0.52 * i / (rows - 1))
        xs = (s * 0.26, s * 0.74) if i % 2 == 0 else (s * 0.74, s * 0.26)
        pts += [(xs[0], y), (xs[1], y)]
    d.line(pts, fill=(255, 255, 255, 255), width=max(3, s // 40), joint="curve")
    r = s * 0.035
    x, y = pts[0]
    d.ellipse([x - r, y - r, x + r, y + r], fill=(34, 197, 94, 255))
    return img


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    big = draw(512)
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, "icon.png"))
    big.save(os.path.join(OUT, "icon.ico"), sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("ok")
