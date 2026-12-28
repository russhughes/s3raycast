# Your first s3raycast game

[Library reference](../README.md) · [Inside The Sunless Vault](inside-the-vault.md) · [Player guide](sunless-vault.md)

**Crystal Run** is a small first-person treasure hunt. Walk into the blue crystal, find the arch it unlocks and step through. You’ll write the map, draw the walls, place the treasure and make the rules. The game runs one turn per command so you can inspect each frame. You need no external artwork or gamepad.

![A blue crystal floating in a brick corridor](images/crystal.png)

[Complete source for Crystal Run](../raycast_examples/crystal_run.py) · [Skip to the controls](#play-a-round)

## What does the library do?

Think of a level as squared paper. Each square is either floor or a solid block. From the player’s position, the renderer traces one ray per column of the picture, stops at the first wall and draws it taller when it is close. This is **raycasting**. A **sprite** is a flat picture in the world that always faces the camera. Walls can hide it.

MicroPython decides where you can walk, whether you collected the crystal and when you win. The native C module turns the map, objects and camera pose into pixels. The same camera can fill a byte buffer on a computer or draw directly into a compatible display.

## Choose a place to run it

Choose a [color window](#unix-window), a [text terminal](#on-a-computer) or an [ESP32-S3 LCD](#on-an-esp32-s3). The six coding steps below build the terminal and board versions. The [complete example](../raycast_examples/crystal_run.py) adds an optional SDL2 window with an objective and controls.

### Unix window

To play without compiling, [download the Linux or Windows package](inside-the-vault.md#desktop-play).

To build from source, use a desktop session with a compiler, GNU Make, Python 3, pkg-config and SDL2 development headers (`libsdl2-dev` on Debian or Ubuntu). Start in the s3raycast root. You need sibling checkouts of MicroPython v1.29.0 and [s3lcd_sdl2 v0.3.0](https://github.com/russhughes/s3lcd_sdl2/tree/v0.3.0) with the writable RGB565 buffer and input methods.

Clone any missing checkout from the s3raycast root.

```sh
git clone --branch v1.29.0 --depth 1 https://github.com/micropython/micropython.git ../micropython
git clone --branch v0.3.0 --depth 1 https://github.com/russhughes/s3lcd_sdl2.git ../s3lcd_sdl2
```

Build and run Crystal Run.

```sh
MP="$PWD/../micropython"
make -C "$MP/mpy-cross"
make -C "$MP/ports/unix" submodules
make -C "$MP/ports/unix" BUILD=build-sdl2 USER_C_MODULES="$PWD/src $PWD/../s3lcd_sdl2/src"
"$MP/ports/unix/build-sdl2/micropython" -X heapsize=4m raycast_examples/crystal_run.py --window
```

Click the window and press **W** or **↑** to walk, **A/D** or **←/→** to turn. Each press takes one turn immediately. Collect the blue crystal and walk through the arch. Press **R** after escaping to replay, or **Esc** or **Q** to quit. Omit `--window` to run in the terminal.

The renderer writes 240 × 160 RGB565 pixels directly into `s3lcd.ESPLCD`. A `framebuf.FrameBuffer` shares that memory to add the objective and controls. SDL2 presents the result at 4× scale. The window handles keys through `display.poll()` while the terminal version waits for `input()`.

### On a computer

**Terminal mode.** You need a Unix shell, a C compiler, GNU Make, Git and Python 3. The build creates a MicroPython executable with `s3raycast`. It runs without a board, ESP-IDF or `s3lcd`.

**1. Get MicroPython.** Open a terminal in the directory containing this project’s `README.md` and `raycast_examples/`. If you already have a sibling `micropython/` checkout at v1.29.0, skip this command.

```sh
git clone --branch v1.29.0 --depth 1 https://github.com/micropython/micropython.git ../micropython
```

**2. Build the interpreter.** Run these commands in the same terminal. If you already built this executable, go to step 3.

```sh
ROOT="$PWD"
MP="$ROOT/../micropython"
make -C "$MP/mpy-cross"
make -C "$MP/ports/unix" submodules
make -C "$MP/ports/unix" BUILD=build-ray USER_C_MODULES="$ROOT/src"
```

**3. Check the build and play.** From the project root, use the executable you built. Running `python3` or a system copy of `micropython` can load a different interpreter.

```sh
RAY="../micropython/ports/unix/build-ray/micropython"
"$RAY" -c 'import s3raycast; print(s3raycast.Raycaster)'
"$RAY" raycast_examples/crystal_run.py
```

The check should print `<class 'Raycaster'>`. Make the terminal at least 60 columns wide. You should see a maze made of characters followed by this prompt.

```text
Cell 1 1 E Find the crystal
w forward, a/d turn, q quit >
```

Type `w` and press Enter. The scene redraws one step closer to the crystal. The color illustrations show the pixels before conversion to text. Continue to [play a round](#play-a-round) or [write your own version](#1-start-with-a-map).

### On an ESP32-S3

**1. Check the board.** You need [firmware with both native modules](boards.md) and the [display profile](boards.md#display-profiles) for your board. At the board’s MicroPython prompt (`>>>`), run

```python
import s3raycast, s3lcd, tft_config
print(tft_config.BOARD)
```

If a native module is missing, build and install the combined firmware. If only `tft_config` is missing, copy the profile to the device root and reset. Close the serial session before running `mpremote`.

**2. Copy the example.** On your computer, run `mpremote connect list` in the project root. Save any running game first. Replace the sample port below with your board’s port and check that `crystal_run.py` is free to use.

```sh
PORT=/dev/ttyACM0
mpremote connect "$PORT" cp raycast_examples/crystal_run.py :crystal_run.py
mpremote connect "$PORT" repl
```

**3. Start the game.** At the board’s `>>>` prompt, enter these two lines. Keep the terminal open for movement commands.

```python
import crystal_run
crystal_run.main()
```

The board draws the 3D view on the LCD. The terminal prints your location and asks for your next move. Use **q** and Enter to release the display before leaving the REPL.

## 1. Start with a map

Create an empty `crystal_run.py` in the project root. Keep the supplied `raycast_examples/crystal_run.py` as a reference. Append the six numbered sections in order. Code marked **Try it** is a temporary check you run separately. You can also follow along in the complete source.


```python
import math
from array import array
import s3raycast

ROOM = (
    "111111111",
    "100000001",
    "101110101",
    "100010101",
    "101010101",
    "100010001",
    "111111111",
)
WIDTH = len(ROOM[0])
HEIGHT = len(ROOM)
GRID = bytes(int(tile) for row in ROOM for tile in row)
STEPS = ((1, 0), (0, 1), (-1, 0), (0, -1))
GEM = (4, 1)
EXIT = (7, 5)
```

Every string is one row. We turn its digits into numeric bytes, so a floor is byte 0 rather than the character `"0"`, whose value is 48. The C module expects exactly `WIDTH * HEIGHT` bytes, here 63.

Count from zero at the top left. Moving east increases x. Moving south increases y. Find a cell at `GRID[y * WIDTH + x]`. The start, crystal and exit are all floor cells. Here is the same map with their positions marked.

```text
    012345678
  0 #########
  1 #>..*...#
  2 #.###.#.#
  3 #...#.#.#
  4 #.#.#.#.#
  5 #...#..E#
  6 #########
```

**Try it.** After the map definitions, run this check once. Remove it before continuing.

```python
camera = s3raycast.Raycaster(240, 160)
camera.map(GRID, WIDTH, HEIGHT)
pixels = bytearray(240 * 160 * 2)
camera.render(pixels, 1.5, 1.5, 0)
print(camera.depth(120))
```

![First frame with untextured amber walls and a plain floor](images/first-room.png)

You should get **6.5**. The player occupies the center of cell (1, 1), so the camera starts at x = 1.5. Facing east at angle zero, the center ray hits the wall at x = 8. The distance is 8 − 1.5. The buffer holds 38,400 pixels at two bytes each, or 75 KiB. Rendering into it does not update a display by itself.

## 2. Paint the walls and make two sprites

A texture is a rectangle of colors stored one row at a time. RGB565 packs red, green and blue into 5, 6 and 5 bits. For example, `0xF800` is red. An `array("H")` stores each color as one native 16-bit value.


```python
def make_camera(width, height):
    """Build a reusable camera with a wall, a crystal and a gate.

    Args:
        width: Logical view width in pixels.
        height: Logical view height in pixels.

    Returns:
        A configured Raycaster.
    """
    camera = s3raycast.Raycaster(width, height)
    camera.map(GRID, WIDTH, HEIGHT)
    camera.shading(7)
    wall = array("H")
    for y in range(16):
        for x in range(16):
            seam = y % 4 == 0 or (x + 4 * (y // 4)) % 8 == 0
            wall.append(0x39A8 if seam else 0xD50B if y % 4 == 1 else 0xA388)
    camera.texture(1, wall, 16, 16)
    key = 0xF81F
    palette = (key, 0x04DF, 0x47FF, 0xFFFF)
    gem = ("0002000", "0023200", "0233220", "1232211",
           "0122110", "0011100", "0001000")
    gate = ("0022200", "0233320", "2300032", "2300032",
            "2100012", "2100012", "2100012")
    for tile, rows in ((10, gem), (11, gate)):
        pixels = array("H", (palette[int(c)] for row in rows for c in row))
        camera.texture(tile, pixels, 7, 7)
    return camera
```

![The same view with staggered brickwork, mortar and distance shading](images/brick.png)

The wall uses texture 1 because the map contains 1s. Each fourth row is mortar. The offset shifts every other course by half a brick. Try changing `shading(7)` to `shading(0)` to see the far end brighten.

The crystal and gate use IDs 10 and 11. Their little pictures are seven rows of palette indices. The default transparent color, magenta `0xF81F`, is index 0 in our palette. The transparent corners let the corridor show through.

## 3. Put the crystal in the world


```python
def place_objects(camera, carrying):
    """Show the crystal until collected, then reveal the exit."""
    if carrying:
        camera.sprites([(11, EXIT[0] + .5, EXIT[1] + .5, .95)])
    else:
        camera.sprites([(10, GEM[0] + .5, GEM[1] + .5, .6)])
```

A sprite entry contains its texture ID, center x, center y and height in cells. A height of 0.6 makes the crystal shorter than a wall. The renderer takes a snapshot of the list. Replacing the list after collection removes the crystal and reveals the arch in a single call.

**Try it.** With the definitions above loaded, run the following separately to check the crystal view. It produces the first image in this tutorial.

```python
camera = make_camera(240, 160)
place_objects(camera, False)
pixels = bytearray(240 * 160 * 2)
camera.render(pixels, 1.5, 1.5, 0)
```

## 4. Turn and walk without crossing walls


```python
def step(x, y, facing, command):
    """Resolve one turn, rejecting moves into solid cells.

    Args:
        x: Current column.
        y: Current row.
        facing: Direction index, starting east and increasing clockwise.
        command: One of w, a or d.

    Returns:
        Updated column, row and direction.
    """
    if command == "a":
        facing = (facing - 1) % 4
    elif command == "d":
        facing = (facing + 1) % 4
    elif command == "w":
        dx, dy = STEPS[facing]
        nx, ny = x + dx, y + dy
        if 0 <= nx < WIDTH and 0 <= ny < HEIGHT and not GRID[ny * WIDTH + nx]:
            x, y = nx, ny
    return x, y, facing
```

The four entries in `STEPS` point east, south, west and north. Adding one turns right and subtracting one turns left. Modulo four wraps around. Keeping the position as integer cell coordinates makes a single collision check sufficient for each one-cell move.

**Try it.** These checks exercise a wall, a turn and an open path without drawing anything.

```python
assert step(1, 1, 3, "w") == (1, 1, 3)
assert step(1, 1, 0, "a") == (1, 1, 3)
assert step(1, 1, 0, "w") == (2, 1, 0)
```

## 5. Add the game loop and win condition


```python
def play(target, width, height, show, read=input):
    """Play until the player escapes or quits.

    Args:
        target: Writable RGB565 buffer or initialized s3lcd display.
        width: Target width in pixels.
        height: Target height in pixels.
        show: Zero-argument callback that presents a finished frame.
        read: Input function accepting a prompt and returning a string.

    Returns:
        True on escape, False on quit.
    """
    camera = make_camera(width, height)
    x, y, facing = 1, 1, 0
    carrying = False
    place_objects(camera, carrying)
    while True:
        camera.render(target, x + .5, y + .5, facing * math.pi / 2)
        show()
        if (x, y) == EXIT and carrying:
            print("You escaped with the crystal!")
            return True
        print("Cell", x, y, "ESWN"[facing],
              "Find the gate" if carrying else "Find the crystal")
        command = read("w forward, a/d turn, q quit > ").strip().lower()
        if command == "q":
            return False
        x, y, facing = step(x, y, facing, command)
        if (x, y) == GEM and not carrying:
            carrying = True
            place_objects(camera, carrying)
            print("Crystal collected. The gate is open.")
```

Each turn draws the scene, presents it, checks for victory and reads one command. Multiplying the direction index by π/2 turns quarter turns into radians. Only the game knows what collecting a crystal means. The renderer simply gets a new sprite list.

![The cyan exit arch seen from the eastern passage after collecting the crystal](images/gate.png)

## 6. Connect the output

Add this last section. The display version passes the initialized LCD and its `show` method to the same loop the Unix version uses. The `finally` block releases the panel when you quit or interrupt the game. The Unix version converts each sampled pixel into a character so you can play without hardware.


```python
def main():
    """Use the board display on ESP32 or a text preview on Unix MicroPython."""
    import sys
    if sys.platform == "esp32":
        import tft_config
        if getattr(tft_config, "BOARD", "") == "esp32-4848s040c_i":
            display = tft_config.config(zero_copy=True, double_buffer=True,
                                        freq=7200000, bounce_buffer_lines=6)
        else:
            display = tft_config.config(rotation=getattr(tft_config, "WIDE", 0))
        display.init()
        try:
            return play(display, display.width(), display.height(), display.show)
        finally:
            display.deinit()
    width, height = 240, 160
    pixels = bytearray(2 * width * height)

    def preview():
        """Print a small grayscale preview of the native RGB565 view."""
        levels = " .:-=+*#%@"
        for y in range(0, height, 8):
            line = ""
            for x in range(0, width, 4):
                i = 2 * (y * width + x)
                value = pixels[i] | (pixels[i + 1] << 8)
                light = (value >> 11) + ((value >> 5) & 63) + (value & 31)
                line += levels[light * 9 // 125]
            print(line)

    return play(pixels, width, height, preview)


if __name__ == "__main__":
    main()
```

## Play a round

To play your own version, use the same launch steps for [Unix](#on-a-computer) or [ESP32-S3](#on-an-esp32-s3), replacing `raycast_examples/crystal_run.py` with `crystal_run.py`. On the board, reset after copying to clear any previously imported version. In the terminal or serial console, type **one letter followed by Enter** per turn. In the SDL2 window, press the letter alone.

| Key | Action |
|---|---|
| **w** | Walk forward one open cell |
| **a** / **d** | Turn left / right by 90 degrees |
| **q** | Quit |

For a repeatable walkthrough, press **w** three times to collect the crystal at (4, 1). Walk forward three more times, then turn right with **d** at (7, 1). Walk forward four times. You should see **You escaped with the crystal!**

### What to expect on a T-Embed

This route was tested on a physical LilyGO T-Embed with MicroPython 1.29, s3lcd and s3raycast. The two screenshots below come directly from the board’s 320 × 170 framebuffer. The wider screen shows less floor and ceiling than the 240 × 160 tutorial frames.

| Start at (1, 1) facing east | At (7, 3) facing south |
|---|---|
| ![T-Embed opening frame with the crystal in the corridor](images/t-embed-crystal.png) | ![T-Embed showing the arch two steps before the exit](images/t-embed-gate.png) |

The terminal prints `Crystal collected. The gate is open.` at (4, 1). After passing through the arch, `main()` returns `True`. Enter `crystal_run.main()` again at the same prompt for another round. Quitting with **q** returns `False`. Both paths release the display.

If you left the serial terminal while the game was waiting for a move, reconnect with `mpremote connect "$PORT" repl` and press Enter once to repeat the prompt. You can use **Ctrl+]** to leave mpremote.

## Make it yours

- Move `GEM` to (3, 3). Trace the route on the map before playing. Verify that changing the goal never opens a wall.
- Try `camera.look(12)` after camera setup on current firmware. Look down to bring the floor into view, then try −12 to look up.
- For a moving target, call `camera.move(0, x, y)` on the active sprite and update the pickup rule to use the same coordinates.
- For smooth movement, see how [the campaign's Player](../raycast_examples/player.py) checks a circular footprint in small steps. A simple endpoint check can skip walls at sprint speed.

## If something goes wrong

| Symptom | Check |
|---|---|
| Missing `s3raycast` | Run the newly built MicroPython executable or matching firmware. Standard desktop Python cannot import this native module. |
| Expected one byte per cell | Check every string length and convert digits to numbers. |
| Camera inside wall | Check the destination cell before moving. Keep the 0.5 offset in the render call. |
| Short buffer or wrong LCD size | Use two bytes per physical pixel. For 2× output, halve both logical dimensions and pass scale 2 to `render`. |
| Display shows a frame and waits | Type a command in the serial terminal and press Enter. This game advances one turn at a time. |

Next, read the [library reference](../README.md#standalone-rgb565-output) for textures, depth and display output, or [follow a frame through The Sunless Vault](inside-the-vault.md).
