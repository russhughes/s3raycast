"""Benchmark the same camera path on a Guition ESP32-4848S040C_I."""
from array import array
import gc
import math
import time
import s3raycast
import tft_config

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



# Kenney Tiny Dungeon 1.0 (CC0), https://kenney.nl/assets/tiny-dungeon
# Exterior ink removed in the packed sprites. 0 is transparent, 1 is interior ink.
ART = (
    # Knight, tile_0096.png
    ((0xf81f, 0x3926, 0xc65b, 0x8cd6, 0x530f, 0xbb69),
     "0000000000000000000000000000000000000000000000000000000220000000"
     "0000032222300000000043222234000000003333333300000000331313130000"
     "0000331313130000000033333333000000022111111220000002232222322000"
     "0044332442334400004405555550440000000440044000000000022002200000"
    ),
    # Wizard, tile_0084.png
    ((0xf81f, 0x3926, 0x9a74, 0xd3ba, 0x8cd6, 0xf610, 0x2148, 0xc65b, 0xbb69, 0xadb9),
     "0000000000000000000000000000000000002222000000000002122222000000"
     "0000022222200000000233333333200000032111111230000002455555542000"
     "0000456656650000000005577750000000002545554200000055227777725500"
     "0055227777725500002218777771220000221227792122000000227772200000"
    ),
    # Slime, tile_0108.png
    ((0xf81f, 0x3926, 0x6ffa, 0x4716, 0x24ad),
     "0000000000000000000000000000000000000000000000000000000000000000"
     "0000002222000000000003222230000000000333333000000000031331300000"
     "0000431331340000000043333334000000034331133430000003433113343000"
     "0000033333300000000000333300000000000000000000000000000000000000"
    ),
    # Potion, tile_0115.png
    ((0xf81f, 0x3926, 0xbb69, 0xed2d, 0x8cd6, 0xc65b, 0xfb8d, 0xea26),
     "0000000000000000000000000000000000000000000000000000000000000000"
     "0000002332000000000000233200000000000004400000000000000550000000"
     "0000006666000000000007666670000000000777777000000000077777700000"
     "0000007777000000000000000000000000000000000000000000000000000000"
    ),
)
ACTORS = (
    (10, 6.8, 3.5, 0.88), (11, 8.4, 4.7, 0.90),
    (12, 6.1, 6.7, 0.55), (13, 5.5, 6.9, 0.40),
    (10, 3.4, 6.3, 0.88), (11, 1.5, 5.4, 0.90),
    (12, 2.2, 3.4, 0.55), (13, 4.3, 1.6, 0.40),
)


def add_sprites(camera):
    """Register shared textures and place eight floor-standing billboards.

    Args:
        camera: Raycaster with wall textures already configured.
    """
    for index, (palette, data) in enumerate(ART):
        pixels = array("H", (palette[int(digit, 16)] for digit in data))
        camera.texture(10 + index, pixels, 16, 16)
    camera.sprites(ACTORS)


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
