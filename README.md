# s3raycast

Draw a first-person world from a grid of bytes. **s3raycast** is a MicroPython C module that renders walls, floors, ceilings and camera-facing sprites into RGB565 pixels. Write your movement, game rules and interface in Python. Use a memory buffer on a computer or draw straight into a compatible s3lcd display.

| Start here | What you’ll do |
|---|---|
| [Your first s3raycast game](docs/tutorial.md) | Build Crystal Run from an empty file. Collect a crystal, avoid walls and reach the gate. |
| [Inside The Sunless Vault](docs/inside-the-vault.md) | Install the example, trace a frame and change combat, artwork or world generation. |
| [The Sunless Vault player guide](docs/sunless-vault.md) | Pair an Xbox controller, finish Mira’s quests, counter attacks and save your expedition. |

[Offline handbook](docs/handbook.html) · [Camera API](#standalone-rgb565-output) · [Display output](#optional-s3lcd-output) · [Build](#build) · [Benchmarks](docs/benchmarks.md)

![Three dungeon floors rendered by s3raycast](docs/caverns.png)

## Choose a setup

| Goal | What you need |
|---|---|
| Try Crystal Run in a terminal | [Build the Unix port](docs/tutorial.md#on-a-computer) with s3raycast. No display driver or controller is required. |
| Render on an ESP32-S3 display | Build MicroPython with s3raycast and s3lcd together, then install the matching display profile. Stock s3lcd firmware omits s3raycast. |
| Play The Sunless Vault | Add s3pad, a compatible Xbox BLE controller and the [campaign files](docs/inside-the-vault.md#install-the-campaign). |

## How the camera works

A map is a rectangle of cells. A zero is open space and a positive byte selects a wall. A player standing at (1.5, 1.5) is in the middle of cell (1, 1). The camera traces one ray for each vertical column. At each step it crosses whichever horizontal or vertical grid boundary is nearer. This is the digital differential analyzer (DDA) algorithm. The first solid cell supplies the wall color or texture.

The camera uses forward depth to project wall height. That keeps a flat wall straight across the screen. It also uses those depths to hide objects behind walls. Your game chooses where objects are, which ones are solid and what happens when you reach them.

The Python examples below build on the same camera. To get an interpreter with the module installed, see [build](#build) or start with the [guided tutorial](docs/tutorial.md).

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

Run `mpremote connect /dev/ttyUSB0 run examples/guition.py` on a Guition ESP32-4848S040C_I with the matching s3lcd tft_config.py installed. The example generates two 64 × 64 textures before timing. It runs the same 100-frame orbit at each resolution with zero and eight sprites, then deinitializes the display. Set SPRITE_DEMO to False to run the wall-only comparison with textures and shading independently enabled or disabled. The example requests an 8 MHz panel clock for the sprite benchmark and 9 MHz for walls alone, both with zero-copy presentation. Set PANEL_HZ to None to use the board default. Set ZERO_COPY to False for standard presentation. See [hardware benchmarks](docs/benchmarks.md).

## Build

Use sibling checkouts of [MicroPython v1.29.0](https://github.com/micropython/micropython/tree/v1.29.0) and, for direct display output, [s3lcd v0.11.0](https://github.com/russhughes/s3lcd/tree/v0.11.0). The controller examples also use [s3pad v0.2.0](https://github.com/russhughes/s3pad/tree/v0.2.0). These dependencies are distributed separately.

The [Unix walkthrough](docs/tutorial.md#on-a-computer) builds the module without display hardware. For ESP32, use a MicroPython checkout with its port dependencies initialized and its matching ESP-IDF environment active. The hardware examples here used MicroPython 1.29 with ESP-IDF 5.5.1. Pick a board definition matching the target’s flash, PSRAM and USB setup.

For CMake ports, set USER_C_MODULES to the absolute path to src/micropython.cmake. For Unix make builds, use the absolute path to src instead. Build with floating-point support.

For the Guition, use the absolute path to `guition.cmake` as USER_C_MODULES and the sibling `s3lcd/boards/ESP32_4848S040C_I` as BOARD_DIR. Start with a fresh build directory when changing frozen manifests. This configuration includes both C modules and the standard board manifest. It skips all optional assets from `s3lcd/modules/`. Scripts that need individual fonts or helper modules must provide them separately.

Here is the combined Guition build from the project root, with sibling `micropython` and `s3lcd` checkouts. This builds a firmware image and leaves the board untouched.

```sh
ROOT="$PWD"
MP="$ROOT/../micropython"
make -C "$MP/mpy-cross"
make -C "$MP/ports/esp32" all \
  BOARD=ESP32_4848S040C_I \
  BOARD_DIR="$ROOT/../s3lcd/boards/ESP32_4848S040C_I" \
  USER_C_MODULES="$ROOT/guition.cmake" \
  BUILD="$ROOT/NOTES/builds/ESP32_4848S040C_I"
```

### LilyGO T-Embed and T-Display-S3 LCD

For the tested 16 MiB boards with octal PSRAM, use the same combined module file. Its name reflects the original Guition target. The board and variant select the hardware. With ESP-IDF active and port dependencies ready, run the following from the project root using a fresh build directory.

```sh
ROOT="$PWD"
MP="$ROOT/../micropython"
BUILD="$ROOT/NOTES/builds/release-oct16"
make -C "$MP/mpy-cross"
mkdir -p "$BUILD"
test -e "$BUILD/sdkconfig" || printf 'CONFIG_ESPTOOLPY_FLASHSIZE_16MB=y\n' > "$BUILD/sdkconfig"
make -C "$MP/ports/esp32" all BOARD=ESP32_GENERIC_S3 BOARD_VARIANT=SPIRAM_OCT \
  USER_C_MODULES="$ROOT/guition.cmake" BUILD="$BUILD"
grep -E '^(CONFIG_ESPTOOLPY_FLASHSIZE=|CONFIG_SPIRAM_MODE_OCT=)' "$BUILD/sdkconfig"
```

Expect `16MB` and octal mode `y`. Verify the image layout against the device before using the board’s MicroPython installation procedure. The combined `firmware.bin` includes the bootloader and partition table. The application-only `micropython.bin` requires a compatible existing layout.

### Display profiles

Copy the files for your board from `s3lcd/examples/configs/` to the device root. Save any customized files before replacing them.

| Board | Profile directory | Files |
|---|---|---|
| Guition ESP32-4848S040C_I | `esp32-4848s040c_i` | `tft_config.py` and `tft_touch.py` for Tap to Pair |
| LilyGO T-Embed | `t-embed` | `tft_config.py` (40 MHz SPI) |
| LilyGO T-Display-S3 LCD | `t-display-s3` | `tft_config.py` (20 MHz I80) |

Restart the board and check `import s3raycast, s3lcd, tft_config` at the REPL. For a first display test, run [Crystal Run](docs/tutorial.md#on-an-esp32-s3).

The adapter uses the sibling driver's C struct and dirty-tile helpers. Rebuild both modules together after driver changes. The standalone build requires neither the driver nor ESP-IDF on Unix.

## Updating the handbook

Edit this README or the Markdown guides in `docs/` first. To refresh the portable edition, run `python3 tools/build_handbook.py` from the project root in an environment with `Markdown` and `beautifulsoup4` installed. The builder uses [the handbook template](tools/handbook.html) and checks section links. Open `docs/handbook.html` locally to read it offline. Source links marked with a down arrow save the embedded file.

## Earlier examples

These two shorter Guition demos have their own controls and objectives. For the three-floor game, use [The Sunless Vault player guide](docs/sunless-vault.md).

## Xbox dungeon walkthrough

The Guition demo uses the existing s3raycast firmware, s3lcd, the Guition tft_config.py and the single-file s3pad v0.2 BLE driver. The tested board already has the driver and display configuration. For another board, install those dependencies first. The Xbox driver expects 16-byte BLE reports.

For a fresh installation, run these commands from the project root. The first command creates a new directory. Stop if it already exists and check its contents before copying.

```sh
mpremote connect /dev/ttyUSB0 exec 'import os; os.mkdir("s3raycast_demo")'
mpremote connect /dev/ttyUSB0 cp examples/__init__.py examples/player.py examples/guition.py examples/dungeon.py :s3raycast_demo/
```

To play on a board with the demo installed, run

```sh
mpremote connect /dev/ttyUSB0 exec --no-follow 'from s3raycast_demo import dungeon; dungeon.main()'
```

Or run `from s3raycast_demo import dungeon` and then `dungeon.main()` at the board REPL. The demo does not run automatically on boot.

Turn on the remembered controller normally. For first-time pairing on a board with no saved bond, hold Pair until the Xbox logo flashes rapidly. Move a stick and release all controls to supply a neutral report. The game pauses movement on disconnect and s3pad attempts to reconnect.

| Control | Action |
|---|---|
| Left stick or D-pad | Walk forward or backward and strafe |
| Right stick horizontal | Turn left or right |
| Right trigger | Accelerate from 2.2 to 4 cells per second |
| Menu | Exit and release BLE and the display |

The player has a radius of 0.2 cells. Walls and map edges block movement. Separate axis checks allow sliding along walls. Movement uses elapsed time capped at 100 ms and checks small steps during sprints. Knights and wizards have a collision radius of 0.26 cells and slimes have a radius of 0.20 cells. Potions remain passable. These footprints use the static positions in the interactive scene. The example runs at 240 × 240 scaled to 480 × 480 with an 8 MHz panel clock.

## The Amber Seal

This separate RPG example uses the same Guition firmware, controller and demo package as the walkthrough. On a fresh installation add the two RPG modules after installing the walkthrough. Skip the copy step if they are already installed.

```sh
mpremote connect /dev/ttyUSB0 cp examples/quest.py examples/rpg.py :s3raycast_demo/
```

Start the game from a MicroPython REPL with the following commands.

```python
from s3raycast_demo import rpg
rpg.main()
```

You start facing Mira. Talk to her, then find the guard or head southwest toward the first slime. Compass directions are relative to the map. The player starts facing east.

| Control | Action |
|---|---|
| Left stick or D-pad | Walk and strafe |
| Right stick | Turn |
| Right trigger | Sprint |
| A | Talk, pick up loot, disarm spikes or open the chest |
| X | Swing the sword. Hold to repeat every 0.38 seconds |
| Y | Drink one potion to recover up to four HP |
| B | Start another run after victory or defeat |
| Menu | Exit |

Face a target within 1.25 cells to interact. Potions and keys can also be collected directly underfoot. The status bar shows health, potion count, quest item and heading. The lower strip shows prompts. When a slime turns orange, retreat out of reach within 0.7 seconds to avoid losing two HP. Three strikes defeat a slime. A triggered spike trap costs three HP and disappears. Disarm it before stepping onto it.

The first defeated slime drops the brass key. Take it to the chest near the south wall, then bring the Amber Seal back to Mira. The other slime drops a potion. Enemies defend fixed positions. Disconnecting pauses the game. Inventory and progression last for one run.

The [rules](examples/quest.py) own the object types, rewards, interactions and combat. The [Xbox demo](examples/rpg.py) handles input, the HUD and drawing. Kenney Tiny Dungeon tiles 0090 and 0091 depict the chest. The key and spike icons are drawn from small pixel patterns in the demo. No changes to the firmware or boot scripts are required.


## License and artwork

Copyright © 2026 Russ Hughes. The original code and documentation are available under the [MIT License](LICENSE).

The examples and screenshots use sprites from [Tiny Dungeon 1.0](https://kenney.nl/assets/tiny-dungeon) and Xbox button masks from [Input Prompts 1.5A](https://kenney.nl/assets/input-prompts) by Kenney. Both packs are [CC0](https://creativecommons.org/publicdomain/zero/1.0/). The [artwork notes](docs/inside-the-vault.md#sprite-artwork) describe the packed assets. All required game artwork is included.
