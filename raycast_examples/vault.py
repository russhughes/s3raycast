"""The Sunless Vault. Xbox controls and adaptive s3lcd presentation."""

import gc
import math
import time
import s3pad
import s3raycast
import tft_config
from . import sprites
from .player import axis
from . import vaultart as art
from . import vaultbuttons as buttons
from .vaultworld import HIT_TIME, FOES, KINDS, BOSSES, Run, SIZE, FLOORS, GOODS, Shop, JOBS, OFFERED, ACTIVE, PAID, latest, save

SAVE = "/vault-run"
INK, PANEL, STONE = 0x0863, 0x10e6, 0x3290
GOLD, ICE, MINT, RED = 0xff0a, 0xc73f, 0x5655, 0xfb29
DIRECTIONS = ("E", "SE", "S", "SW", "W", "NW", "N", "NE")


# First and past-last opaque rows of each 16x16 sprite, including warning art.
MOB_ROWS = {"Slime": (4, 14), "Bat": (4, 12), "Shade": (3, 16),
            "Warden": (2, 14), "Ash King": (2, 14)}


# Glyph code and tint for each one-bit Xbox prompt.
ICONS = {"A": (65, 0x7dc0), "B": (66, 0xea65), "X": (67, 0x04fd),
         "Y": (68, 0xfda0), "LB": (69, 0xffff), "RB": (70, 0xffff),
         "View": (71, 0xffff), "Menu": (72, 0xffff)}


