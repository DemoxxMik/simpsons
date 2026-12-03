"""Génère les icônes de l'appli (donut rose sur fond jaune) sans dépendance.

Usage : python scripts/make_icons.py
Produit icons/icon-192.png, icon-512.png, icon-maskable-512.png,
apple-touch-icon.png (180) et favicon-32.png.
"""

import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "icons"

BG = (248, 218, 98)        # jaune pastel du site (#f8da62)
DOUGH = (214, 160, 92)     # pâte dorée
DOUGH_DARK = (176, 122, 62)
ICING = (242, 150, 186)    # glaçage rose
SPRINKLES = [(255, 255, 255), (111, 195, 223), (139, 209, 124), (255, 255, 255),
             (248, 218, 98), (111, 195, 223), (255, 255, 255), (139, 209, 124),
             (248, 218, 98), (255, 255, 255), (111, 195, 223), (139, 209, 124)]

# Vermicelles : (angle en degrés, rayon, orientation en degrés), en unités du donut.
SPRINKLE_POS = [(15, .62, 40), (55, .78, -20), (95, .58, 75), (130, .80, 10),
                (165, .64, -50), (200, .79, 60), (235, .60, 0), (270, .80, -35),
                (300, .62, 85), (330, .79, 25), (80, .74, -70), (250, .72, 45)]


def capsule_dist(px, py, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / (abx * abx + aby * aby)))
    dx, dy = px - (ax + t * abx), py - (ay + t * aby)
    return math.hypot(dx, dy)


def build_sprinkles(scale):
    segs = []
    for (ang, rad, rot), color in zip(SPRINKLE_POS, SPRINKLES):
        a = math.radians(ang)
        cx, cy = math.cos(a) * rad * scale * 0.27, math.sin(a) * rad * scale * 0.27
        # rad est relatif au rayon extérieur du glaçage (≈ 0.27 * scale)
        r = math.radians(rot)
        half = 0.022 * scale
        dx, dy = math.cos(r) * half, math.sin(r) * half
        segs.append((cx - dx, cy - dy, cx + dx, cy + dy, color))
    return segs


def color_at(x, y, scale, sprinkles):
    """x, y centrés sur le donut ; scale = taille du donut (1 = icône entière)."""
    r = math.hypot(x, y)
    theta = math.atan2(y, x)
    outer, hole = 0.30 * scale, 0.105 * scale
    if r > outer or r < hole:
        return BG
    icing_out = (0.265 + 0.014 * math.sin(7 * theta) + 0.006 * math.sin(13 * theta + 1)) * scale
    icing_in = (0.135 + 0.008 * math.sin(5 * theta + 2)) * scale
    if icing_in < r < icing_out:
        for ax, ay, bx, by, col in sprinkles:
            if capsule_dist(x, y, ax, ay, bx, by) < 0.0085 * scale:
                return col
        return ICING
    # pâte : un peu plus sombre sur le bord extérieur bas pour donner du volume
    shade = max(0.0, (y / outer)) * max(0.0, (r - icing_out) / (outer - icing_out + 1e-9))
    return tuple(round(d + (dd - d) * shade * 0.8) for d, dd in zip(DOUGH, DOUGH_DARK))


def render(size, scale=1.0, ss=4):
    sprinkles = build_sprinkles(scale)
    rows = []
    for j in range(size):
        row = bytearray()
        for i in range(size):
            acc = [0, 0, 0]
            for sj in range(ss):
                for si in range(ss):
                    x = (i + (si + 0.5) / ss) / size - 0.5
                    y = (j + (sj + 0.5) / ss) / size - 0.5
                    c = color_at(x, y, scale, sprinkles)
                    acc[0] += c[0]; acc[1] += c[1]; acc[2] += c[2]
            n = ss * ss
            row += bytes((round(acc[0] / n), round(acc[1] / n), round(acc[2] / n)))
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    h, w = len(rows), len(rows[0]) // 3
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    path.write_bytes(png)


def main():
    OUT.mkdir(exist_ok=True)
    # Icônes « any » : donut en grand. Icône « maskable » : donut réduit pour
    # rester dans la zone de sécurité quand Android découpe l'icône en cercle.
    jobs = [
        ("icon-512.png", 512, 1.45, 3),
        ("icon-192.png", 192, 1.45, 4),
        ("apple-touch-icon.png", 180, 1.35, 4),
        ("favicon-32.png", 32, 1.6, 6),
        ("icon-maskable-512.png", 512, 1.1, 3),
    ]
    for name, size, scale, ss in jobs:
        write_png(OUT / name, render(size, scale, ss))
        print("écrit", OUT.relative_to(ROOT) / name)


if __name__ == "__main__":
    main()
