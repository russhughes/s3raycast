"""Crystal Run, a turn-based s3raycast game. Run with MicroPython."""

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


def place_objects(camera, carrying):
    """Show the crystal until collected, then reveal the exit."""
    if carrying:
        camera.sprites([(11, EXIT[0] + .5, EXIT[1] + .5, .95)])
    else:
        camera.sprites([(10, GEM[0] + .5, GEM[1] + .5, .6)])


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


def play(target, width, height, show, read=input, overlay=None):
    """Play until the player escapes or quits.

    Args:
        target: Writable RGB565 buffer or initialized s3lcd display.
        width: Target width in pixels.
        height: Target height in pixels.
        show: Zero-argument callback that presents a finished frame.
        read: Input function accepting a prompt and returning a string.
        overlay: Optional function receiving the position, heading and crystal state.

    Returns:
        True on escape, False on quit.
    """
    camera = make_camera(width, height)
    x, y, facing = 1, 1, 0
    carrying = False
    place_objects(camera, carrying)
    while True:
        camera.render(target, x + .5, y + .5, facing * math.pi / 2)
        if overlay is not None:
            overlay(x, y, facing, carrying)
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


def window():
    """Play in an SDL2 window using the desktop s3lcd module.

    Returns:
        True if the last round ended at the gate, otherwise False.
    """
    import framebuf
    import time
    import s3lcd

    display = s3lcd.ESPLCD(240, 160, 4)
    hud = framebuf.FrameBuffer(display, 240, 160, framebuf.RGB565)
    keys = {"W": "w", "Up": "w", "A": "a", "Left": "a", "D": "d",
            "Right": "d", "Q": "q", "Escape": "q", "Quit": "q", "R": "r"}

    def read_key(prompt):
        """Wait for one movement or quit key while servicing window events."""
        while True:
            key = keys.get(display.poll())
            if key and (key != "r" or prompt == "replay"):
                return key
            time.sleep_ms(10)

    def overlay(x, y, facing, carrying):
        """Draw the objective, location and controls over the rendered view."""
        won = carrying and (x, y) == EXIT
        goal = "You escaped!" if won else "Find the gate" if carrying else "Find the crystal"
        hud.fill_rect(0, 0, 240, 16, 0x08c4)
        hud.text(goal, 6, 4, 0x47ff)
        hud.text("%d,%d %s" % (x, y, "ESWN"[facing]), 194, 4, 0xffff)
        hud.fill_rect(0, 144, 240, 16, 0x08c4)
        help_text = "R Replay    Q Quit" if won else "W Walk   A/D Turn   Q Quit"
        hud.text(help_text, (240 - len(help_text) * 8) // 2, 148, 0xffff)

    display.init()
    try:
        display.title("Crystal Run  |  s3raycast")
        display.poll()  # Take over event handling before the first show().
        while play(display, 240, 160, display.show, read_key, overlay):
            while True:
                key = read_key("replay")
                if key == "q":
                    return True
                if key == "r":
                    break
        return False
    finally:
        display.deinit()


def main():
    """Use the board LCD, a Unix SDL2 window or a terminal preview."""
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
    if "--window" in sys.argv:
        return window()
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
