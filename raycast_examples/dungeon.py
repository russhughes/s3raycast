"""Walk the Guition dungeon using an Xbox BLE controller."""

import framebuf
import gc
import time
import s3pad
import s3raycast
import tft_config
from . import guition
from .player import Player

# Knight, wizard and slime footprints in map cells. Potions are passable.
RADII = {10: 0.26, 11: 0.26, 12: 0.20}
OBSTACLES = tuple((x, y, RADII[tile]) for tile, x, y, _ in guition.ACTORS
                  if tile in RADII)


def status(display, text):
    """Draw a centered connection prompt using MicroPython's built-in font.

    Args:
        display: Initialized Guition display.
        text: Short ASCII instruction.
    """
    width = len(text) * 8
    mask = framebuf.FrameBuffer(bytearray(width), width, 8, framebuf.MONO_VLSB)
    mask.text(text, 0, 0, 1)
    display.fill_rect(0, 210, 480, 60, 0x1082)
    for y in range(8):
        for x in range(width):
            if mask.pixel(x, y):
                display.fill_rect(240 - width + 2 * x, 232 + 2 * y, 2, 2, 0xffff)


def main(timeout_ms=0):
    """Play until Menu, Ctrl-C or an optional timeout.

    Args:
        timeout_ms: Maximum session duration in milliseconds, zero for unlimited.
    """
    camera = s3raycast.Raycaster(240, 240)
    camera.map(guition.WORLD, 10, 10)
    for tile in (1, 2):
        camera.texture(tile, guition.make_wall(tile), 64, 64)
    camera.shading(6)
    guition.add_sprites(camera)
    player = Player(guition.WORLD, 10, 5.0, 4.5, obstacles=OBSTACLES)
    gc.collect()
    display = tft_config.config(zero_copy=True, freq=8_000_000)
    display.init()
    try:
        with s3pad.Gamepad() as pad:
            start = previous = time.ticks_ms()
            state = None
            frames = 0
            while not timeout_ms or time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
                ready = pad.poll()
                now = time.ticks_ms()
                dt = time.ticks_diff(now, previous) / 1000
                previous = now
                if state != pad.state:
                    state = pad.state
                    print("Xbox", state, pad.error or "")
                    dt = 0
                    if not ready:
                        camera.render(display, player.x, player.y, player.angle, 2)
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
                player.control(pad, dt)
                camera.render(display, player.x, player.y, player.angle, 2)
                display.show()
                frames += 1
            print("Frames", frames, "reports", pad.reports, "pose", player.x, player.y, player.angle)
    finally:
        display.deinit()
