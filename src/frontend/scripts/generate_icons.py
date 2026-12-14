#!/usr/bin/env python3
"""Genera los íconos PNG de la PWA (192, 512, maskable 512 y apple-touch 180).

Requiere Pillow:  pip install pillow
Uso (desde frontend/):  python scripts/generate_icons.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "public" / "icons"
BLUE_TOP = (59, 130, 246)
BLUE_BOTTOM = (30, 64, 175)
GREEN = (22, 163, 74)
SKY = (56, 189, 248)
WHITE = (255, 255, 255)


def draw_icon(size: int, maskable: bool) -> Image.Image:
    scale = 4  # dibujamos grande y reducimos: bordes suaves (antialias)
    canvas = size * scale
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))

    gradient = Image.new("RGBA", (canvas, canvas))
    pixels = gradient.load()
    for y in range(canvas):
        ratio = y / canvas
        color = tuple(int(BLUE_TOP[i] + (BLUE_BOTTOM[i] - BLUE_TOP[i]) * ratio) for i in range(3)) + (255,)
        for x in range(canvas):
            pixels[x, y] = color
    mask = Image.new("L", (canvas, canvas), 0)
    radius = 0 if maskable else int(canvas * 0.22)  # maskable: el sistema recorta la forma
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, canvas - 1, canvas - 1), radius=radius, fill=255)
    image.paste(gradient, (0, 0), mask)

    # Zona segura: el contenido de un ícono maskable debe caber en el 80 % central.
    content = 0.62 if maskable else 0.78
    offset = canvas * (1 - content) / 2

    def point(x: float, y: float) -> tuple[float, float]:
        """Convierte coordenadas del diseño (icon.svg, caja 56..456 × 80..440) al lienzo."""
        return (
            offset + (x - 56) / 400 * canvas * content,
            offset + (y - 80) / 360 * canvas * content,
        )

    draw = ImageDraw.Draw(image)
    house = [point(256, 104), point(408, 224), point(408, 416), point(104, 416), point(104, 224)]
    draw.polygon(house, fill=WHITE)
    leaf = [point(256, 372), point(200, 340), point(186, 290), point(198, 246), point(240, 250),
            point(290, 268), point(302, 314), point(296, 350)]
    draw.polygon(leaf, fill=GREEN)
    cx, cy = point(334, 250)
    r = 24 / 400 * canvas * content
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=SKY)

    return image.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    draw_icon(192, maskable=False).save(OUT / "icon-192.png")
    draw_icon(512, maskable=False).save(OUT / "icon-512.png")
    draw_icon(512, maskable=True).save(OUT / "icon-maskable-512.png")
    # iOS no respeta transparencias: fondo sólido sin esquinas (iOS las redondea solo).
    draw_icon(180, maskable=True).convert("RGB").save(OUT / "apple-touch-icon.png")
    print(f"Íconos generados en {OUT}")


if __name__ == "__main__":
    main()
