"""The Amber Seal, a short Xbox dungeon for the Guition ESP32-S3."""

from array import array
import framebuf
import gc
import time
import s3pad
import s3raycast
import tft_config
from . import guition
from .dungeon import status
from .quest import Quest

# Kenney Tiny Dungeon 1.0 (CC0), https://kenney.nl/assets/tiny-dungeon
# Exterior ink removed in the packed sprites. 0 is transparent, 1 is interior ink.
ART = (
    # Closed chest, tile_0090.png
    ((0xf81f, 0x3926, 0xbb69, 0x8cd6, 0xc65b, 0xed2d, 0x5b51, 0x2148, 0x71c6),
     "0000000000000000000000000000000000000000000000000000000000000000"
     "0023322222233200002445555554420000233244442332000044464774644400"
     "0044464774644400008111444411180000811111111118000021111111111200"
     "0022222222222200006888888888860000422222222224000044444444444400"
    ),
    # Open chest, tile_0091.png
    ((0xf81f, 0x3926, 0xbb69, 0x8cd6, 0xc65b, 0xed2d, 0x5b51, 0x2148, 0x71c6),
     "0000000000000000000000000000000000233222222332000024455555544200"
     "0023324444233200004446477464440000444647746444000081114444111800"
     "0081111111111800008111111111180000211111111112000021111111111200"
     "0022222222222200006888888888860000422222222224000044444444444400"
    ),
)
# Original floor spikes, key and the slime's attack warning.
ICONS = (
    ("..............", "..............", "..............", "..............",
     "...w...w...w..", "...s...s...s..", "..ws..ws..ws..", "..ws..ws..ws..",
     ".www.www.www..", ".ssssssssssss.", ".rrrrrrrrrrrr.", "..............",
     "..............", ".............."),
    ("............", "..yyy.......", ".ywwwy......", ".yw..y......",
     ".yw..yy.....", "..yyyyyy....", "......yyy...", ".......yyy..",
     ".......yyyy.", ".......y.yy.", "............", "............"),
)


def load_art(camera):
    """Install shared and quest-specific sprites.

    Args:
        camera: Raycaster for this session.
    """
    guition.add_sprites(camera)
    for index, (palette, data) in enumerate(ART):
        camera.texture(14 + index, array("H", (palette[int(c, 16)] for c in data)), 16, 16)
    colors = {".": 0xf81f, "w": 0xffff, "s": 0xad55, "y": 0xff20, "r": 0xf800}
    for index, rows in enumerate(ICONS):
        pixels = array("H", (colors[c] for row in rows for c in row))
        camera.texture(16 + index, pixels, len(rows), len(rows))
    _, data = guition.ART[2]
    warning = (0xf81f, 0x5000, 0xffe0, 0xfc20, 0xf800)
    camera.texture(18, array("H", (warning[int(c, 16)] for c in data)), 16, 16)


class Strip:
    """Cache a double-size text strip until its text or color changes."""

    def __init__(self):
        """Allocate one reusable 480 by 24 RGB565 overlay."""
        self.pixels = bytearray(480 * 24 * 2)
        self.fb = framebuf.FrameBuffer(self.pixels, 480, 24, framebuf.RGB565)
        self.mask = framebuf.FrameBuffer(bytearray(240), 240, 8, framebuf.MONO_VLSB)
        self.text = self.color = None

    def draw(self, display, y, text, color):
        """Present the cached strip at a screen edge.

        Args:
            display: Initialized Guition display.
            y: Screen row.
            text: Message up to 30 characters.
            color: Foreground RGB565 value.
        """
        if text != self.text or color != self.color:
            self.text, self.color = text, color
            self.fb.fill(0x1082)
            self.mask.fill(0)
            self.mask.text(text, 120 - 4 * len(text), 0, 1)
            for row in range(8):
                for col in range(240):
                    if self.mask.pixel(col, row):
                        self.fb.fill_rect(2 * col, 4 + 2 * row, 2, 2, color)
        display.blit_buffer(self.pixels, 0, y, 480, 24)


def draw(display, camera, game, top, bottom):
    """Render the world and the player's current actions.

    Args:
        display: Guition display.
        camera: Raycaster with the quest textures installed.
        game: Active quest.
        top: Player status strip.
        bottom: Action and objective strip.
    """
    if game.dirty:
        camera.sprites(game.sprites)
        game.dirty = False
    p = game.player
    camera.render(display, p.x, p.y, p.angle, 2)
    compass = ("E", "SE", "S", "SW", "W", "NW", "N", "NE")
    direction = compass[int(p.angle * 1.27323954 + 0.5) % 8]
    item = "SEAL" if game.seal else "KEY" if game.key else "---"
    top.draw(display, 0, "HP %2d/10   Y x%d   %s   %s" % (
        game.hp, game.potions, item, direction), 0xfbe0 if game.hp <= 3 else 0xffff)
    hint = game.hint()
    bottom.draw(display, 456, hint, 0xfb00 if hint.startswith("SLIME") else 0xff6a)
    color = 0xff40 if game.cooldown > 0 else 0xffff
    display.fill_rect(236, 239, 8, 2, color)
    display.fill_rect(239, 236, 2, 8, color)


def main(timeout_ms=0):
    """Play The Amber Seal until Menu, Ctrl-C or a test deadline.

    Args:
        timeout_ms: Optional maximum duration, zero for unlimited play.
    """
    camera = s3raycast.Raycaster(240, 240)
    camera.map(guition.WORLD, 10, 10)
    for tile in (1, 2):
        camera.texture(tile, guition.make_wall(tile), 64, 64)
    camera.shading(6)
    load_art(camera)
    top, bottom = Strip(), Strip()
    game = Quest(guition.WORLD)
    gc.collect()
    display = tft_config.config(zero_copy=True, freq=8_000_000)
    display.init()
    try:
        with s3pad.Gamepad() as pad:
            start = last = time.ticks_ms()
            state = None
            while not timeout_ms or time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
                ready = pad.poll()
                now = time.ticks_ms()
                dt = time.ticks_diff(now, last) / 1000
                last = now
                if state != pad.state:
                    state = pad.state
                    print("Xbox", state, pad.error or "")
                    dt = 0
                    if not ready:
                        draw(display, camera, game, top, bottom)
                        prompt = {"neutral": "Release sticks and buttons",
                                  "pairing": "Hold Xbox Pair to connect",
                                  "failed": "Xbox failed - check console"}.get(
                                      state, "Turn on Xbox controller")
                        status(display, prompt)
                        display.show()
                if not ready:
                    if state == "failed":
                        raise RuntimeError(pad.error)
                    time.sleep_ms(15)
                    continue
                if pad.pressed(s3pad.MENU):
                    break
                if game.won or not game.hp:
                    if pad.pressed(s3pad.B):
                        game = Quest(guition.WORLD)
                else:
                    game.player.control(pad, dt)
                    game.tick(dt, pad.pressed(s3pad.A),
                              pad.held(s3pad.X) or pad.pressed(s3pad.X), pad.pressed(s3pad.Y))
                draw(display, camera, game, top, bottom)
                display.show()
    finally:
        display.deinit()
