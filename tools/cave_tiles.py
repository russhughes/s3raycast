"""Bake periodic, faceted rock into little-endian RGB565 for the Guition."""

import math
from pathlib import Path
import random
import struct

N = 48
# Shadow to lit stone, mineral seam, secondary deposits.
PALETTES = (
    "171421 29212c 382b35 483439 583e3b 6c4e43 815e4d 987259 ad896d cca683 "
    "823719 c65a21 f59638 ffdd88 26463e 386957 519577 92c89c",
    "0c1023 151d34 202945 293857 314868 405978 516d8a 66859b 89a7b6 b6ccd3 "
    "11516c 168da4 43d4e6 dbffff 3d3366 604792 996dca e0bdff",
    "120e1b 211625 301e30 402536 502d3c 643542 794348 91514a ae6955 ce9070 "
    "a4211d f54b13 ff9a1c fff199 642033 9d3041 ea5361 ffaba0",
)


def delta(a, b, size):
    """Return the signed shortest offset on a repeating tile."""
    return (a - b + size / 2) % size - size / 2


def stone(tile, size=N):
    """Cut irregular rock facets and add depth along their fractured edges.

    Args:
        tile: Zero-based pattern index.
        size: Edge length in pixels.

    Returns:
        One row-major tile of palette indices.
    """
    rng = random.Random(3725 + tile)
    sites = [(rng.randrange(size), rng.randrange(size), rng.randrange(4, 7))
             for _ in range((14, 22, 12, 17, 16, 19, 13, 15)[tile])]
    if size == 64:
        sites.extend((rng.randrange(size), rng.randrange(size), rng.randrange(4, 7))
                     for _ in range(18))
    stretch = (1.15, 1.6, .72, 2.25, 1.35, 1, .9, 1.3)[tile]
    period = N / size
    pixels = bytearray()
    for y in range(size):
        for x in range(size):
            # Distort the fracture lines without introducing a visible seam.
            u = x + 1.2 * math.sin(y * period * math.pi / 8) + .5 * math.cos((y+x)*period*math.pi/4)
            v = y + 1.6 * math.sin(x * period * math.pi / 12) + .5 * math.sin((x-y)*period*math.pi/6)
            distances = []
            for a, b, base in sites:
                dx, dy = delta(u, a, size), delta(v, b, size) * stretch
                distances.append((math.hypot(dx, dy), dx, dy, base))
            distances.sort()
            r, dx, dy, base = distances[0]
            gap = distances[1][0] - r
            light = (-.5 * dx - dy) / (1 + r)
            level = base + round(light * (3 if gap < 2.6 else 1.4))
            level += rng.choice((0, 0, 0, 0, -1, 1))
            color = max(1, min(9, level))
            if gap < .62:
                color = 0 if light < 0 else 1
            elif gap < 1.15 and light < 0:
                color = 2
            if tile == 4 and gap < 1.35 and math.sin((x+y)*math.pi/24) > -.45:
                color = 10 + int(gap < .86) + int(gap < .46) + (rng.randrange(6) == 0)
            if tile == 5 and dy < -2 and gap < 4 and math.cos(x*math.pi/12) > -.3:
                color = 14 + rng.randrange(2) + int(gap < 2) + int(gap < 1)
            pixels.append(color)
    if tile >= 6:
        # Faceted shards, with a bright cap and a recessed side.
        for cx, cy, h, lean in ((17, 32, 14, -5), (25, 33, 23, 3),
                                (32, 35, 12, 6), (21, 37, 9, -2)):
            for j in range(h):
                x = cx + round(lean * j / h)
                width = min(h // 5, h - j - 1, j + 1)
                for i in range(-width-1, width+2):
                    c = 10 if tile == 6 else 14
                    if abs(i) > width:
                        c = 1
                    else:
                        c += 3 if j >= h - 4 or i == -1 else 2 if i < 0 else int(i < width)
                    pixels[(cy-j)*N+x+i] = c
    return pixels


def bake():
    """Write the three floor sets in texture ID order."""
    tiles = [stone(i) for i in range(8)]
    target = Path(__file__).resolve().parents[1] / "raycast_examples" / "caves.bin"
    with target.open("wb") as out, target.with_name("stone.bin").open("wb") as floors:
        for depth, ramp in enumerate(PALETTES):
            colors = []
            for value in ramp.split():
                r, g, b = bytes.fromhex(value)
                colors.append(struct.pack("<H", (r >> 3) << 11 | (g >> 2) << 5 | b >> 3))
            # A quieter palette keeps pickups distinct from the paving.
            paving = stone(depth, 64)
            floors.write(b"".join(colors[min(8, max(1, p - 1))] for p in paving))
            for tile in tiles:
                out.write(b"".join(colors[p] for p in tile))


if __name__ == "__main__":
    bake()
