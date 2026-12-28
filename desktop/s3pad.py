"""Adapt SDL GameController buttons and desktop keyboard input to Vault."""
import time
import tft_config

# Bit positions match SDL_GameControllerButton on SDL2.
A, B, X, Y = 1, 2, 4, 8
VIEW, MENU, LB, RB = 16, 64, 512, 1024
UP, DOWN, LEFT, RIGHT = 2048, 4096, 8192, 16384
BUTTONS = {"Return": A, "E": A, "Backspace": B, "M": B, "Space": X,
           "H": Y, "Tab": VIEW, "Escape": MENU, "Q": LB, "F": RB,
           "Up": UP, "Down": DOWN}
HATS = ((8, 1, 2), (7, 0, 3), (6, 5, 4))


class Gamepad:
    """Provide one input sample per frame with button edges and analog axes."""

    dead_zone = 6000
    error = None
    state = "ready"

    def __enter__(self):
        """Bind input to the current window and reset all held buttons."""
        self.window = tft_config.display
        self.buttons = self.edges = 0
        self.controller = None
        self.focused = False
        self.wait_buttons = self.wait_keys = False
        self.last = time.ticks_ms()
        self.window.title("The Sunless Vault   |   Enter: begin   Esc: menu   |   Connect Xbox via USB or Bluetooth")
        return self

    def __exit__(self, exc_type, exc, traceback):
        """Let the display's deinit release the SDL controller."""
        self.window = None

    def poll(self):
        """Read SDL input, cap frame rate and signal focus or controller loss.

        Returns:
            True because keyboard controls remain available without a gamepad.
        """
        delay = 16 - time.ticks_diff(time.ticks_ms(), self.last)
        if delay > 0:
            time.sleep_ms(delay)
        self.last = time.ticks_ms()
        name, buttons, lx, ly, rx, ry, lt, rt, keys, close, focus = self.window.controls()
        lost = self.controller is not None and name != self.controller
        self.interrupted = lost or (self.focused and not focus)
        self.close_requested = close
        if name != self.controller:
            self.wait_buttons = True
            self.controller = name
            print("SDL controller:", name or "disconnected")
            self.window.title("The Sunless Vault   |   " + (name or "Keyboard   |   Connect Xbox via USB or Bluetooth"))
        self.focused = focus
        if not focus or self.interrupted:
            self.wait_buttons = self.wait_keys = True
        # Re-arm each input separately so a held controller cannot block the keyboard.
        if self.wait_buttons:
            if focus and not self.interrupted and not buttons:
                self.wait_buttons = False
            buttons = lx = ly = rx = ry = rt = 0
        if self.wait_keys:
            if focus and not self.interrupted and not keys:
                self.wait_keys = False
            keys = ()
        for key in keys:
            buttons |= BUTTONS.get(key, 0)
        self.edges = buttons & ~self.buttons
        self.buttons = buttons
        # Arrow keys look around in the world and navigate menu lists.
        self.lx = (("D" in keys) - ("A" in keys)) * 32767 or lx
        self.ly = (("S" in keys) - ("W" in keys)) * 32767 or ly
        self.rx = (("Right" in keys) - ("Left" in keys)) * 24576 or rx
        self.ry = (("Down" in keys) - ("Up" in keys)) * 32767 or ry
        self.rt = 1023 if "Left Shift" in keys else max(0, rt) >> 5
        vertical = bool(buttons & DOWN) - bool(buttons & UP)
        horizontal = bool(buttons & RIGHT) - bool(buttons & LEFT)
        self.hat = 0 if "Up" in keys or "Down" in keys else HATS[vertical+1][horizontal+1]
        return True

    def pressed(self, mask):
        """Return whether any masked button went down during this sample."""
        return bool(self.edges & mask)

    def held(self, mask):
        """Return whether any masked button is currently held."""
        return bool(self.buttons & mask)
