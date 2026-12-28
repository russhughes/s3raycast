"""Benchmark the same camera path on a Guition ESP32-4848S040C_I."""
from array import array
import gc
import math
import time
import s3raycast
import tft_config

if __name__ == "__main__":
    from sprites import ACTORS, add_sprites
else:
    from .sprites import ACTORS, add_sprites

WORLD = bytes([
    1,1,1,1,1,1,1,1,1,1,
    1,0,0,0,0,0,0,0,0,1,
    1,0,2,0,0,0,2,2,0,1,
    1,0,0,0,0,0,0,0,0,1,
    1,0,0,0,0,0,0,0,0,2,
    2,0,0,0,0,0,0,0,0,2,
    1,0,2,0,0,0,0,2,0,1,
    1,0,2,0,0,0,0,2,0,1,
    1,0,0,0,0,0,0,0,0,1,
    1,1,1,1,1,1,1,1,1,1,
])


def make_wall(tile):
    """Generate a repeating wall without external assets.

    Args:
        tile: 1 for fired brick or 2 for glazed blue tiles.

    Returns:
        A row-major 64 by 64 RGB565 array.
    """
    pixels = array("H", [])
    for y in range(64):
        for x in range(64):
            grain = (x * 13 + y * 7 + x * y) % 4
            if tile == 1:
                u = (x + 16 * (y // 16)) % 32
                v = y % 16
                color = 0x9a05 + (grain + (y // 16) % 2) * 0x0821
                if u < 2 or v < 2:
                    color = 0xb555
                elif u == 2 or v == 2:
                    color = 0xe48a
                elif u == 31 or v == 15:
                    color = 0x71a3
            else:
                u, v = x % 16, y % 16
                color = 0x2455 + grain * 0x0021
                if u == 0 or v == 0:
                    color = 0x18c5
                elif u == 1 or v == 1:
                    color = 0x767d
                elif u == 15 or v == 15:
                    color = 0x11af
            pixels.append(color)
    return pixels


def benchmark(display, size, direct, textured=True, fade=6, frames=100, actors=False):
    """Measure drawing, optional copying and presentation separately.

    Args:
        display: Initialized 480 by 480 s3lcd display.
        size: Number of columns and rows to render, 240 or 480.
        direct: Whether to render directly into the display.
        textured: Use procedural 64 by 64 wall textures.
        fade: Depth in cells at which walls reach minimum brightness, or zero.
        frames: Number of timed frames for one camera orbit.
        actors: Draw eight Tiny Dungeon sprites and move the first knight.
    """
    camera = s3raycast.Raycaster(size, size)
    camera.map(WORLD, 10, 10)
    if textured:
        camera.texture(1, make_wall(1), 64, 64)
        camera.texture(2, make_wall(2), 64, 64)
    camera.shading(fade)
    if actors:
        add_sprites(camera)
    target = display if direct else bytearray(480 * 480 * 2)
    scale = 480 // size
    gc.collect()
    draw = copy = show = 0
    start = time.ticks_us()
    for i in range(frames):
        angle = i * 2 * math.pi / frames
        x = 5 + 1.4 * math.sin(angle)
        y = 4.5 - 1.4 * math.cos(angle)
        t0 = time.ticks_us()
        if actors:
            camera.move(0, 6.8 + 0.35 * math.sin(2 * angle), 3.5)
        camera.render(target, x, y, angle, scale)
        t1 = time.ticks_us()
        if not direct:
            display.blit_buffer(target, 0, 0, 480, 480)
        t2 = time.ticks_us()
        display.show()
        t3 = time.ticks_us()
        draw += time.ticks_diff(t1, t0)
        copy += time.ticks_diff(t2, t1)
        show += time.ticks_diff(t3, t2)
    elapsed = time.ticks_diff(time.ticks_us(), start)
    print("sprites", len(ACTORS) if actors else 0, size, "textured" if textured else "solid", "fade", fade, "direct" if direct else "buffer", "FPS", frames * 1000000 / elapsed,
          "us/frame: render", draw // frames, "blit", copy // frames, "show", show // frames)


# Set True to let the RGB panel swap drawing buffers at VSYNC.
ZERO_COPY = True
SPRITE_DEMO = True
# Use None for the board default. The sprite scene benefits from extra time before VSYNC.
PANEL_HZ = 8_000_000 if SPRITE_DEMO else 9_000_000
def main():
    """Run the benchmark when launched directly."""
    display = tft_config.config(zero_copy=ZERO_COPY, freq=PANEL_HZ)
    display.init()
    try:
        print("zero_copy", ZERO_COPY)
        for size in (240, 480):
            if SPRITE_DEMO:
                benchmark(display, size, True)
                benchmark(display, size, True, actors=True)
            else:
                for textured in (False, True):
                    for fade in (0, 6):
                        benchmark(display, size, True, textured, fade)
    finally:
        display.deinit()


if __name__ == "__main__":
    main()
