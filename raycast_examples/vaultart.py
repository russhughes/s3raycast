"""Small RGB565 assets and a fixed-width font for The Sunless Vault."""

from array import array
import framebuf
from . import sprites

WIDTH = HEIGHT = 16
FIRST, LAST = 32, 126


def make_font():
    """Expand the built-in 8 by 8 font for the native s3lcd text renderer.

    Returns:
        One packed 16 by 16 monochrome bitmap per printable ASCII character.
    """
    glyph = framebuf.FrameBuffer(bytearray(8), 8, 8, framebuf.MONO_VLSB)
    output = bytearray()
    for code in range(FIRST, LAST + 1):
        glyph.fill(0)
        glyph.text(chr(code), 0, 0, 1)
        for row in range(8):
            bits = 0
            for x in range(8):
                bits = bits * 4 + 3 * glyph.pixel(x, row)
            output.extend(bytes((bits >> 8, bits & 255)) * 2)
    return output


FONT = make_font()

# Kenney Tiny Dungeon 1.0 (CC0), https://kenney.nl/assets/tiny-dungeon
# Exterior ink removed in the packed sprites. 0 is transparent, 1 is interior ink.
ART = (
    # Bat, tile_0120.png
    ((0xf81f, 0x3926, 0xed2d, 0xbb69, 0x71c6, 0xffff),
     "0000000000000000000000000000000000000000000000000000000000000000"
     "0000002002000000000300322300300000333422224333000033345225433300"
     "0033232222323300003330222203330000202033330202000000002002000000"
     "0000000000000000000000000000000000000000000000000000000000000000"
    ),
    # Shade, tile_0121.png
    ((0xf81f, 0x3926, 0x8cd6, 0xc65b),
     "0000000000000000000000000000000000000000000000000000023333200000"
     "0000233333320000000033333333000000003311311300000000331131130000"
     "0000333333330000000033311133000000303331113303000033233131323300"
     "0033233333323300003303333330330000030022222130000000033333000000"
    ),
    # Warden, tile_0122.png
    ((0xf81f, 0x3926, 0x8cd6, 0xbb69, 0xc65b, 0x530f, 0xed2d, 0x71c6, 0xffff),
     "0000000000000000000000000000000000200033330002000044533663354400"
     "0041173663711400000007333370000000245333333542000040153773510400"
     "0040217337120400004041333314040000404183381404000000411331140000"
     "0000200000020000000004000040000000000000000000000000000000000000"
    ),
    # Ash King, tile_0110.png
    ((0xf81f, 0x3926, 0xea26, 0xfb8d, 0x71c6, 0xf610, 0xbb69),
     "0000000000000000000000000000000000020023320020000021322332231200"
     "0000022332200000000212222221200000213444444312000000455555540000"
     "0002651551562000002111566511120000332111111233000033221111223300"
     "0022000000002200000222000022200000000000000000000000000000000000"
    ),
)
GATE = (
    ".....yyyyyy.....", "...yyssssssyy...", "..yswwwwwwwwsy..",
    ".yswwbbbbbbwwsy.", ".yswbbddddbbwsy.", ".yswbddddddbwsy.",
    ".yswbddyyddbwsy.", ".yswbdywwydbwsy.", ".yswbddyyddbwsy.",
    ".yswbddydddbwsy.", ".yswbddyyddbwsy.", ".yswbddddddbwsy.",
    ".yswbbbbbbbbwsy.", ".ysswwwwwwwwssy.", "yssssssssssssssy",
    "wwwwwwwwwwwwwwww",
)


def load(camera):
    """Install the campaign artwork including warning variants.

    Args:
        camera: Raycaster owning this run's texture registry.
    """
    sprites.load_art(camera)
    colors = {".": 0xf81f, "y": 0xfe47, "s": 0x634e, "w": 0xafff,
              "b": 0x04bb, "d": 0x18af}
    pixels = array("H", (colors[c] for row in GATE for c in row))
    camera.texture(19, pixels, 16, 16)
    for index, (palette, data) in enumerate(ART):
        pixels = array("H", (palette[int(c, 16)] for c in data))
        camera.texture(20 + index, pixels, 16, 16)
        hot = (0xf81f, 0x9000, 0xffc0, 0xfb00, 0xffff, 0xfc00, 0xff22, 0xf800, 0xfffc)
        camera.texture(30 + index, array("H", (hot[int(c, 16)] for c in data)), 16, 16)


def walls(camera, floor):
    """Set a distinct wall palette for each depth.

    Args:
        camera: Active raycaster.
        floor: Zero-based floor.
    """
    # camera.texture copies the pixels. Reuse one buffer and skip other depths.
    tile = bytearray(48 * 48 * 2)
    root = __file__[:-len("vaultart.py")]
    with open(root + "caves.bin", "rb") as stream:
        stream.seek(floor * 8 * len(tile))
        for index in range(1, 9):
            if stream.readinto(tile) != len(tile):
                raise ValueError("Incomplete cave artwork")
            camera.texture(index, tile, 48, 48)

    with open(root + "stone.bin", "rb") as stream:
        stream.seek(floor * 8192)
        camera.stone(stream.read(8192))
