"""Shared Tiny Dungeon sprites and texture IDs for the demos and Vault."""
from array import array

# Kenney Tiny Dungeon 1.0 (CC0), https://kenney.nl/assets/tiny-dungeon
# Exterior ink removed in the packed sprites. 0 is transparent, 1 is interior ink.
ART = (
    # Knight, tile_0096.png
    ((0xf81f, 0x3926, 0xc65b, 0x8cd6, 0x530f, 0xbb69),
     "0000000000000000000000000000000000000000000000000000000220000000"
     "0000032222300000000043222234000000003333333300000000331313130000"
     "0000331313130000000033333333000000022111111220000002232222322000"
     "0044332442334400004405555550440000000440044000000000022002200000"
    ),
    # Wizard, tile_0084.png
    ((0xf81f, 0x3926, 0x9a74, 0xd3ba, 0x8cd6, 0xf610, 0x2148, 0xc65b, 0xbb69, 0xadb9),
     "0000000000000000000000000000000000002222000000000002122222000000"
     "0000022222200000000233333333200000032111111230000002455555542000"
     "0000456656650000000005577750000000002545554200000055227777725500"
     "0055227777725500002218777771220000221227792122000000227772200000"
    ),
    # Slime, tile_0108.png
    ((0xf81f, 0x3926, 0x6ffa, 0x4716, 0x24ad),
     "0000000000000000000000000000000000000000000000000000000000000000"
     "0000002222000000000003222230000000000333333000000000031331300000"
     "0000431331340000000043333334000000034331133430000003433113343000"
     "0000033333300000000000333300000000000000000000000000000000000000"
    ),
    # Potion, tile_0115.png
    ((0xf81f, 0x3926, 0xbb69, 0xed2d, 0x8cd6, 0xc65b, 0xfb8d, 0xea26),
     "0000000000000000000000000000000000000000000000000000000000000000"
     "0000002332000000000000233200000000000004400000000000000550000000"
     "0000006666000000000007666670000000000777777000000000077777700000"
     "0000007777000000000000000000000000000000000000000000000000000000"
    ),
)
ACTORS = (
    (10, 6.8, 3.5, 0.88), (11, 8.4, 4.7, 0.90),
    (12, 6.1, 6.7, 0.55), (13, 5.5, 6.9, 0.40),
    (10, 3.4, 6.3, 0.88), (11, 1.5, 5.4, 0.90),
    (12, 2.2, 3.4, 0.55), (13, 4.3, 1.6, 0.40),
)


def add_sprites(camera):
    """Register shared textures and place eight floor-standing billboards.

    Args:
        camera: Raycaster with wall textures already configured.
    """
    for index, (palette, data) in enumerate(ART):
        pixels = array("H", (palette[int(digit, 16)] for digit in data))
        camera.texture(10 + index, pixels, 16, 16)
    camera.sprites(ACTORS)


# Kenney Tiny Dungeon 1.0 (CC0), https://kenney.nl/assets/tiny-dungeon
# Exterior ink removed in the packed sprites. 0 is transparent, 1 is interior ink.
CHESTS = (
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
    add_sprites(camera)
    for index, (palette, data) in enumerate(CHESTS):
        camera.texture(14 + index, array("H", (palette[int(c, 16)] for c in data)), 16, 16)
    colors = {".": 0xf81f, "w": 0xffff, "s": 0xad55, "y": 0xff20, "r": 0xf800}
    for index, rows in enumerate(ICONS):
        pixels = array("H", (colors[c] for row in rows for c in row))
        camera.texture(16 + index, pixels, len(rows), len(rows))
    _, data = ART[2]
    warning = (0xf81f, 0x5000, 0xffe0, 0xfc20, 0xf800)
    camera.texture(18, array("H", (warning[int(c, 16)] for c in data)), 16, 16)
