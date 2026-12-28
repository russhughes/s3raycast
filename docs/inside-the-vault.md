# Inside The Sunless Vault

[Player guide](sunless-vault.md) · [First game tutorial](tutorial.md) · [Library reference](../README.md) · [Install the campaign](#install-the-campaign)

The Sunless Vault turns a grid renderer into a real-time dungeon game. To see where the boundary lies, consider a sword hit. The C renderer knows the monster’s picture, position and projected height. MicroPython decides whether the swing connects, spends energy, subtracts health and draws a rising number. You can change the combat rules without recompiling the renderer.

![A four-point counter over the Warden, with the remaining health bar and action strip](images/hit.png)

## Desktop play

Download the [s3lcd_sdl2 v0.3.0 release](https://github.com/russhughes/s3lcd_sdl2/releases/tag/v0.3.0) for your platform. Both packages include s3raycast v0.2.0 and both games. Extract the entire archive into a new directory and run a launcher from there.

| Download | The Sunless Vault | Crystal Run |
|---|---|---|
| [Linux x86-64](https://github.com/russhughes/s3lcd_sdl2/releases/download/v0.3.0/s3lcd-linux-x86_64.tar.gz) | `./vault` | `./crystal-run` |
| [Windows x64](https://github.com/russhughes/s3lcd_sdl2/releases/download/v0.3.0/s3lcd-win64.zip) | `The Sunless Vault.cmd` | `Crystal Run.cmd` |

On Windows, keep `SDL2.dll` beside `micropython.exe`.

The release also provides [SHA-256 checksums](https://github.com/russhughes/s3lcd_sdl2/releases/download/v0.3.0/SHA256SUMS) and [license notices](https://github.com/russhughes/s3lcd_sdl2/releases/download/v0.3.0/s3lcd_sdl2-v0.3.0-licenses.zip).

See the [desktop guide](https://russhughes.github.io/s3lcd_sdl2/) for runtime requirements and controls.

For a source checkout, build the [SDL2 interpreter](tutorial.md#unix-window) with both native modules. From the s3raycast root run the following command on Linux.

```sh
../micropython/ports/unix/build-sdl2/micropython -X heapsize=8m desktop/play.py
```

On Windows use the s3lcd_sdl2 MinGW build with s3raycast enabled and SDL2.dll beside the executable. From the game root run `micropython.exe -X heapsize=8m desktop/play.py` with that executable on your path.

The launcher loads `desktop/tft_config.py` and `desktop/s3pad.py` before any board drivers in the project root. The same campaign draws into a 640 × 448 RGB565 buffer presented at 2×. SDL2 reads the first mapped controller and the keyboard. Losing focus or unplugging the controller pauses play. Checkpoint files use the prefix `.s3raycast-vault` under HOME on Linux or USERPROFILE on Windows. See [desktop controls](sunless-vault.md#start-playing).

## Find the right file

| If you want to change… | Start here | What it owns |
|---|---|---|
| The main loop or screens | [vault.py](../raycast_examples/vault.py) | Controller states, menus, camera, HUD and display lifecycle |
| A rule, encounter or save | [vaultworld.py](../raycast_examples/vaultworld.py) | Run, Entity, Dialogue, Shop, floor generation and persistence |
| Movement | [player.py](../raycast_examples/player.py) | Axis normalization, movement, circle collision and sliding |
| Shared characters and items | [sprites.py](../raycast_examples/sprites.py) | Shared texture IDs, palettes and loaders |
| Walls, sprites and fonts | [vaultart.py](../raycast_examples/vaultart.py) | Asset loading, palettes, gate, monster and warning textures |
| Button prompts | [vaultbuttons.py](../raycast_examples/vaultbuttons.py), [vaultkeys.py](../raycast_examples/vaultkeys.py), [vaultsmall.py](../raycast_examples/vaultsmall.py) | Standard and compact button masks and compact text |
| Xbox driver selection | [tdplay.py](../raycast_examples/tdplay.py) | Points the campaign at a package-local s3pad driver |
| C API and buffers | [s3raycast.c](../src/s3raycast.c) | Input checks, data ownership, drawing targets and DMA |
| Projection | [raycast.c](../src/raycast.c), [fixed.c](../src/fixed.c) | Grid traversal, wall depth, planes and sprites |

The compact text and controller fonts remain separate modules. The s3lcd
text renderer reads one glyph width and height per module. Small screens use
8 × 8 letters and 16 × 16 button icons.

## Install the campaign

### 1. Prepare the ESP32-S3

Start with [combined ESP32-S3 firmware](boards.md). If Crystal Run already works on the LCD, the renderer and display are ready.

For a fresh board, install the [display profile](boards.md#display-profiles) and copy [s3pad.py](https://github.com/russhughes/s3pad/blob/v0.2.0/s3pad.py) to the device root. Restart the board. If you already have an older system driver, see the package-local option below before replacing it.

### 2. Check the connection

Save your game before opening a USB session. In a shell on your computer, open the project root and run `mpremote connect list`. Replace the example port below with the one for your board.

```sh
PORT=/dev/ttyACM0
mpremote connect "$PORT" exec 'import os, sys, s3raycast, s3lcd, tft_config, s3pad; print(sys.implementation, tft_config.BOARD, os.listdir())'
```

### 3. Copy the game files

For a **fresh installation** with no existing `s3raycast_demo` directory, copy this set together. The directory name matters because the modules use relative imports. If it already exists, skip the fresh-install block and compare the existing files before replacing anything. Never copy the game over your boot scripts.

```sh
mpremote connect "$PORT" mkdir :s3raycast_demo
mpremote connect "$PORT" cp raycast_examples/__init__.py raycast_examples/player.py raycast_examples/sprites.py :s3raycast_demo/
mpremote connect "$PORT" cp raycast_examples/vault*.py raycast_examples/caves.bin raycast_examples/stone.bin :s3raycast_demo/
```

Vault loads shared artwork directly from [sprites.py](../raycast_examples/sprites.py). The earlier games are optional. When updating an existing install, include `sprites.py` with the updated Vault modules. The files `caves.bin` and `stone.bin` must sit beside `vaultart.py`. The standalone tutorial file is independent of this package.

### 4. Launch the campaign

Choose the launcher by where you installed `s3pad.py`. The same choice applies after a reset.

**Standard installation.** If you copied the current driver to the board root, run this command in the same computer shell on any supported board.

```sh
mpremote connect "$PORT" exec --no-follow 'from s3raycast_demo import vault; vault.main()'
```
**Optional setup for a LilyGO board with an older system driver.** Keep the existing module for the other games. With the current driver in a sibling s3pad checkout, install the private copy and launcher as shown below. Keep the system module importable. `vault.py` imports it before `tdplay.py` selects the private copy.

```sh
mpremote connect "$PORT" cp raycast_examples/tdplay.py ../s3pad/s3pad.py :s3raycast_demo/
mpremote connect "$PORT" exec --no-follow 'from s3raycast_demo import tdplay; tdplay.main()'
```

A successful launch displays a connection prompt or the title screen. To reproduce the first floor in this guide, pass `seed=1234` and choose **X** for a fresh run. Continuing a checkpoint uses its stored seed. For a short display check, `main(timeout_ms=5000, seed=1234)` returns after about five seconds. Neither launcher edits `boot.py` or `main.py`.

## Follow a frame

Start in `vault.main()`. It reads the newest checkpoint, creates a fresh run, initializes the display, then constructs a `Scene` using the rotated dimensions. The gamepad context releases the radio on exit. The enclosing `finally` deinitializes the display.

| Stage | What happens | Why it matters |
|---|---|---|
| Poll | `pad.poll()` updates buttons, sticks and connection state. Time comes from `ticks_diff`. | A disconnected controller suspends play. A neutral report prevents a held button from firing on reconnect. |
| Dispatch | The current mode handles its own button edges, then returns to polling. | Talking, shopping, reading the journal and confirming exit never advance enemy timers. |
| Move | `Scene.aim()` eases vertical look. `Player.control()` turns, moves and checks collision unless the player is interacting. | Holding a stick moves continuously. A sword swing uses a new X press. |
| Simulate | `Run.tick()` resolves use, timers, energy, attacks, traps and pursuit. | A new dialogue, death or victory can change screens before drawing. |
| Synchronize | `Scene.draw()` checks `map_changed` and `dirty`. | Map and texture uploads happen on floor changes. Rebuild the sprite list only when needed. |
| Present | `camera.render()` draws the world. Python draws bars, numbers, HUD and weapon effects. `d.show()` presents the frame. | A fresh render overwrites old overlays. Read depth and draw overlays before showing the frame. |

While a menu is open, `redraw` limits screen updates to changes in selection or state. The loop keeps polling the pad. Returning to play resets the elapsed-time baseline where needed. Both player movement and simulation cap individual steps at 100 ms.

### Test a rule without a display

The world module depends on the movement code, math and JSON. Run this from the project root with ordinary Python 3 or Unix MicroPython. It exercises the real dialogue and checkpoint logic without writing a save file.

```python
from raycast_examples.vaultworld import Run, ACTIVE

game = Run(1234)
assert game.target().kind == "Mira"
game.tick(0.03, use=True)
game.dialogue.choose(game)
assert game.jobs[0] == ACTIVE
game.dialogue = None
restored = Run.restore(game.snapshot())
assert restored.grid == game.grid
assert restored.jobs == game.jobs
print(restored.main_goal())
```

The result is **Defeat the Warden**. Mira’s optional job and the gate objective are tracked independently.

## Build and explore a floor

`layout(seed, floor)` uses a local deterministic sequence. It starts with a solid 23 × 23 grid, opens nine chambers and connects each new chamber north or west. Extra links create alternate routes. Patchy wall IDs from 1 to 8 vary the stone. Open floor remains 0. The outer ring stays solid, which the neighbor checks rely on.

![Fully revealed developer view of the Copper Cells at seed 1234, with the entrance at the northwest and the gate at the southeast](images/all-map.png)

*Developer view with the exploration mask filled. The player normally sees only explored cells.*

`Run.enter()` places the player at (1.6, 2.5), Mira to the east and a tonic one cell north. The southeast room holds a gate and a boss. The seven intermediate centers are shuffled before placing the cache, smith, ordinary enemies, spikes and another tonic.

On each cell change, `Run.explore()` reveals a clipped 5 × 5 neighborhood. A breadth-first search also assigns each reachable cell its distance in steps from the player. These are separate arrays. Revealing the map does not alert an enemy.

- **Movement.** The player has a radius of 0.2 cells. `Player.update()` divides travel into steps no larger than half the radius. Testing x and y separately enables sliding. `Run.sync()` rebuilds solid circles from the radii in `KINDS`.
- **Pursuit.** Alert enemies with sight steer toward the player. Others use a neighboring cell with a lower distance. Steering is updated roughly every 0.09 seconds, while attack timers advance on live frames.
- **Targeting.** `Run.target()` selects the nearest eligible object in range and in the facing cone. `Run.sight()` walks the grid to reject blocked shots. The sword and interaction reach are 1.35 cells. Bolts reach 4.5 with a narrower cone. Very close keys and tonics relax the facing requirement.

## From an attack to a floating number

1. `Run.windup()` stores the player position in `mark_x` and `mark_y`, sets a timer and switches on the warning. The enemy’s `alternate` and `follow` flags select attacks and combo phases.
2. During the warning, `Run.hint()` prioritizes the soonest threat still in range of its ground mark. `Run.resolve()` tests the player’s current position at impact. Hitting a Shade before impact cancels its curse.
3. `Run.hurt()` handles armor, guard cost and the counter window. `Run.swing()` spends energy, selects a target and checks boss deflection. For a successful strike it limits damage to the remaining HP and records the hit position, original enemy kind, label and age.
4. A kill can turn the same entity into a tonic or rune. Capturing the old kind first keeps the number anchored to the original silhouette. `Run.sync()` updates the sprite and collision lists. Each later live tick ages the number until it reaches 0.72 seconds.

![A Shade preparing a targeted curse in the Glass Catacombs](images/curse.png)

The [player guide](sunless-vault.md#read-the-enemy) lists the response to each warning. To adjust an attack, check the base stats in `FOES` and the special cases in `windup`, `resolve` and `warning_hint` together. A changed timing needs a matching cue.

### Keep the HUD attached to the world

The C renderer casts one ray per logical column using grid traversal (DDA). It stores **perpendicular wall depth**, projects each wall and then draws sprites from far to near. Python uses the same projection for bars and damage numbers.

For a player looking east, an enemy two cells east and half a cell south has forward depth 2 and lateral displacement 0.5. On a 320-pixel screen the focal length is about 246 pixels. Its center lands at `160 + 0.5 × 246 / 2`, about column 221. At 2× expansion, query logical column 110. If `camera.depth(110)` is at most 2, the center is behind a wall.

`Scene.health_bars()` also checks squared distance against 10 and gives nearer bars priority. `MOB_ROWS` trims transparent rows at the top and bottom of the sprite. `Scene.damage_numbers()` checks the wall at the hit position but omits the distance cutoff so a long-range bolt still gives feedback. Both use the same rounded vertical offset as the renderer.

## Quests, inventory and checkpoints

**Quest progress** comes from the world. `JOBS` defines the request, goal and payout. `Run.progress()` checks the cache-history bit or counts enemies and traps left. This is why an action can count before the player accepts a job. `Dialogue.choose()` changes the current job from offered to active to paid. Descending without payment leaves the reward behind.

**The shop** separates history from inventory. `gear` records discovered cache items. `bag` records current possessions. `Run.best()` can preview adding or removing an item, so the first `Shop.choose()` can display a quote before the second commits it. `equip()` recalculates attack and defense after a trade. Tonics have a separate counter.

**Saving** writes a sequence number and a JSON snapshot to alternating `/vault-run.0` and `/vault-run.1` files. `latest()` attempts to reconstruct the highest valid sequence and can fall back to the other file. Saving from the pause screen reads back the result. The slots represent one campaign.

Version 4 adds attack phases and ground targets to the seed, floor, player, exploration mask, entities, jobs and bag. `Run.restore()` accepts versions 1–4. Older in-flight attacks restart their warning. A 13 × 13 exploration mask selects the legacy generator. The map is regenerated from the seed, so changing the generation algorithm can invalidate old entity positions. Keep an old generator or provide a migration. Temporary flashes, floating numbers and swing cooldowns reset on load.

## Change one thing at a time

| Goal | Edit | Verify |
|---|---|---|
| Change a price | `GOODS` in vaultworld.py | Inspect the preview, cancel, then confirm. Check gold and equipped stats. |
| Add a wall style | Generator, wall IDs and `vaultart.walls()` | Confirm the per-floor seek offset and reserve texture IDs that do not collide with sprites. |
| Replace an enemy picture | Sprite palette, warning palette and `MOB_ROWS` | Check the bar above transparent padding at both scales and after looking down. |
| Add a monster | `KINDS`, `FOES`, placement, attack logic, drops and texture registration | Check normal and warning sprites, collision, HP, rewards and a mid-attack save. |
| Move an entity in a script | Update the entity coordinates and call `game.sync()` | Check both the picture and the blocking circle. Calling only `camera.move()` leaves world collisions behind. |

## Display and memory

The campaign reads the initialized s3lcd display dimensions after rotation. It needs at least 240 pixels across and 170 high. For a 170 × 320 panel, use landscape orientation. Other boards need their own compatible s3lcd configuration, s3raycast with textured floors, s3pad and enough framebuffer memory.

On boards other than the Guition, the game uses the local tft_config.WIDE rotation when available and otherwise uses rotation 0. To override that choice, use the landscape index for your driver, for example `vault.main(rotation=1)`. You can also pass an uninitialized display with `vault.main(display=tft_config.config(rotation=1))`. The game initializes it and releases it on exit.

| Display | Automatic camera | Text and buttons |
| --- | --- | --- |
| 320 × 170, 320 × 240, 240 × 320 | Native | 8 px and 16 px |
| 480 × 272, 480 × 320 | 240 × 136, 240 × 160 | 8 px and 16 px |
| 480 × 480, 800 × 480 | 240 × 240, 400 × 240 | 16 px and 32 px |

Above 80,000 pixels, the camera doubles each pixel in both directions if both dimensions are even. Odd dimensions use native rendering. Use `vault.main(scale=1)` for native detail or `vault.main(scale=2)` for lower rendering cost on even dimensions. Menus and the HUD always draw at display resolution. Wide maps put the legend beside the cave.

The Unix tests checked these sizes using an in-memory framebuffer and a test adapter for drawing the interface. The adapter is separate from the Unix build. Hardware tests covered the 480 × 480 Guition and both 320 × 170 LilyGO boards. Panel timing and frame rate depend on the board and driver.

The Guition uses buffered RGB scanout at 7.2 MHz with two six-line buffers. On this panel, direct 9 MHz output drifted sideways despite passing framebuffer comparisons. See the [timing experiments](benchmarks.md#banded-dma-rendering). The T-Display-S3 uses an I80 bus. The T-Embed uses SPI.

At 320 × 170 a single display buffer occupies 108,800 bytes. Rendering at 160 × 85 reduces the logical projection work, but the display still receives a 320 × 170 image. For the current floor, eight 48 × 48 RGB565 wall tiles occupy 36 KiB and one 64 × 64 tile adds 8 KiB. Column data, plane rows, the sprite registry, Python objects and driver buffers are additional costs.

### Art and attribution

- [cave_tiles.py](../tools/cave_tiles.py) generates the 108 KiB [wall texture file](../raycast_examples/caves.bin) and 24 KiB [stone texture file](../raycast_examples/stone.bin). Run `python3 tools/cave_tiles.py` to regenerate both files. Each floor loads eight 48 × 48 wall textures and one 64 × 64 stone texture. The floor and shadowed ceiling share that stone tile.
- [vaultart.py](../raycast_examples/vaultart.py) provides floor palettes, the gate, a font expanded from the built-in MicroPython font, and additional Kenney Tiny Dungeon sprites. Tiles 0120, 0121, 0122 and 0110 are the bat, shade, Warden and Ash King. The local pack lists CC0. See [Kenney](https://kenney.nl/assets/tiny-dungeon).

### Sprite artwork

The ten Tiny Dungeon tiles use transparent exterior pixels in the packed game data. The original palettes and interior details remain. Dialogue portraits and attack warnings use the same silhouettes. In each pair of rows the original sprites appear above their in-game versions.

![Before and after removing exterior outlines](images/sprite-comparison.png)

### Xbox prompt artwork

The menus and action strip use the Xbox Series icons from Kenney Input Prompts 1.5A (CC0). The [button font](../raycast_examples/vaultbuttons.py) stores eight 32 × 32 masks in 1,024 bytes. The display tints each at draw time. This saves 15 KiB of bitmap storage compared with eight RGB565 buffers, excluding Python module and object overhead.

The generated font is included. To rebuild from the local Kenney library with Node and ImageMagick installed, run `node tools/pack-prompts.js` from the project root. An optional first argument selects another Xbox Series/Default folder.

### Reproduce the screenshots

The guide images in `docs/images/` are framebuffer captures. Crystal Run uses integer-enlarged 240 × 160 frames plus two native 320 × 170 captures from the T-Embed. The campaign uses the 320 × 170 layout, the native Unix MicroPython renderer and a framebuffer adapter for the display primitives. Menus use the game’s own font and controller masks. The combat and trade examples use scripted positions and inventory so the relevant frames can be compared. A capture shows pixels before panel transfer and cannot reveal physical tearing.

## Hardware measurements

The following are historical snapshots of specific builds. Later combat and HUD changes can change timings. Compare the same scenes, seed and scale when testing a change.

### T-Display-S3

The tested board has an older system s3pad.py. Keep that file for other games. The [LilyGO launcher](../raycast_examples/tdplay.py) uses a private copy of the newer s3pad.py placed beside it in s3raycast_demo. To restart the game from the board REPL, run

```python
from s3raycast_demo import tdplay
tdplay.main()
```

Use `tdplay.main(scale=2)` for the faster 160 × 85 camera. Both modes draw the HUD at 320 × 170. The ESP32-S3 ran at 240 MHz with a 20 MHz I80 bus. The test used 120 scripted frames per floor per scale, seed 1234, including game logic, HUD, controller polling and display transfer. The Xbox controller was disconnected. Display transfer averaged about 8.3 ms per frame.

| Camera | Copper Cells | Glass Catacombs | Ember Court |
| --- | ---: | ---: | ---: |
| Native 320 × 170 | 35.37 FPS | 35.83 FPS | 35.18 FPS |
| Doubled 160 × 85 | 51.53 FPS | 51.72 FPS | 47.98 FPS |

#### I80 pipeline benchmark

The table above records the original blocking run. A second test compared
both methods on the same I80-capable firmware at 20 MHz. It used the same
seed, three floors and 120 frames per floor. The asynchronous measurement
includes starting the worker and waiting for the final display transfer.
Vault selects `display.pipeline()` for gameplay on the T-Display-S3 LCD
with I80-capable firmware. Menus and dialogue use blocking transfers.
The driver normally stages I80 transfers in two buffers. Vault selects
one staging buffer at startup to save 10 KiB of DMA memory on this board.
It keeps both full framebuffers for asynchronous gameplay.
Older firmware without I80 support falls back to `display.show()`.
While disconnected, hold the right button for one second to request
pairing, then hold Pair on the Xbox controller until its logo flashes quickly.

| Camera | Blocking | Pipeline | FPS gain |
| --- | ---: | ---: | ---: |
| Native 320 × 170 | 35.0 FPS | 42.2 FPS | 20.6% |
| Doubled 160 × 85 | 49.5 FPS | 64.3 FPS | 30.0% |

### T-Embed

Use the same private Xbox driver and `tdplay.main()` launcher as on the T-Display-S3. The T-Embed configuration selects rotation 3 with the wheel on the right. The game uses the Xbox controller for input.

The s3lcd T-Embed profile defaults to 40 MHz. At 80 MHz the test panel showed scattered red pixels. Update the board’s `tft_config.py` alongside the firmware to get the new clock and `ASYNC_SPI = True`.

When the profile enables `ASYNC_SPI` and s3lcd supports it, Vault uses `display.pipeline()` for full gameplay redraws. DMA sends the previous frame while the game polls the controller and draws into a second framebuffer. Each batch lasts up to 120 frames. Opening a menu, entering dialogue or losing the controller stops the batch and drains the transfer before the interface draws. Older firmware without `pipeline()` and profiles without `ASYNC_SPI` use blocking `show()` at the profile’s clock. Supplying a custom display also selects blocking mode and leaves its clock to the caller.

The following 40 MHz measurements include 120 scripted frames per floor, with the controller disconnected. The HUD stays at 320 × 170 in both modes.

| Camera | Blocking average | Async average | Async combat stress test (1,200 frames) |
| --- | ---: | ---: | ---: |
| Native 320 × 170 | 22.5 FPS | 37.3 FPS | 36.8 FPS |
| Doubled 160 × 85 | 27.7 FPS | 40.3 FPS | 40.0 FPS |

### Guition

The connection screen uses the Guition’s `tft_touch.Touch` driver for **Tap to Pair**.
Install the matching GT911 module alongside `tft_config.py`. The button accepts
a fresh touch inside its border while disconnected. A held finger or a drag from
outside the button does not start another scan. If touch is unavailable, use
`vault.main(force_pair=True)`. GPIO 0 is part of the RGB bus.

With zero-copy presentation, a 240 × 240 view doubled to 480 × 480 and a requested 5.6 MHz panel clock, three 60-frame scripted combat passes measured 21.28 FPS for the slime, shade and Ash King. These measure the rendering and game loop without a live controller. At 6.4 MHz the slime reached 24.32 FPS, but the shade and boss fell to 14.89 and 14.45 FPS respectively. The lower clock gave more consistent results at close range.

For the Guition’s newer buffered renderer, see [banded DMA results](benchmarks.md#banded-dma-rendering).
