# s3raycast

**s3raycast** turns a grid map, textures and a camera position into a first-person view. The C module draws the pixels. Your MicroPython code controls movement, collisions and game rules.

## Get started

To play Crystal Run or The Sunless Vault on Linux x86-64 or Windows x64, [download the desktop package](docs/inside-the-vault.md#desktop-play). It includes both games and s3raycast v0.2.0. No build or GitHub account is required.

To work from source, clone the repository.

```sh
git clone https://github.com/russhughes/s3raycast.git
cd s3raycast
```

For [Crystal Run in a terminal](docs/tutorial.md#on-a-computer), you need MicroPython v1.29.0 and the Unix build tools. For ESP32-S3 displays, build with [s3lcd v0.12.0](docs/boards.md#before-building-for-esp32-s3).

Upgrading from v0.1.0? The examples moved from `examples/` to `raycast_examples/`. Include `sprites.py` when updating the games on a board.

## Choose a setup

| I want to… | Start here | What I’ll see |
|---|---|---|
| Play Crystal Run in a color window | [Download the package](docs/inside-the-vault.md#desktop-play) or [build Unix MicroPython with SDL2](docs/tutorial.md#unix-window) | A 960 × 640 window. Press W to walk or A/D to turn. |
| Try the renderer in a terminal | [Build Unix MicroPython and run Crystal Run](docs/tutorial.md#on-a-computer) | A text view in the terminal. Type a command and press Enter. |
| Try it on an ESP32-S3 | [Build the display firmware](#build), then [run Crystal Run](docs/tutorial.md#on-an-esp32-s3) | A color view on the LCD. Type commands over USB. |
| Play The Sunless Vault | [Install the campaign](docs/inside-the-vault.md#install-the-campaign) or [start playing](docs/sunless-vault.md#start-playing) | Play on an ESP32-S3 or [in an SDL2 window](docs/inside-the-vault.md#desktop-play) with Xbox or keyboard controls. |

**Which Unix build do I need?** The terminal build includes `s3raycast` alone. The window build adds the SDL2 backend from `s3lcd_sdl2/src`. Both run Crystal Run. The window build also runs The Sunless Vault.

On the ESP32-S3, `s3lcd` drives the physical panel. Build both C modules into the same firmware. The standard s3lcd firmware omits `s3raycast`.

![Three dungeon floors rendered by s3raycast](docs/images/caverns.png)

[Camera API](#standalone-rgb565-output) · [Display output](#optional-s3lcd-output) · [How the campaign works](docs/inside-the-vault.md) · [Benchmarks](docs/benchmarks.md) · [Offline handbook](docs/handbook.html)

## How the camera works

A map is a rectangle of cells. A zero is open space and a positive byte selects a wall. A player standing at (1.5, 1.5) is in the middle of cell (1, 1). The camera traces one ray for each vertical column. At each step it crosses whichever horizontal or vertical grid boundary is nearer. This is the digital differential analyzer (DDA) algorithm. The first solid cell supplies the wall color or texture.

The camera uses forward depth to project wall height. That keeps a flat wall straight across the screen. It also uses those depths to hide objects behind walls. Your game chooses where objects are, which ones are solid and what happens when you reach them.

The Python examples below build on the same camera. Choose your [setup](#choose-a-setup) before running the examples.

## Standalone RGB565 output

```python
import s3raycast

camera = s3raycast.Raycaster(240, 240)
camera.map(bytes([
    1, 1, 1, 1, 1,
    1, 0, 0, 0, 2,
    1, 0, 2, 0, 1,
    1, 1, 1, 1, 1,
]), 5, 4)
pixels = bytearray(240 * 240 * 2)
camera.render(pixels, 1.5, 1.5, 0.0)
print(camera.depth(120))  # 2.5 cells to the east wall
```

This draws a frame in memory. Changing the player pose only needs another `render` call. Keep the map and camera between frames. Call methods positionally.

| Method | When to use it |
|---|---|
| `Raycaster`, `map` | Allocate the camera once and load a floor |
| `texture`, `shading`, `stone` | [Set the appearance](#wall-textures-and-lighting) |
| `sprites`, `move` | [Place and move objects](#billboard-sprites) |
| `look`, `render`, `depth` | Aim, draw and check the last frame |
| `fixed`, `transfers` | Compare [projection modes](#comparing-projection-modes) and [DMA use](#optional-s3lcd-output) |

- `Raycaster(width, height)` allocates reusable column data. Dimensions are 1–4096, subject to available memory.
- `map(data, columns, rows)` copies one byte per cell in row-major order. Zero is open, 1 is amber, and other nonzero values are teal. Call again to replace the map.
- `look(rows)` moves the horizon by a signed integer number of logical pixels before scaling. Positive values look down, negative values look up, and zero restores the default level view. The maximum magnitude is half the camera height rounded down. This shifts the projection vertically and keeps walls upright. The setting persists across frames and does not change depth or collision checks.
- `render(target, x, y, angle[, scale])` draws a full frame. Coordinates are in cells from the top left. Zero radians faces right, positive angles rotate clockwise, and horizontal field of view is 66 degrees. The camera must be in an open cell. Scale 1 is the default. Scale 2 doubles both dimensions.
- Supply a writable, two-byte-aligned buffer of at least `2 * width * height * scale ** 2` bytes. Pixels are tightly packed native-endian RGB565.
- `depth(column)` returns the last perpendicular wall distance in cells for a logical column. Rays that leave the map return infinity. Columns run from 0 to width − 1. Render at least once after each map change before reading depth.

## Comparing projection modes

The default renderer uses floating-point projection with integer pixel sampling. On a camera instance, call `camera.fixed(True)` before rendering to select the experimental fixed-point path and `camera.fixed(False)` to switch back. The same camera can reuse the current map, lights, textures, sprites and stone surfaces. The campaign starts in the default mode.

The fixed path converts camera and sprite inputs to integers. It computes camera orientation with floating-point sine and cosine once per frame, then uses 16 fractional bits for positions and depths and 20 for directions. It compares grid crossing times by cross multiplication. Both renderers share the same RGB565 wall and plane drawing loop. The projection and sprite algorithms can round differently at texel boundaries or grid corners. `depth(column)` always reports the last rendered frame, even if the mode has just changed.

## Wall textures and lighting

```python
from array import array

# The same texture repeats once on each wall cell marked 1.
checker = array("H", [0xf800, 0xffff, 0xffff, 0xf800])
camera.texture(1, checker, 2, 2)
camera.shading(6)
camera.render(pixels, 1.5, 1.5, 0.0)
```

- `texture(tile, data, width, height)` snapshots the RGB565 buffer for tile IDs 1–255. Supply exactly two bytes per pixel in native byte order, row by row from the top left. Each dimension can be 1–4096 subject to RAM. Two 64 × 64 textures use 16 KiB of pixel storage. Reuse the camera across frames.
- `texture(tile, None)` removes a texture and restores the tile's flat color. Surfaces use nearest-neighbor sampling. The renderer clips close walls vertically and orients each face left to right.
- `stone(data)` copies a 64 × 64 native RGB565 tile (8,192 bytes) for the floor and a darker, offset ceiling. The pattern repeats every two map cells. The camera reuses 20 bytes of scratch space per logical row for the full look range. Call `stone(None)` to restore the default flat backgrounds.
- `shading(distance)` fades walls in discrete steps from full brightness to 25% at the specified perpendicular depth in cells. Beyond that depth brightness stays at 25%. Side-facing walls retain their additional half-brightness factor. Stone floors and ceilings use the same distance fade. Flat backgrounds are unaffected. Pass zero to turn off distance shading (the default).

## Billboard sprites

Sprites use the same texture registry as walls. Assign a texture ID that does not appear in the map when the image is only for a sprite. This example places two objects in the first map above.

```python
from array import array

key = 0xf81f
gem = array("H", [key, 0xffff, key, 0x07ff, 0x07ff, 0x07ff, key, 0x07ff, key])
camera.texture(10, gem, 3, 3)
camera.sprites([(10, 2.5, 1.5, 0.4), (10, 3.5, 1.5, 0.6)])
camera.move(0, 2.6, 1.4)
camera.render(pixels, 1.5, 1.5, 0)
```

- `sprites(items[, key])` replaces the scene with a snapshot of up to 256 entries, each a tuple or list of `(texture_id, x, y, height)`. Register textures first. Use `sprites([])` to clear the scene.
- Positions are measured in cells, with both coordinates in [0, 4096). Place objects on open map cells. Height must be greater than zero and at most one cell. Objects stand on the floor, face the camera and preserve their texture aspect ratio.
- The color key defaults to RGB565 magenta (0xf81f). Matching pixels are transparent before shading. The renderer draws distant sprites first, skips columns hidden by walls and applies the current distance shading. Wall depth queries still return wall distances.
- `move(index, x, y)` updates the zero-based entry in the original list order without rebuilding the scene. Textures can be shared or replaced. Removing a texture with `texture(id, None)` hides its sprites until re-registered.

The Guition demo uses four 16 × 16 tiles from [Tiny Dungeon](https://kenney.nl/assets/tiny-dungeon) by Kenney (CC0, version 1.0). The knight, wizard, slime and potion are tiles 0096, 0084, 0108 and 0115. Their palette data travels with the example. The four RGB565 textures use 2 KiB of pixel storage. No files need to be added to the board for these assets.

## Optional s3lcd output

For a 480 × 480 initialized display and the camera above, use
`camera.render(display, 1.5, 1.5, 0.0, 2)` followed by `display.show()`.
The display must match the scaled dimensions. The renderer obtains its drawing buffer on each call. Keep display access on one thread.

On the Guition, the default 2× renderer can draw eight logical rows at a time in internal RAM and transfer the finished band to the RGB back buffer using GDMA. This overlaps drawing with transfers and avoids writing the background into PSRAM under sprites. The final transfer finishes before `render()` returns, so the HUD and `show()` can use the buffer immediately.

The fast path requires the ESP32-S3 GDMA-capable s3lcd driver, a zero-copy RGB display, a four-byte-aligned target, logical dimensions up to 255 × 255 and a width divisible by eight. At 240 × 240 it uses two temporary 15 KiB internal buffers plus alignment padding and a reusable queue of up to 512 sprite rectangles. Larger queues, unavailable resources, plain buffers, 1× rendering and fixed-point projection use CPU drawing. `camera.transfers()` reports the count of submitted DMA bands on the last completed render. A fully accelerated 240 × 240 view reports 30.

On a Guition ESP32-4848S040C_I, load the board’s display profile before mounting
the host directory that supplies `sprites.py`. Substitute the board’s serial port.

```sh
mpremote connect /dev/ttyUSB0 exec 'import tft_config' mount raycast_examples run raycast_examples/guition.py
```

The example generates two 64 × 64 textures before timing. It runs the same 100-frame orbit at each resolution with zero and eight sprites, then deinitializes the display. Set SPRITE_DEMO to False to run the wall-only comparison with textures and shading independently enabled or disabled. The example requests an 8 MHz panel clock for the sprite benchmark and 9 MHz for walls alone, both with zero-copy presentation. Set PANEL_HZ to None to use the board default. Set ZERO_COPY to False for standard presentation. See [hardware benchmarks](docs/benchmarks.md).

## Build

For Linux and Windows, see [desktop play](docs/inside-the-vault.md#desktop-play).
The desktop package keeps the shared Python games in `raycast_examples/` and
the keyboard, controller and display adapters in `desktop/`.
[desktop/package.txt](desktop/package.txt) lists the files that the
`s3lcd_sdl2` packager copies into both archives. Add new runtime dependencies
there, one path per line relative to this repository.

For a board, follow the [ESP32-S3 build and display guide](docs/boards.md).
Start with [Crystal Run](docs/tutorial.md#on-an-esp32-s3), then try
[the Xbox walkthrough](docs/boards.md#xbox-dungeon-walkthrough),
[The Amber Seal](docs/boards.md#the-amber-seal) or
[The Sunless Vault](docs/inside-the-vault.md#install-the-campaign).

## Updating the handbook

Edit this README or the Markdown guides in `docs/` first. To refresh the portable edition, run `python3 tools/build_handbook.py` from the project root in an environment with `Markdown` and `beautifulsoup4` installed. The builder uses [the handbook template](tools/handbook_template.html) and checks section links. Open `docs/handbook.html` locally to read it offline. Source links marked with a down arrow save the embedded file.

## License and artwork

Copyright © 2026 Russ Hughes. The original code and documentation are available under the [MIT License](LICENSE).

The examples and screenshots use sprites from [Tiny Dungeon 1.0](https://kenney.nl/assets/tiny-dungeon) and Xbox button masks from [Input Prompts 1.5A](https://kenney.nl/assets/input-prompts) by Kenney. Both packs are [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The [artwork notes](docs/inside-the-vault.md#sprite-artwork) describe the packed assets. All required game artwork is included.
