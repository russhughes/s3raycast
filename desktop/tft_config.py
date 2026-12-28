"""SDL2 window for the desktop edition of The Sunless Vault."""
import s3lcd

BOARD = "unix-sdl"
display = None


def config(rotation=0):
    """Create a landscape window with a 640 × 448 logical framebuffer.

    Args:
        rotation: Accepted for compatibility with the board launch path.

    Returns:
        An uninitialized display shared with the SDL input adapter.
    """
    global display
    display = s3lcd.ESPLCD(640, 448, 2)
    return display