class Layout:
    """Lay out menus in a centered column and the HUD across the full panel."""

    def __init__(self, display):
        """Measure a display after its driver has applied rotation.

        Args:
            display: Initialized display with width and height methods.
        """
        self.d = display
        self.w, self.h = display.width(), display.height()
        if self.w < 240 or self.h < 170:
            raise ValueError("Vault needs 240x170 or larger. Try landscape rotation.")
        if self.w >= 480 and self.h >= 440:
            self.font, self.keys = art, buttons
        else:
            from . import vaultsmall, vaultkeys
            self.font, self.keys = vaultsmall, vaultkeys
        self.cell = self.font.WIDTH
        self.width = min(self.w, max(self.cell * 30, min(self.h, self.cell * 40)))
        self.left = (self.w - self.width) // 2
        self.right = self.left + self.width
        self.tight = self.h < 220

    def y(self, units):
        """Convert vertical positions in the original 480-unit layout to pixels."""
        return units * self.h // 480

    def box(self, x, y, w, h, color):
        """Draw a panel rectangle using shared edges in layout units."""
        left = self.left + x * self.width // 480
        right = self.left + (x + w) * self.width // 480
        self.d.fill_rect(left, self.y(y), right - left, max(1, self.y(y+h)-self.y(y)), color)

    def label(self, x, y, text, fg, bg=INK, align=0):
        """Place a left, centered or right-aligned label at a layout anchor.

        Args:
            x: Horizontal anchor in layout units.
            y: Top position in layout units for the reference font.
            text: ASCII message.
            fg: Foreground color.
            bg: Background color.
            align: Zero for left, one for center or two for right.
        """
        px = self.left + x * self.width // 480 - align * len(text) * self.cell // 2
        self.d.text(self.font, text, px, self.y(y+8)-self.cell//2, fg, bg)

    def center(self, y, text, color=ICE, bg=INK):
        """Center a label in the menu column."""
        self.label(240, y, text, color, bg, 1)

    def prompt(self, y, text, color=ICE):
        """Center a controller prompt at the given layout position."""
        self.action(self.y(y+8), arrange(text, self.cell), color)

    def action(self, mid, layout, color):
        """Draw premeasured text and controller icons in native pixels."""
        width, runs = layout
        x = (self.w - width) // 2
        for icon, value, gap in runs:
            x += gap
            if icon:
                glyph, tint = ICONS[value]
                self.d.text(self.keys, glyph, x, mid-self.cell, tint, INK)
                x += 2*self.cell
            else:
                self.d.text(self.font, value, x, mid-self.cell//2, color, INK)
                x += len(value)*self.cell

    def heading(self, title, sub):
        """Clear the panel and draw a two-line header."""
        self.d.fill(INK)
        self.box(32, 25, 416, 2, STONE)
        self.center(40, title, GOLD)
        self.center(68, sub)
        self.box(32, 98, 416, 2, STONE)


def arrange(text, cell=16):
    """Measure controller prompts when the message changes.

    Args:
        text: Action text containing standalone Xbox control names.
        cell: Native text width in pixels.

    Returns:
        Pixel width and a sequence of icon or text runs with leading gaps.
    """
    runs = []
    for word in text.split():
        icon = word in ICONS
        if not icon and runs and not runs[-1][0]:
            _, label, gap = runs[-1]
            runs[-1] = (False, label + " " + word, gap)
        else:
            gap = (cell * 5 // 4 if icon else cell // 2) if runs else 0
            runs.append((icon, word, gap))
    width = sum(gap + cell * (2 if icon else len(word)) for icon, word, gap in runs)
    return width, runs


# Three-by-five map symbols for displays with fewer than eight pixels per cell.
MARKS = {"F": "74464", "C": "74447", "M": "57555", "S": "74617", "K": "55655",
         "!": "22202", ">": "42124", "+": "02720", "-": "00700"}


def atlas(ui, g):
    """Draw the entire explored floor with square cells and a facing marker.

    Args:
        ui: Active display layout.
        g: Current campaign.
    """
    d, w, h, cell = ui.d, ui.w, ui.h, ui.cell
    d.fill(INK)
    n = g.size
    side = w >= h + 17 * cell
    if side:
        step = (h - 6) // n
        left, top = 3, (h - n*step)//2
        x = left + n*step + cell
        for i, line in enumerate((FLOORS[g.floor], "North up", "F Foe", "C Cache", "> Gate", "M Mira", "S Smith")):
            d.text(ui.font, line, x, 8 + i*(h-4*cell)//7, GOLD if not i else ICE, INK)
        d.text(ui.keys, ICONS["B"][0], x, h-3*cell, ICONS["B"][1], INK)
        d.text(ui.font, "Back", x+3*cell, h-3*cell+cell//2, ICE, INK)
    else:
        margin = 3*cell if h >= 24*cell else 2*cell
        step = min((w-4)//n, (h-margin-4*cell)//n, 2*cell)
        left = (w-n*step)//2
        top = margin + (h-margin-4*cell-n*step)//2
        title = FLOORS[g.floor] + "  /  N up"
        d.text(ui.font, title, (w-len(title)*cell)//2, (margin-cell)//2, GOLD, INK)
        legend = "F foe  C cache  > gate"
        d.text(ui.font, legend, (w-len(legend)*cell)//2, h-4*cell, ICE, INK)
        ui.action(h-cell-2, arrange("B Back",cell), MINT)
    for i in range(n*n):
        if g.seen[i]:
            d.fill_rect(left+i%n*step, top+i//n*step, step-1, step-1,
                        STONE if g.grid[i] else PANEL)
    for o in g.items:
        if not g.seen[int(o.y)*n+int(o.x)]:
            continue
        mark, color = {"Gate": (">", MINT), "Spikes": ("!", RED),
                       "Mira": ("M", ICE), "Smith": ("S", ICE),
                       "Rune": ("K", GOLD), "Cache": ("C", GOLD),
                       "Empty": ("-", STONE)}.get(o.kind, ("F", RED) if o.hp else ("+", MINT))
        x, y = left+int(o.x)*step, top+int(o.y)*step
        if step >= cell:
            inset = (step-cell)//2
            d.text(ui.font, mark, x+inset, y+inset, color, PANEL)
        else:
            for row, bits in enumerate(MARKS[mark]):
                for col in range(3):
                    if int(bits) & (4 >> col):
                        d.fill_rect(x+(step-3)//2+col, y+(step-5)//2+row, 1, 1, color)
    p = g.player
    x, y = left+int(step*p.x), top+int(step*p.y)
    radius, tip = max(1, step//4), step//8
    d.fill_rect(x-radius, y-radius, 2*radius+1, 2*radius+1, GOLD)
    reach = radius*2+1
    d.fill_rect(x+int(math.cos(p.angle)*reach)-tip, y+int(math.sin(p.angle)*reach)-tip,
                2*tip+1, 2*tip+1, GOLD)


def quest_log(ui, g):
    """Show the main objective, Mira's current request and the expedition history.

    Args:
        ui: Display layout.
        g: Current run.
    """
    ui.heading("JOURNAL   /   QUEST LOG", "Depth %d   %s" % (g.floor + 1, FLOORS[g.floor]))
    ui.label(24, 117, "MAIN", GOLD, INK)
    ui.label(112, 117, g.main_goal(), ICE)
    name, goal, total, reward, _ = JOBS[g.floor]
    state = g.jobs[g.floor]
    count = g.progress()
    ui.box(16, 153, 448, 126, PANEL)
    ui.center(166, "MIRA   /   " + name, GOLD, PANEL)
    if state == OFFERED:
        line, detail = goal, "Talk to Mira to accept"
    elif state == PAID:
        line, detail = goal, "Complete   +%d gold paid" % reward
    else:
        line = g.next_step()
        detail = "%d/%d   Reward %d gold" % (count, total, reward)
    ui.center(202, line, ICE, PANEL)
    ui.center(240, detail, MINT, PANEL)
    for floor, (title, _, _, _, _) in enumerate(JOBS):
        if floor > g.floor:
            title, label = "Depth %d" % (floor + 1), "Locked"
        elif g.jobs[floor] == PAID:
            label = "Complete"
        elif floor < g.floor:
            label = "Missed"
        elif state == OFFERED:
            label = "Offered"
        else:
            label = "Return" if count == total else "Active"
        y = 300 + floor * 30
        ui.label(32, y, title, ICE, INK)
        ui.label(448, y, label,
               MINT if label in ("Complete", "Return") else GOLD if floor == g.floor else ICE, INK, 2)
    ui.box(24, 399, 432, 2, STONE)
    ui.prompt(429, "RB Equipment B Back", MINT)


def pack(ui, g):
    """Show equipment, supplies and adventure progress.

    Args:
        ui: Display layout.
        g: Active run.
    """
    ui.heading("FIELD JOURNAL", "Level %d    XP %d / %d" % (g.level, g.xp, 8 * g.level))
    ui.center(120, "Health %d/%d" % (g.hp, g.maximum))
    ui.center(150, "Gold %d    Tonics %d" % (g.gold, g.tonics), GOLD)
    ui.center(184 if ui.tight else 194, "%s   ATK %d" % (g.weapon, g.damage), MINT)
    ui.center(216 if ui.tight else 226, "%s   DEF %d" % (g.armor, g.defense), MINT)
    ui.center(244 if ui.tight else 268, "Gate key held" if g.key else "Find the gate key", GOLD)
    ui.prompt(282 if ui.tight else 312, "X Bag and sale prices")
    ui.prompt(331 if ui.tight else 355, "LB Guard RB Bolt")
    ui.prompt(380 if ui.tight else 395, "A Use X Attack Y Heal")
    ui.prompt(429 if ui.tight else 441, "LB Quest log B Back", MINT)


def trade_screen(ui, g, shop, bag=False):
    """Draw a scrollable price list with a preview of the selected transaction.

    Args:
        ui: Display layout.
        g: Current run.
        shop: Current list, selection and pending confirmation.
        bag: Show a read-only list from the field journal.
    """
    ui.d.fill(INK)
    ui.box(12, 12, 456, 56, PANEL)
    title = "BAG" if bag else ("SMITH / SELL" if shop.selling else "SMITH / BUY")
    ui.label(26, 32, title, ICE, PANEL)
    gold = "%d GOLD" % g.gold
    ui.label(450, 32, gold, GOLD, PANEL, 2)
    if shop.rows:
        pos = shop.selected
        first = max(0, min(pos - 2, len(shop.rows) - 5))
        label = "Sale value" if bag else "Sell one" if shop.selling else "Stock"
        ui.label(28, 84, label, ICE, INK)
        count = "%d / %d" % (pos + 1, len(shop.rows))
        ui.label(450, 84, count, ICE, INK, 2)
        for i in range(first, min(first + 5, len(shop.rows))):
            name = shop.rows[i]
            y = 113 + (i - first) * 37
            fg, bg = (INK, MINT) if i == pos else (ICE, PANEL)
            ui.box(20, y, 440, 33, bg)
            if i == pos:
                ui.label(26, y + 8, ">", fg, bg)
            if name in (g.weapon, g.armor):
                ui.label(43, y + 8, "*", fg, bg)
            qty = g.quantity(name)
            desc = name
            if shop.selling and qty > 1:
                desc += " x%d" % qty
            elif not shop.selling and name == "Tonic":
                desc = "Tonics x2"
            price = "%dg" % shop.price(name)
            if not shop.selling and qty and name != "Tonic":
                price = "Owned"
            ui.label(62, y + 8, desc, fg, bg)
            ui.label(445, y + 8, price, fg, bg, 2)

        name = shop.rows[pos]
        slot, bonus, _, _ = GOODS[name]
        price = shop.price(name)
        info = "Sell to the smith for gold"
        if slot == "heal":
            info = "Heal 6 HP   Carrying %d" % g.tonics
        elif slot in ("weapon", "armor"):
            stat = "Attack" if slot == "weapon" else "Defense"
            if bag:
                info = "%s +%d" % (stat, bonus)
                if name in (g.weapon, g.armor):
                    info += "   Equipped"
            else:
                _, new = g.best(slot, remove=name) if shop.selling else g.best(slot, add=name)
                current = g.damage if slot == "weapon" else g.defense
                after = new + (g.damage - g.power if slot == "weapon" else 0)
                info = "%s   %d -> %d" % (stat, current, after)
        ui.center(310, info)
        if shop.confirm:
            balance = g.gold + (price if shop.selling else -price)
            ui.center(345, "%s for %dg?   Left %dg" % (
                "Sell" if shop.selling else "Buy", price, balance), GOLD)
        else:
            ui.center(345, shop.message or "* Equipped", GOLD)
    else:
        ui.center(176, "Your bag is empty", ICE)
        ui.center(220, shop.message or "Collect monster parts", GOLD)
    ui.box(22, 377, 436, 2, STONE)
    if bag:
        ui.center(394, "Sale price per item")
        ui.prompt(436, "Up/Down B Equipment")
    elif shop.confirm:
        ui.prompt(420, "A Confirm B Cancel", MINT)
    else:
        ui.prompt(397, "LB Buy RB Sell")
        ui.prompt(446, "Up/Down A Trade B Back")
    ui.d.show()


def conversation(ui, talk, gold):
    """Draw the current speaker, wrapped speech and highlighted reply.

    Args:
        ui: Display layout.
        talk: Active conversation.
        gold: Current player balance after the last action.
    """
    ui.d.fill(INK)
    ui.box(12, 12, 456, 456, STONE)
    ui.box(15, 15, 450, 450, INK)
    ui.box(26, 26, 428, 64, PANEL)
    palette, pixels = sprites.ART[1 if talk.speaker == "Mira" else 0]
    zoom = max(1, min(ui.width, ui.h)//160)
    px = ui.left + 60*ui.width//480 - 8*zoom
    py = ui.y(58) - 8*zoom
    for i, value in enumerate(pixels):
        if value != "0":
            ui.d.fill_rect(px + i%16*zoom, py + i//16*zoom, zoom, zoom, palette[int(value,16)])
    ui.label(100, 50, talk.speaker, GOLD, PANEL)
    if talk.speaker == "Smith":
        balance = "%d GOLD" % gold
        ui.label(438, 38, balance, GOLD, PANEL, 2)
        ui.label(342, 62, "PAUSED", MINT, PANEL)
    else:
        ui.label(342, 50, "PAUSED", MINT, PANEL)

    line, y = "", 108
    columns = (ui.width - ui.width//6) // ui.cell
    for word in talk.text.split():
        if len(line) + len(word) + 1 > columns:
            ui.label(40, y, line, ICE, INK)
            line, y = "", y + 23
        line = line + " " + word if line else word
    ui.label(40, y, line, ICE, INK)
    ui.box(36, 213, 408, 2, STONE)
    ui.center(205, " YOUR REPLY ", GOLD)
    for i, label in enumerate(talk.choices):
        y = 236 + i * 42
        selected = i == talk.selected
        bg = MINT if selected else PANEL
        ui.box(36, y, 408, 36, bg)
        if selected:
            ui.label(50, y + 10, ">", INK, bg)
        ui.label(80, y + 10, label, INK if selected else ICE, bg)
    ui.prompt(429, "Up/Down  A Reply B Leave")
    ui.d.show()


def exit_prompt(ui, selected, paused):
    """Ask before leaving the campaign.

    Args:
        ui: Display layout.
        selected: Whether Exit is selected instead of Stay.
        paused: Whether a live expedition is paused.
    """
    ui.heading("EXIT GAME?", "Return to MicroPython")
    if paused:
        ui.center(144, "Unsaved progress will")
        ui.center(172, "be lost.", GOLD)
    ui.center(208, "Checkpoints are safe.")
    for i, label in enumerate(("Stay", "Exit game")):
        y = 264 + 54 * i
        fg, bg = (INK, MINT) if i == selected else (ICE, PANEL)
        ui.box(64, y, 352, 42, bg)
        ui.center(y + 13, label, fg, bg)
    ui.prompt(420, "Up/Down A Select B Back")
    ui.d.show()


def panel(ui, mode, g, saved, message):
    """Present a paused screen without advancing combat.

    Args:
        ui: Display layout.
        mode: Panel name.
        g: Current run.
        saved: Whether a valid checkpoint exists.
        message: Save status or controller prompt.
    """
    if mode == "map":
        atlas(ui, g)
    elif mode == "quests":
        quest_log(ui, g)
    elif mode == "pack":
        pack(ui, g)
    else:
        title = {"title": "THE SUNLESS VAULT", "pause": "REST AT THE FIRE",
                 "win": "THE VAULT IS OPEN", "dead": "YOUR TORCH FADES"}[mode]
        ui.heading(title, "DEPTH %d   /   %s" % (g.floor + 1, FLOORS[g.floor]))
        # Stone arch with a glowing keystone.
        for i in range(7):
            y = 158 - int(36 * math.sin(i * math.pi / 6))
            ui.box(158 + i * 24, y, 21, 23, GOLD if i == 3 else STONE)
        for i in range(3):
            for x in (158, 302):
                ui.box(x, 184 + 23 * i, 21, 20, STONE)
        ui.box(182, 245, 117, 5, MINT)
        ui.center(184 if ui.tight else 194, "%02d" % g.level, GOLD)
        ui.center(218, "LEVEL")
        start, gap = (254, 48) if ui.tight else (274, 41)
        if mode == "pause":
            ui.prompt(start, "A  Resume     Y  Save", MINT)
            ui.prompt(start + 1*gap, "X  Load" if saved else "No checkpoint")
        else:
            ui.prompt(start, "A  Continue" if saved else "A  Begin expedition", MINT)
            ui.prompt(start + 1*gap, "X  New expedition" if saved else "Three floors. One crown.")
        ui.prompt(start + 2*gap, message or "B Map View Journal", GOLD)
        ui.prompt(start + 3*gap, "LB Guard RB Bolt")
        ui.prompt(start + 4*gap, "Menu   Exit...", ICE)
    ui.d.show()


class Scene:
    """Keep framebuffer drawing and game simulation separate."""

    def __init__(self, display=None, scale=None):
        """Select a full-screen camera without stretching pixels.

        Args:
            display: Initialized display or None for offscreen 240x240 tests.
            scale: Optional integer pixel expansion of one or two.
        """
        self.ui = Layout(display) if display is not None else None
        w, h = (self.ui.w, self.ui.h) if self.ui else (480, 480)
        if scale is None:
            scale = 2 if w*h > 80000 and not (w%2 or h%2) else 1
        if scale not in (1, 2) or w%scale or h%scale:
            raise ValueError("Scale must be 1 or 2 and divide both display dimensions")
        self.scale = scale
        self.camera = s3raycast.Raycaster(w//scale, h//scale)
        self.camera.shading(6)
        self.look = getattr(self.camera, "look", None)
        self.bars = []
        self.offset = 0
        self.down = min((h // scale) // 2, w * .325 / scale)
        self.up = min(h * .24, w * .16) / scale
        art.load(self.camera)
        self.last_hint = self.layout = None

    def aim(self, pad, seconds):
        """Ease toward right-stick deflection and return to level on release.

        Args:
            pad: Connected Xbox controller.
            seconds: Frame duration in seconds.
        """
        if self.look is None:
            return
        y = axis(getattr(pad, "ry", 0), pad.dead_zone)
        target = y * (self.down if y > 0 else self.up)
        if target == self.offset:
            return
        self.offset += (target - self.offset) * min(1, max(0, seconds) * 14)
        if abs(target - self.offset) < .5:
            self.offset = target
        self.look(round(self.offset))

    def health_bars(self, d, g):
        """Project living enemies with the renderer's field of view and horizon.

        Args:
            d: Display holding the rendered scene.
            g: Current campaign, including live enemy HP.
        """
        w, h, cell = self.ui.w, self.ui.h, self.ui.cell
        p = g.player
        dx, dy = math.cos(p.angle), math.sin(p.angle)
        horizon = h * .5 - round(self.offset) * self.scale
        focal = w / (2 * .6494076)
        edge = cell // 8
        ceiling = 2 * cell + 2 * edge
        floor = h - 2 * cell - 4 * edge
        bars = self.bars
        bars.clear()
        for o in g.items:
            if not o.hp:
                continue
            rx, ry = o.x - p.x, o.y - p.y
            # Match the initial alert radius, even for enemies at the screen edge.
            if rx * rx + ry * ry >= 10:
                continue
            z = rx * dx + ry * dy
            if z < .01:
                continue
            unit = focal / z
            center = math.floor(w * .5 + (ry * dx - rx * dy) * unit)
            if not 0 <= center < w or z >= self.camera.depth(center // self.scale):
                continue
            height = unit * KINDS[o.kind][1]
            first, last = MOB_ROWS[o.kind]
            bottom = horizon + unit * .5
            top = int(bottom - height * (16 - first) / 16)
            feet = int(bottom - height * (16 - last) / 16)
            if top >= floor or feet <= 2 * cell:
                continue
            boss = o.kind in BOSSES
            width = max((4 if boss else 2) * cell,
                        min((9 if boss else 6) * cell, int(height * .72)))
            y = max(ceiling, top - 8 * edge)
            x = max(4 * edge, min(w - width - 4 * edge, center - width // 2))
            # Nearest first so a distant enemy cannot obscure a closer bar.
            i = len(bars)
            while i and bars[i-1][0] > z:
                i -= 1
            bars.insert(i, (z, x, y, width, o, feet))
        for i in range(len(bars)):
            _, x, y, width, o, _ = bars[i]
            for j in range(i):
                _, left, row, span, _, feet = bars[j]
                if x >= left + span + 2*edge or left >= x + width + 2*edge:
                    continue
                if abs(y - row) < 7*edge or (row < y < feet and left <= x + width//2 <= left + span):
                    break
            else:
                maximum = FOES[o.kind][0] + 2 * g.floor
                fill = max(1, min(width, width * o.hp // maximum))
                color = RED if 4*o.hp <= maximum else GOLD if 2*o.hp <= maximum else MINT
                d.fill_rect(x-edge, y-edge, width+2*edge, 5*edge, INK)
                d.fill_rect(x, y, width, 3*edge, STONE)
                d.fill_rect(x, y, fill, 3*edge, color)

    def damage_numbers(self, d, g):
        """Float damage up from the hit position, including after a kill.

        Args:
            d: Display containing the rendered frame.
            g: Run holding short-lived hit locations and their ages.
        """
        w, h, cell = self.ui.w, self.ui.h, self.ui.cell
        p = g.player
        dx, dy = math.cos(p.angle), math.sin(p.angle)
        horizon = h * .5 - round(self.offset) * self.scale
        focal = w / (2 * .6494076)
        rise = max(24, 3 * cell)
        for x, y, kind, label, age in g.hits:
            rx, ry = x - p.x, y - p.y
            z = rx * dx + ry * dy
            if z < .01:
                continue
            unit = focal / z
            center = math.floor(w * .5 + (ry * dx - rx * dy) * unit)
            if not 0 <= center < w or z >= self.camera.depth(center // self.scale):
                continue
            height = unit * KINDS[kind][1]
            first, last = MOB_ROWS[kind]
            bottom = horizon + unit * .5
            top = bottom - height * (16 - first) / 16
            if top >= h - 2*cell - 4 or bottom - height * (16 - last) / 16 <= 2*cell:
                continue
            # On close-ups leave enough room below the HUD for the full rise.
            t = age / HIT_TIME
            start = min(h - 2*cell - 24, max(2*cell + rise + 2, int(top) + 2))
            py = start - int(rise * t * (1.4 - .4*t))
            px = min(w - art.WIDTH*len(label) - 2, max(2, center + cell + int(8*t)))
            alpha = min(255, int(1020 * (1-t)))
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                d.text(art, label, px+ox, py+oy, INK, -1, alpha)
            d.text(art, label, px, py, GOLD, -1, alpha)

    def draw(self, d, g):
        """Render a frame without presenting it.

        Args:
            d: Initialized s3lcd display.
            g: Current run.
        """
        c = self.camera
        if g.map_changed:
            c.map(g.grid, g.size, g.size)
            art.walls(c, g.floor)
            g.map_changed = False
            gc.collect()
        if g.dirty:
            c.sprites(g.sprites)
            g.dirty = False
        p = g.player
        if self.ui is None:
            self.ui = Layout(d)
        c.render(d, p.x, p.y, p.angle, self.scale)
        self.health_bars(d, g)
        if g.hits:
            self.damage_numbers(d, g)
        ui = self.ui
        w, h, cell = ui.w, ui.h, ui.cell
        face = DIRECTIONS[int(p.angle * 1.27324 + .5) % 8]
        d.text(ui.font, "D%d" % (g.floor+1), cell//2, cell//2, GOLD, INK)
        bar = min(12*cell, w-22*cell)
        d.fill_rect(3*cell, 0, bar+cell, 2*cell, INK)
        for y, n, total, color in ((cell//4, g.hp, g.maximum, RED),
                                   (cell, g.energy, 100, MINT)):
            d.fill_rect(3*cell+cell//2, y, bar, cell//2, STONE)
            amount = int(bar * n / total)
            if amount:
                d.fill_rect(3*cell+cell//2, y, amount, cell//2, color)
        x = 4*cell + bar + cell//2
        d.text(ui.keys, ICONS["Y"][0], x, 0, ICONS["Y"][1], INK)
        d.text(ui.font, "%d  L%d  %s" % (g.tonics, g.level, face),
               x+2*cell+cell//2, cell//2, ICE, INK)
        if g.key:
            d.text(ui.font, "K", w-2*cell, cell//2, GOLD, INK)
        border = cell//8
        foot = h-2*cell-4*border
        d.fill_rect(0, foot, w, border, GOLD)
        d.fill_rect(0, foot+border, w, h-foot-border, INK)
        hint = g.hint()
        if hint != self.last_hint:
            self.last_hint = hint
            self.layout = arrange(hint, cell)
        ui.action(h-cell-border, self.layout, RED if "!" in hint else MINT if g.counter else GOLD)
        color = MINT if g.shield else GOLD if g.cool > 0 else ICE
        cx, cy = w//2, h//2
        arm = max(3, cell//3)
        d.fill_rect(cx-arm, cy-border//2, arm*2, border, color)
        d.fill_rect(cx-border//2, cy-arm, border, arm*2, color)
        if g.flash > 0:
            for x in (0, w-3*border):
                d.fill_rect(x, 2*cell, 3*border, foot-2*cell, RED)
        if g.shield:
            for x in (cx-cell-2*border, cx+cell):
                d.fill_rect(x, cy-cell, 2*border, 2*cell, MINT)
        elif g.cool > .12:
            # Keep the swing square and above the action strip at any aspect.
            unit = min(w, h)
            shift = min(int(unit * g.cool / 2), unit//6)
            for i in range(10):
                d.fill_rect(cx+shift+(27+i*7)*unit//480, foot-(118-i*11)*unit//480,
                            unit//40, unit//36, ICE)
            d.fill_rect(cx+shift+75*unit//480, foot-unit//80, 42*unit//480, unit//80, GOLD)


def configure(buffered, rotation):
    """Use the local board driver and apply tuned RGB timings only on Guition.

    Args:
        buffered: Enable internal scanout buffers on the Guition.
        rotation: Optional native display rotation index.

    Returns:
        Uninitialized s3lcd display.
    """
    if getattr(tft_config, "BOARD", "") != "esp32-4848s040c_i":
        if rotation is None:
            rotation = getattr(tft_config, "WIDE", 0)
        return tft_config.config(rotation=rotation)
    if rotation:
        raise ValueError("Guition zero-copy mode requires rotation 0")
    if hasattr(s3raycast.Raycaster, "transfers"):
        clock = 7_200_000 if buffered else 9_000_000
    else:
        clock = 4_950_000 if buffered else 5_400_000
    return tft_config.config(zero_copy=True, double_buffer=True, freq=clock,
                             bounce_buffer_lines=6 if buffered else 0)


class ControllerRecovery:
    """Allow a deliberate fresh pairing without erasing the saved controller."""

    def __init__(self, pair_pin=None):
        """Choose an active-low button without taking over the RGB bus.

        Args:
            pair_pin: Optional GPIO number for a board-specific pairing switch.
        """
        board = getattr(tft_config, "BOARD", "")
        button = {"t-embed": (0, "wheel"), "t-display-s3": (14, "right button")}.get(board)
        if pair_pin is not None:
            if board == "esp32-4848s040c_i" and pair_pin == 0:
                raise ValueError("GPIO 0 drives Guition RGB data")
            button = (pair_pin, "GPIO %d" % pair_pin)
        self.pin = None
        self.touch = None
        if board == "esp32-4848s040c_i" and button is None:
            try:
                from tft_touch import Touch
                self.touch = Touch()
            except (ImportError, OSError):
                # Retain the USB pairing instructions without a working GT911.
                pass
        if button:
            from machine import Pin
            self.pin = Pin(button[0], Pin.IN, Pin.PULL_UP)
            self.label = button[1]
        self.reset()

    def reset(self):
        """End a recovery request once the controller connects."""
        self.down = None
        self.latched = False
        self.retries = 0
        self.tap_box = None
        self.touch_down = True  # Wait for release after entering recovery.

    def start(self, pad):
        """Request up to three fresh scans, retaining the old bond on failure."""
        self.retries = 2
        pad.pair()

    def update(self, pad, now):
        """Handle one disconnected poll and report whether a scan was requested.

        Args:
            pad: Gamepad after polling.
            now: Current millisecond tick.

        Returns:
            True when the next poll should refresh the connection screen.
        """
        if pad.state == "neutral":
            self.reset()
            return False
        if pad.state == "failed":
            self.retries = 0
        if pad.state == "retry" and self.retries:
            self.retries -= 1
            pad.pair()
            return True
        if self.tap_box is not None:
            try:
                point = self.touch.read()
            except OSError:
                self.touch = self.tap_box = None
                return True
            fresh = point is not None and not self.touch_down
            self.touch_down = point is not None
            if fresh:
                x, y = point
                left, top, right, bottom = self.tap_box
                if left <= x < right and top <= y < bottom:
                    self.tap_box = None
                    print("Xbox Tap to Pair")
                    self.start(pad)
                    return True
            return False
        if self.pin is None or self.pin.value():
            self.down = None
            self.latched = False
        elif self.down is None:
            self.down = now
        elif not self.latched and time.ticks_diff(now, self.down) >= 1000:
            self.latched = True
            self.start(pad)
            return True
        return False

    def show(self, ui, state, error):
        """Show the next physical action while the game is suspended."""
        self.tap_box = None
        title = {"neutral": "CONNECTED", "pairing": "PAIRING",
                 "failed": "CONNECTION FAILED", "retry": "RETRYING"}
        ui.heading("XBOX CONTROLLER", title.get(state, "CONNECTING"))
        if state == "neutral":
            lines = ("Move a stick, then release", "all buttons and sticks.", "", "")
        elif state == "pairing":
            lines = ("Hold Pair on the Xbox pad", "until the logo blinks fast.",
                     "Keep the pad nearby.", "Scanning or connecting...")
        else:
            note = "Switched devices?"
            if error == "Multiple GamePads":
                note = "Pair only one pad at a time."
            action = ("Hold %s for 1 sec" % self.label if self.pin is not None
                      else "Restart with force_pair=True")
            lines = ("Turn on your Xbox pad." if state != "failed" else
                     str(error or "Pairing failed")[:28], note, action, "to pair again.")
            if self.touch is not None:
                lines = lines[:2]
                self.tap_box = (ui.left + ui.width // 8, ui.y(272),
                                ui.left + 7 * ui.width // 8, ui.y(368))
                ui.box(60, 272, 360, 96, GOLD)
                ui.box(64, 276, 352, 88, PANEL)
                ui.center(312, "Tap to Pair", GOLD, PANEL)
        for i, line in enumerate(lines):
            if line:
                ui.center(145 + i*69, line, MINT if i == 2 else ICE)
        ui.center(424, "Game paused", GOLD)
        ui.d.show()


class _EndPlay(Exception):
    """Return to the UI after the driver drains the last submitted frame."""


def main(timeout_ms=0, seed=None, *, buffered=True, display=None, rotation=None, scale=None,
         force_pair=False, pair_pin=None):
    """Start the campaign and own the display and BLE until exit.

    Args:
        timeout_ms: Optional time limit for hardware tests.
        seed: Optional repeatable seed for the first new game.
        buffered: Stage scanout in internal RAM to prevent sideways drift.
        display: Optional uninitialized s3lcd display owned for this call.
        rotation: Optional board driver rotation when creating the display.
        scale: Override automatic 1x or 2x pixel expansion.
        force_pair: Request fresh Xbox pairing at startup.
        pair_pin: Optional active-low GPIO for pairing while disconnected.
    """
    _, checkpoint = latest(SAVE)
    g = Run(time.ticks_ms() if seed is None else seed)
    d = display if display is not None else configure(buffered, rotation)
    pipeline = None
    i80 = getattr(tft_config, "BOARD", "") == "t-display-s3"
    if display is None and (getattr(tft_config, "ASYNC_SPI", False) or i80):
        pipeline = getattr(d, "pipeline", None)
    d.init()
    mode, redraw, message = "title", True, ""
    asking_exit = False
    try:
        # I80 gameplay already overlaps rendering and transfer. Save 10 KiB
        # of internal DMA memory without changing the two full framebuffers.
        if display is None and i80 and hasattr(d, "dma_buffers"):
            d.dma_buffers(1)
        scene = Scene(d, scale)
        ui = scene.ui
        with s3pad.Gamepad() as pad:
            recovery = ControllerRecovery(pair_pin)
            if force_pair:
                recovery.start(pad)
            start = last = time.ticks_ms()
            state = None
            pending = False

            def play_frame():
                """Consume one input sample and redraw gameplay without calling show."""
                nonlocal first, pending, ready, last, dt, mode, redraw
                if not first:
                    if timeout_ms and time.ticks_diff(time.ticks_ms(), start) >= timeout_ms:
                        raise _EndPlay
                    ready = pad.poll()
                    if not ready or pad.state != state:
                        # Leave this exact sample for the outer recovery logic.
                        pending = True
                        raise _EndPlay
                    tick = time.ticks_ms()
                    dt = time.ticks_diff(tick, last) / 1000
                    last = tick
                first = False
                if press(s3pad.MENU | s3pad.VIEW | s3pad.B):
                    mode = "pause" if press(s3pad.MENU) else "quests" if press(s3pad.VIEW) else "map"
                    redraw = True
                    raise _EndPlay
                scene.aim(pad, dt)
                use = press(s3pad.A)
                if not use:
                    g.player.control(pad, dt)
                g.tick(dt, use, press(s3pad.X),
                       press(s3pad.Y), press(s3pad.RB), pad.held(s3pad.LB))
                if g.dialogue:
                    mode, redraw = "talk", False
                    raise _EndPlay
                if not g.hp or g.won:
                    mode, redraw = ("win" if g.won else "dead"), True
                    raise _EndPlay
                scene.draw(d, g)

            while not timeout_ms or time.ticks_diff(time.ticks_ms(), start) < timeout_ms:
                if not pending:
                    ready = pad.poll()
                pending = False
                now = time.ticks_ms()
                dt = time.ticks_diff(now, last) / 1000
                last = now
                if pad.state != state:
                    state, dt, redraw = pad.state, 0, True
                    print("Xbox", state, pad.error or "")
                    if not ready:
                        asking_exit = False
                        if mode == "play":
                            mode = "pause"
                        recovery.show(ui, state, pad.error)
                    else:
                        recovery.reset()
                if not ready:
                    if recovery.update(pad, now):
                        state = None
                    time.sleep_ms(15)
                    continue
                press = pad.pressed
                if getattr(pad, "interrupted", False) and mode == "play":
                    mode, redraw = "pause", True
                if getattr(pad, "close_requested", False):
                    if mode == "play":
                        mode = "pause"
                    asking_exit, exit_selected, redraw = True, False, True
                    exit_prompt(ui, exit_selected, mode == "pause")
                    continue
                if asking_exit:
                    if press(s3pad.B | s3pad.MENU):
                        asking_exit = False
                    elif press(s3pad.A):
                        if exit_selected:
                            break
                        asking_exit = False
                    elif press(s3pad.UP | s3pad.DOWN):
                        exit_selected = not exit_selected
                        redraw = True
                    if asking_exit and redraw:
                        exit_prompt(ui, exit_selected, mode == "pause")
                        redraw = False
                    elif not asking_exit:
                        redraw = True
                    time.sleep_ms(12)
                    continue
                if mode == "talk":
                    talk = g.dialogue
                    if talk.shop:
                        shop = talk.shop
                        if press(s3pad.B):
                            if shop.confirm:
                                shop.confirm = False
                            else:
                                talk.shop = None
                            redraw = True
                        elif press(s3pad.A):
                            shop.choose(g)
                            redraw = True
                        elif not shop.confirm and press(s3pad.LB | s3pad.RB):
                            talk.shop = Shop(g, bool(press(s3pad.RB)))
                            redraw = True
                        elif press(s3pad.UP | s3pad.DOWN):
                            shop.move(-1 if press(s3pad.UP) else 1)
                            redraw = True
                    elif press(s3pad.B):
                        g.dialogue = None
                    elif press(s3pad.A):
                        talk.choose(g)
                        redraw = True
                    elif press(s3pad.UP | s3pad.DOWN):
                        step = -1 if press(s3pad.UP) else 1
                        talk.selected = (talk.selected + step) % len(talk.choices)
                        redraw = True
                    if g.dialogue is None:
                        mode = "play"
                        last = time.ticks_ms()
                    elif redraw:
                        if talk.shop:
                            trade_screen(ui, g, talk.shop)
                        else:
                            conversation(ui, talk, g.gold)
                        redraw = False
                    time.sleep_ms(12)
                    continue
                if mode == "bag":
                    if press(s3pad.B | s3pad.X | s3pad.VIEW | s3pad.MENU):
                        mode, redraw = "pack", True
                    elif press(s3pad.UP | s3pad.DOWN):
                        bag.move(-1 if press(s3pad.UP) else 1)
                        redraw = True
                    if mode == "bag" and redraw:
                        trade_screen(ui, g, bag, True)
                        redraw = False
                    time.sleep_ms(12)
                    continue
                if mode != "play":
                    if redraw:
                        shown = checkpoint if mode == "title" and checkpoint else g
                        panel(ui, mode, shown, checkpoint is not None, message)
                        redraw = False
                    if mode in ("map", "pack", "quests"):
                        if press(s3pad.B | s3pad.VIEW | s3pad.MENU):
                            mode = "play"
                        elif mode == "pack" and press(s3pad.X):
                            bag = Shop(g, True)
                            mode, redraw = "bag", True
                        elif mode != "map" and press(s3pad.LB | s3pad.RB):
                            mode = "pack" if mode == "quests" else "quests"
                            redraw = True
                    elif press(s3pad.MENU):
                        asking_exit, exit_selected = True, False
                        exit_prompt(ui, exit_selected, mode == "pause")
                    elif mode == "pause":
                        if press(s3pad.A | s3pad.B):
                            mode = "play"
                        elif press(s3pad.Y):
                            try:
                                previous, _ = latest(SAVE)
                                save(g, SAVE)
                                written, checkpoint = latest(SAVE)
                                message = "Checkpoint saved" if written > previous else "Save failed"
                            except OSError:
                                message = "Save failed"
                            redraw = True
                        elif press(s3pad.X) and checkpoint:
                            g = Run.restore(checkpoint.snapshot())
                            mode = "play"
                    elif press(s3pad.A | s3pad.X):
                        if press(s3pad.A) and checkpoint:
                            g = Run.restore(checkpoint.snapshot())
                        elif mode != "title":
                            g = Run(now)
                        mode = "play"
                    if mode == "play":
                        last = time.ticks_ms()
                        message = ""
                    time.sleep_ms(12)
                    continue
                first = True
                try:
                    if pipeline is None:
                        play_frame()
                        d.show()
                    else:
                        # Full redraws only. A transition stops the batch immediately.
                        try:
                            pipeline(play_frame, 120)
                        except ValueError:
                            # SPI-only builds expose pipeline but reject I80 before
                            # the first callback. Preserve the pending input sample.
                            if not (i80 and first):
                                raise
                            pipeline = None
                            play_frame()
                            d.show()
                except _EndPlay:
                    if mode == "talk":
                        conversation(ui, g.dialogue, g.gold)
    finally:
        d.deinit()
