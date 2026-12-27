"""The Sunless Vault. Seeded rooms, encounters and persistent campaign rules."""

import json
import math
from .player import Player

SIZE = 23
FLOORS = ("Copper Cells", "Glass Catacombs", "Ember Court")
# Sprite slot, height, solid radius, interaction hint.
KINDS = {
    "Mira": (11, .9, .22, "A  Speak to Mira"),
    "Smith": (10, .9, .24, "A  Talk to the smith"),
    "Tonic": (13, .46, 0, "A  Take tonic"),
    "Rune": (17, .46, 0, "A  Claim gate key"),
    "Cache": (14, .62, .23, "A  Equip treasure"),
    "Empty": (15, .58, .23, "Empty cache"),
    "Spikes": (16, .42, 0, "A  Disarm spikes"),
    "Gate": (19, 1, .25, "A  Use gate"),
    "Slime": (12, .6, .2, ""),
    "Bat": (20, .85, .2, ""),
    "Shade": (21, .9, .2, ""),
    "Warden": (22, .96, .2, ""),
    "Ash King": (23, 1, .2, ""),
}
# Base HP, speed, attack damage, warning duration, gold/XP.
FOES = {"Slime": (4, .72, 2, .8, 2), "Bat": (3, 1.4, 2, .48, 2),
        "Shade": (8, 1, 3, 1.05, 3), "Warden": (18, .9, 5, .8, 5),
        "Ash King": (42, 1.1, 7, .75, 10)}
BOSSES = ("Warden", "Ash King")
HIT_TIME = .72
SWING_COST = 25
BLOCK_COST = 15
ARMORY = ("Iron edge", "Scale mail", "Sun blade")


# Name -> (slot, bonus, buy price, sell price). Tonic purchases are pairs.
# Cache equipment enters the shop only after the player has found it.
GOODS = {
    "Tonic": ("heal", 6, 4, 1),
    "Steel sword": ("weapon", 2, 8, 4),
    "War axe": ("weapon", 4, 22, 11),
    "Leather vest": ("armor", 1, 6, 3),
    "Plate armor": ("armor", 2, 18, 9),
    "Iron edge": ("weapon", 1, 6, 3),
    "Scale mail": ("armor", 1, 8, 4),
    "Sun blade": ("weapon", 3, 16, 8),
    "Slime gel": ("loot", 0, 0, 1),
    "Bat fang": ("loot", 0, 0, 2),
    "Shade dust": ("loot", 0, 0, 3),
}
# MicroPython dictionaries do not guarantee insertion order.
STOCK = ("Tonic", "Steel sword", "War axe", "Leather vest", "Plate armor") + ARMORY + (
    "Slime gel", "Bat fang", "Shade dust")
DROPS = {"Slime": "Slime gel", "Bat": "Bat fang", "Shade": "Shade dust"}


class Shop:
    """A paused buy or sell screen with explicit trade confirmation."""

    def __init__(self, game, selling=False):
        """Open a list of prices for this run.

        Args:
            game: Active campaign.
            selling: Whether to list the player's items first.
        """
        self.selling = selling
        self.selected = 0
        self.refresh(game)

    def refresh(self, game):
        """Rebuild available rows and cancel any outstanding quote.

        Args:
            game: Active campaign.
        """
        self.rows = []
        for name in STOCK:
            if self.selling:
                if game.quantity(name):
                    self.rows.append(name)
            elif GOODS[name][2] and (name not in ARMORY or game.gear & (1 << ARMORY.index(name))):
                self.rows.append(name)
        self.selected = max(0, min(self.selected, len(self.rows) - 1))
        self.confirm = False
        self.message = ""

    def move(self, step):
        """Change the highlighted row unless a quote is pending.

        Args:
            step: Signed row offset.
        """
        if self.rows and not self.confirm:
            self.selected = (self.selected + step) % len(self.rows)
            self.message = ""

    def price(self, name):
        """Look up a price in this trading direction.

        Args:
            name: Item name.

        Returns:
            Positive gold price.
        """
        return GOODS[name][3 if self.selling else 2]

    def choose(self, game):
        """Quote a trade first and apply it on the next confirm press.

        Args:
            game: Active campaign.
        """
        if not self.rows:
            return
        name = self.rows[self.selected]
        count = game.quantity(name)
        price = self.price(name)
        slot = GOODS[name][0]
        if self.selling and not count:
            self.refresh(game)
            return
        if not self.selling:
            if count and slot != "heal":
                self.message = "Already owned"
                return
            if game.gold < price:
                self.message = "Need %d more gold" % (price - game.gold)
                return
        if not self.confirm:
            self.confirm = True
            return
        game.gold += price if self.selling else -price
        if slot == "heal":
            game.tonics += -1 if self.selling else 2
        elif self.selling and count == 1:
            del game.bag[name]
        else:
            game.bag[name] = count - 1 if self.selling else 1
        game.equip()
        self.refresh(game)
        self.message = ("Sold " if self.selling else "Bought ") + (
            "2 tonics" if name == "Tonic" and not self.selling else name)


# One optional job per floor. Progress comes from existing world state so
# objectives met before accepting a job count, including in older checkpoints.
JOBS = (
    ("Lost Steel", "Find the Iron edge cache", 1, 4,
     "I hid a blade in a cache. Find the Iron edge and return for 4 gold."),
    ("Quiet Wings", "Defeat the Bat and Shade", 2, 6,
     "A Bat and a Shade haunt these halls. Defeat both and I'll pay 6 gold."),
    ("Safe Passage", "Clear three spike traps", 3, 8,
     "Three spike traps block our escape. Clear all three for 8 gold."),
)
OFFERED, ACTIVE, PAID = range(3)


def legacy_layout(seed, floor):
    """Carve nine rooms linked by a spanning tree with extra shortcuts.

    Args:
        seed: Integer identifying a run.
        floor: Zero-based dungeon depth.

    Returns:
        A byte grid and a shuffled sequence of encounter room indices.
    """
    state = (seed + 1009 * floor) % 65536

    def pick(limit):
        """Draw a repeatable bounded integer.

        Args:
            limit: Exclusive upper bound.

        Returns:
            An integer in the requested range.
        """
        nonlocal state
        state = (25173 * state + 13849) & 65535
        return state * limit >> 16

    grid = bytearray(13 * 13)
    for y in range(13):
        for x in range(13):
            if not x % 4 or not y % 4:
                grid[y * 13 + x] = 1 + (pick(5) == 0)
    # Each non-start room connects to a predecessor with a lower index.
    for room in range(1, 9):
        col, row = room % 3, room // 3
        west = col and (not row or pick(2))
        if west or (col and not pick(3)):
            grid[(4 * row + 1 + pick(3)) * 13 + 4 * col] = 0
        if not west or (row and not pick(3)):
            grid[4 * row * 13 + 4 * col + 1 + pick(3)] = 0
    rooms = list(range(1, 8))
    for i in range(6, 0, -1):
        j = pick(i + 1)
        rooms[i], rooms[j] = rooms[j], rooms[i]
    return bytes(grid), rooms


def layout(seed, floor, size=SIZE):
    """Generate a connected cave or reconstruct a pre-cave checkpoint.

    Args:
        seed: Expedition seed.
        floor: Zero-based depth.
        size: Width recorded by the exploration mask.

    Returns:
        Row-major wall IDs and seven shuffled encounter centers.
    """
    if size == 13:
        grid, rooms = legacy_layout(seed, floor)
        return grid, [(i % 3 * 4 + 2, i // 3 * 4 + 2) for i in rooms]
    state = (seed + 1009 * floor) & 65535

    def pick(limit):
        """Return a deterministic integer below the supplied limit."""
        nonlocal state
        state = (25173 * state + 13849) & 65535
        return state * limit >> 16

    grid = bytearray(b"\x01" * (size * size))

    def dig(x, y):
        """Open an interior cell while preserving the rock perimeter."""
        if 0 < x < size - 1 and 0 < y < size - 1:
            grid[y * size + x] = 0

    def tunnel(x, y, tx, ty):
        """Cut a four-connected path, broadening a few sections."""
        while (x, y) != (tx, ty):
            if pick(abs(tx - x) + abs(ty - y)) < abs(tx - x):
                x += 1 if tx > x else -1
            else:
                y += 1 if ty > y else -1
            dig(x, y)
            if not pick(3):
                dig(x + pick(3) - 1, y)
                dig(x, y + pick(3) - 1)

    centers = [(3, 3)]
    for i in range(1, 8):
        centers.append((2 + 8 * (i % 3) + pick(3), 2 + 8 * (i // 3) + pick(3)))
    centers.append((size - 4, size - 4))
    for i, (x, y) in enumerate(centers):
        # Keep encounter positions clear, then grow overlapping lobes.
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                dig(x + dx, y + dy)
        for _ in range(4 + pick(4)):
            u, v = x + pick(3) - 1, y + pick(3) - 1
            for _ in range(2 + pick(3)):
                if pick(2):
                    u += 1 if pick(2) else -1
                else:
                    v += 1 if pick(2) else -1
                u = min(size - 2, max(1, u))
                v = min(size - 2, max(1, v))
                dig(u, v)
                dig(u + 1, v)
                dig(u, v + 1)
        # Each cavern connects north or west. Extra links allow return routes.
        west = i % 3 and (i < 3 or pick(2))
        for step in (1, 3):
            if step == 1:
                if not i % 3 or (not west and pick(2)):
                    continue
            elif i < 3 or (west and pick(2)):
                continue
            a, b = centers[i - step]
            mx = min(size - 2, max(1, (a + x) // 2 + pick(5) - 2))
            my = min(size - 2, max(1, (b + y) // 2 + pick(5) - 2))
            tunnel(x, y, mx, my)
            tunnel(mx, my, a, b)

    # Keep the entrance and gate approachable even at the map edge.
    for y in range(1, 4):
        for x in range(1, 4):
            dig(x, y)
            dig(size - 1 - x, size - 1 - y)
    # Broad patches of related stone with occasional contrasting seams.
    for i in range(len(grid)):
        if grid[i]:
            x, y = i % size, i // size
            if x and grid[i - 1] and not pick(3):
                grid[i] = grid[i - 1]
            elif y and grid[i - size] and not pick(3):
                grid[i] = grid[i - size]
            else:
                grid[i] = 1 + pick(4 if pick(4) else 8)
    rooms = centers[1:8]
    for i in range(6, 0, -1):
        j = pick(i + 1)
        rooms[i], rooms[j] = rooms[j], rooms[i]
    return bytes(grid), rooms


class Entity:
    """One object or enemy on the active floor."""

    def __init__(self, kind, x, y, floor=0):
        """Place an entity.

        Args:
            kind: Key in KINDS.
            x: Column coordinate.
            y: Row coordinate.
            floor: Zero-based enemy difficulty.
        """
        self.kind, self.x, self.y = kind, x, y
        self.hp = FOES[kind][0] + 2 * floor if kind in FOES else 0
        self.alert = self.warning = False
        self.alternate = self.follow = False
        self.mark_x, self.mark_y = x, y
        self.timer = 0


class Dialogue:
    """A paused conversation with selectable questions and persistent answers."""

    def __init__(self, game, speaker):
        """Prepare the greeting and choices for the current quest stage.

        Args:
            game: Active run.
            speaker: Mira or the smith.
        """
        self.speaker = speaker
        self.shop = None
        self.selected = 0
        if speaker == "Smith":
            self.choices = ("Buy goods", "Sell items", "How does gear work?", "Goodbye.")
            self.text = "Blades, armor and tonics for sale. I buy spare gear and monster parts."
            return
        self.mira(game)

    def mira(self, game):
        """Update Mira's offer and available answers from live quest progress.

        Args:
            game: Current campaign.
        """
        floor = game.floor
        name, goal, total, reward, offer = JOBS[floor]
        state = game.jobs[floor]
        count = game.progress()
        if state == PAID:
            action = "What next?"
            self.text = "Thank you for helping me. Your reward is paid."
        elif state == OFFERED:
            action = "Accept quest"
            self.text = offer
        elif count == total:
            action = "Claim %d gold" % reward
            self.text = "You finished %s! Your %d gold is ready." % (name, reward)
        else:
            action = "Quest progress"
            self.text = "%s. %d of %d done. Return for %d gold." % (goal, count, total, reward)
        self.choices = (action, "How do I get out?", "How do I survive?", "Goodbye.")

    def choose(self, game):
        """Answer the highlighted question or finish the exchange.

        Args:
            game: Active run, including the inventory used for trading.
        """
        if self.selected == len(self.choices) - 1:
            game.dialogue = None
        elif self.speaker == "Mira":
            floor = game.floor
            _, goal, total, reward, _ = JOBS[floor]
            if self.selected == 1 or (self.selected == 0 and game.jobs[floor] == PAID):
                self.text = game.main_goal() + ". The gate is in the southeast room."
            elif self.selected == 2:
                self.text = ("Move out of fire. Below half health the King swings twice. Guard both."
                             if floor == 2 else
                             "Block just before impact. Release LB and tap X for a free counter.")
            elif game.jobs[floor] == OFFERED:
                game.jobs[floor] = ACTIVE
                self.mira(game)
                if game.progress() < total:
                    self.text = "Accepted! %s. Return to me before leaving." % goal
            elif game.progress() == total:
                game.gold += reward
                game.jobs[floor] = PAID
                self.mira(game)
                self.text = "You earned %d gold! You now have %d gold." % (reward, game.gold)
            else:
                self.text = game.next_step() + ". Check the quest log in your journal."
        elif self.selected == 2:
            self.text = "Your best weapon and armor equip automatically. Check the stats before selling."
        else:
            self.shop = Shop(game, self.selected == 1)


class Run:
    """One expedition. Combat pauses whenever tick is not called."""

    def __init__(self, seed):
        """Start a campaign.

        Args:
            seed: Integer used to reconstruct all three maps.
        """
        self.seed = seed & 65535
        self.hp, self.tonics, self.gold, self.xp = 14, 2, 0, 0
        # Collection history survives a sale. Only the bag grants stat bonuses.
        self.gear = 0
        self.bag = {}
        self.equip()
        self.jobs = [OFFERED, OFFERED, OFFERED]
        self.won = False
        self.enter(0)

    def quantity(self, name):
        """Count stock, including the existing quick-use tonic supply.

        Args:
            name: Item name.

        Returns:
            Number carried.
        """
        return self.tonics if name == "Tonic" else self.bag.get(name, 0)

    def best(self, slot, add=None, remove=None):
        """Find the strongest gear in a slot, optionally previewing a trade.

        Args:
            slot: Weapon or armor slot.
            add: Prospective purchase.
            remove: Prospective sale.

        Returns:
            The equipped name and its bonus.
        """
        result = ("Old sword" if slot == "weapon" else "Cloth", 0)
        for name in STOCK:
            kind, bonus, _, _ = GOODS[name]
            if kind == slot and bonus > result[1] and name != remove:
                if name == add or self.bag.get(name):
                    result = name, bonus
        return result

    def equip(self):
        """Refresh the equipment used for attacks and damage reduction."""
        self.weapon, self.power = self.best("weapon")
        self.armor, self.defense = self.best("armor")

    def progress(self):
        """Count completed objectives for the current floor."""
        if self.floor == 0:
            return self.gear & 1
        if self.floor == 1:
            return 2 - sum(1 for o in self.items if o.kind in ("Bat", "Shade"))
        return 3 - sum(1 for o in self.items if o.kind == "Spikes")

    def main_goal(self):
        """Describe the next step for the one-way campaign gate."""
        if self.key:
            return "Use the southeast gate"
        if any(o.kind == "Rune" for o in self.items):
            return "Pick up the fallen key"
        return "Defeat the Ash King" if self.floor == 2 else "Defeat the Warden"

    def next_step(self):
        """Describe Mira's next objective, including partially completed hunts."""
        if self.progress() == JOBS[self.floor][2]:
            return "Return to Mira for gold"
        if self.floor == 1 and self.progress() == 1:
            return "Defeat the Bat" if any(o.kind == "Bat" for o in self.items) else "Defeat the Shade"
        return JOBS[self.floor][1]

    def quest_update(self):
        """Announce progress only for an accepted quest."""
        if self.jobs[self.floor] == ACTIVE:
            name, _, total, _, _ = JOBS[self.floor]
            count = self.progress()
            self.say("Return to Mira for gold" if count == total else
                     "%s   %d/%d" % (name, count, total))

    @property
    def level(self):
        """Return the current level, gaining one level per eight XP."""
        return 1 + self.xp // 8

    @property
    def maximum(self):
        """Return the current maximum health."""
        return 12 + 2 * self.level

    @property
    def damage(self):
        """Return sword damage after equipment and level bonuses."""
        return 2 + (self.level - 1) // 2 + self.power

    def enter(self, floor, size=SIZE):
        """Build the next floor and reset temporary effects.

        Args:
            floor: Zero-based destination.
            size: Map width for new caves or legacy saves.
        """
        self.floor = floor
        self.size = size
        self.grid, rooms = layout(self.seed, floor, size)
        self.player = Player(self.grid, self.size, 1.6, 2.5)
        self.bodies = Player(self.grid, self.size, 1.6, 2.5)
        self.items = [Entity("Mira", 2.7, 2.5), Entity("Tonic", 1.6, 1.5),
                      Entity("Gate", size - 1.65, size - 1.65)]
        for n, kind in enumerate(("Cache", "Smith", "Slime", "Bat", "Shade", "Spikes", "Tonic")):
            cx, cy = rooms[n]
            x, y = cx + .5, cy + .5
            self.items.append(Entity(kind, x, y, floor))
            if kind in ("Cache", "Shade"):
                self.items.append(Entity("Spikes", x - .85, y + .8))
        self.items.append(Entity("Ash King" if floor == 2 else "Warden", size - 2.7, size - 2.7, floor))
        self.key = False
        self.seen = bytearray(self.size * self.size)
        self.last_cell = -1
        self.hits = []
        self.energy = 100
        self.counter = self.rest = self.guard_time = 0
        self.cool = self.flash = self.ai = self.shield = 0
        self.dialogue = None
        self.notice = ""
        self.notice_time = 0
        self.map_changed = True
        self.sync()
        self.explore()

    def sync(self):
        """Rebuild sprites and solid circles after a structural scene change."""
        self.sprites, self.circles = [], []
        for obj in self.items:
            tex, height, radius, _ = KINDS[obj.kind]
            self.sprites.append(((18 if tex == 12 else tex + 10) if obj.warning else tex, obj.x, obj.y, height))
            if radius:
                self.circles.append((obj.x, obj.y, (radius + .2) ** 2))
        self.player.obstacles = self.circles
        self.dirty = True

    def explore(self):
        """Reveal nearby terrain and compute a shortest-path field on cell changes."""
        p = self.player
        x, y = int(p.x), int(p.y)
        cell = y * self.size + x
        if cell == self.last_cell:
            return
        self.last_cell = cell
        for row in range(max(0, y - 2), min(self.size, y + 3)):
            for col in range(max(0, x - 2), min(self.size, x + 3)):
                self.seen[row * self.size + col] = 1
        self.cost = bytearray(b"\xff" * len(self.grid))
        self.cost[cell] = 0
        queue = [cell]
        for i in queue:
            for j in (i - 1, i + 1, i - self.size, i + self.size):
                if not self.grid[j] and self.cost[j] == 255:
                    self.cost[j] = self.cost[i] + 1
                    queue.append(j)

    def sight(self, obj):
        """Check a straight path, treating diagonal cracks as blocked.

        Args:
            obj: Entity at the far end of the segment.

        Returns:
            True if the segment reaches the entity without crossing a wall.
        """
        p = self.player
        dx, dy = obj.x - p.x, obj.y - p.y
        x, y = int(p.x), int(p.y)
        sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
        tx = (x + (sx > 0) - p.x) / dx if dx else 1e9
        ty = (y + (sy > 0) - p.y) / dy if dy else 1e9
        while x != int(obj.x) or y != int(obj.y):
            if tx == ty and (self.grid[y * self.size + x + sx] or self.grid[(y + sy) * self.size + x]):
                return False
            if tx < ty:
                x += sx
                tx += sx / dx
            else:
                y += sy
                ty += sy / dy
            if self.grid[y * self.size + x]:
                return False
        return True

    def target(self, hostile=False, reach=1.35):
        """Find the nearest reachable object inside the aiming cone.

        Args:
            hostile: Restrict selection to enemies.
            reach: Range in cells.

        Returns:
            A visible entity or None.
        """
        p = self.player
        c, s = math.cos(p.angle), math.sin(p.angle)
        best, result = reach * reach, None
        for obj in self.items:
            if hostile and not obj.hp:
                continue
            dx, dy = obj.x - p.x, obj.y - p.y
            d = dx * dx + dy * dy
            if d > best:
                continue
            dot = dx * c + dy * s
            if obj.kind not in ("Rune", "Tonic") or d > .15:
                if dot <= 0 or dot * dot < d * (.96 if reach > 2 else .78):
                    continue
            if self.sight(obj):
                best, result = d, obj
        return result

    def say(self, message, seconds=1.5):
        """Set transient feedback.

        Args:
            message: Short HUD text.
            seconds: Active time to show it.
        """
        self.notice, self.notice_time = message, seconds

    def use(self):
        """Interact with one object, consume loot or unlock the exit."""
        o = self.target()
        if not o:
            self.say("Face an object up close", .6)
            return
        kind = o.kind
        if kind in ("Mira", "Smith"):
            self.dialogue = Dialogue(self, kind)
            self.notice_time = 0
        elif kind == "Gate":
            if not self.key:
                self.say("The gate needs a key")
            elif self.floor == 2:
                self.won = True
            else:
                self.hp = min(self.maximum, self.hp + 4)
                self.enter(self.floor + 1)
                self.say(FLOORS[self.floor])
        elif kind == "Cache":
            self.gear |= 1 << self.floor
            name = ARMORY[self.floor]
            self.bag[name] = 1
            self.equip()
            self.say(("Equipped " if name in (self.weapon, self.armor) else "Found ") + name)
            o.kind = "Empty"
            self.sync()
            if self.floor == 0:
                self.quest_update()
        elif kind in ("Spikes", "Rune", "Tonic"):
            if kind == "Spikes":
                self.gold += 1
                self.say("Disarmed   +1 gold")
            elif kind == "Rune":
                self.key = True
                self.say("Gate key   Go southeast")
            else:
                self.tonics += 1
                self.say("Tonic   Y to heal")
            self.items.remove(o)
            self.sync()
            if kind == "Spikes" and self.floor == 2:
                self.quest_update()
        elif o.hp:
            self.say("X strike   RB bolt", .7)

    def swing(self, bolt):
        """Resolve one sword swing or ranged bolt.

        Args:
            bolt: True to spend energy on a ranged attack.
        """
        if self.cool > 0:
            return
        counter = not bolt and self.counter > 0
        cost = 35 if bolt else 0 if counter else SWING_COST
        if self.energy < cost:
            self.say("Low energy   Rest", .4)
            return
        self.cool = .55 if bolt else .42
        self.energy -= cost
        self.counter = 0
        self.rest = 0 if counter else .55
        enemy = self.target(True, 4.5 if bolt else 1.35)
        if not enemy:
            self.say("Miss", .25)
            return
        enemy.alert = True
        if enemy.warning and enemy.kind in BOSSES:
            self.say("Deflected", .25)
            return
        bonus = 2 if counter else int(bolt)
        lost = min(enemy.hp, self.damage + bonus)
        enemy.hp -= lost
        # Capture the sprite before a killing blow changes it into loot.
        self.hits.append([enemy.x, enemy.y, enemy.kind, str(lost), 0])
        if enemy.hp:
            if enemy.kind == "Shade" and enemy.warning:
                enemy.warning, enemy.timer = False, 1.2
                self.sync()
                self.say("Curse interrupted", .6)
                return
            self.say("%s   %d HP" % (enemy.kind, enemy.hp), .45)
            return
        name = enemy.kind
        reward = FOES[name][4]
        before = self.level
        self.gold += reward
        self.xp += reward
        drop = DROPS.get(name)
        if drop:
            self.bag[drop] = self.bag.get(drop, 0) + 1
        enemy.kind = "Rune" if name in BOSSES else "Tonic"
        enemy.warning = enemy.follow = enemy.alternate = False
        self.sync()
        if self.level > before:
            self.hp = self.maximum
            self.say("Level %d   Health restored" % self.level)
        else:
            self.say("+%d XP +%dg%s" % (reward, reward, "  " + drop if drop else ""), 1.1)
        if self.floor == 1 and name in ("Bat", "Shade"):
            self.quest_update()

    def hurt(self, damage, melee=False, piercing=False):
        """Apply armor and an active guard to incoming damage.

        Args:
            damage: Unmitigated health loss.
            melee: Whether this hit can open a counterattack.
            piercing: Bypass guard while still applying armor.
        """
        damage = max(1, damage - self.defense)
        if not piercing and self.shield and self.energy >= BLOCK_COST:
            self.energy -= BLOCK_COST
            if melee and self.guard_time <= .35:
                self.counter = .75
                self.cool = self.rest = 0
            else:
                self.say("Blocked", .4)
            return
        self.hp = max(0, self.hp - damage)
        self.flash = .18
        self.say("Hit   -%d HP" % damage, .55)

    def windup(self, o):
        """Commit to one attack, locking ground effects to the current position.

        Args:
            o: Hostile with a clear line of sight.
        """
        o.warning = True
        o.mark_x, o.mark_y = self.player.x, self.player.y
        o.timer = FOES[o.kind][3]
        if o.kind == "Warden" and o.alternate:
            o.timer = 1.2
        elif o.kind == "Ash King":
            if o.alternate:
                o.timer = .85 if o.hp <= 23 else 1.1
            elif o.hp <= 23:
                o.timer = .55

    def in_mark(self, o):
        """Check whether the player is still inside a locked ground attack."""
        radius = .6 if o.kind == "Slime" else .75 if o.kind == "Shade" else 1.05
        return (self.player.x - o.mark_x) ** 2 + (self.player.y - o.mark_y) ** 2 < radius * radius

    def resolve(self, o, distance2):
        """Resolve a telegraphed attack, including misses and follow-up hits.

        Args:
            o: Enemy whose windup just finished.
            distance2: Current squared distance to the player.
        """
        kind = o.kind
        damage = FOES[kind][2]
        o.warning = False
        o.timer = .9
        if kind in ("Slime", "Shade") or (kind == "Ash King" and o.alternate):
            o.timer = 1.25
            o.alternate = False
            if self.in_mark(o) and self.sight(o):
                self.hurt(damage, melee=kind == "Slime", piercing=kind != "Slime")
            else:
                self.say("Dodged", .4)
            return

        double = kind == "Bat" or (kind == "Ash King" and o.hp <= 23)
        first = double and not o.follow
        bash = kind == "Warden" and o.alternate
        if distance2 < 1.5 ** 2 and self.sight(o):
            if bash:
                self.hurt(damage + 2, True, self.guard_time > .35)
            else:
                self.hurt(4 if double and kind == "Ash King" else damage, not first)
        if first:
            o.warning = o.follow = True
            o.timer = .42
        else:
            o.follow = False
            if kind in BOSSES:
                o.alternate = not o.alternate
            if double or bash:
                o.timer = 1.2

    def warning_hint(self, o):
        """Return the response to the most urgent incoming attack."""
        if o.kind == "Shade":
            return "Curse! Move or hit Shade"
        if o.kind == "Ash King" and o.alternate:
            return "Fire underfoot! Move now"
        if o.kind == "Slime":
            return "Splash! Move or LB guard"
        if self.energy < BLOCK_COST:
            return "Low energy! Step back"
        if o.follow:
            return "Second hit! LB guard"
        if o.kind == "Bat" or (o.kind == "Ash King" and o.hp <= 23):
            return "Double hit! Hold LB"
        if o.timer <= .32:
            return "LB Guard now!"
        if o.kind == "Warden" and o.alternate:
            return "Bash! Wait to guard"
        return o.kind + " blocks! Get ready"

    def pursue(self, o, dt, direct):
        """Steer a hostile along the distance field while avoiding solid objects.

        Args:
            o: Pursuing enemy.
            dt: Elapsed simulation time.
            direct: Whether the enemy sees the player.
        """
        p = self.player
        tx, ty = p.x, p.y
        if not direct:
            cell = int(o.y) * self.size + int(o.x)
            best = cell
            for i in (cell + 1, cell - 1, cell + self.size, cell - self.size):
                if self.cost[i] < self.cost[best]:
                    best = i
            tx, ty = best % self.size + .5, best // self.size + .5
        dx, dy = tx - o.x, ty - o.y
        speed = FOES[o.kind][1]
        if o.kind == "Ash King" and o.hp <= 23:
            speed *= 1.6
        travel = min(1, speed * dt / max(.01, math.sqrt(dx * dx + dy * dy)))
        nx, ny = o.x + dx * travel, o.y + dy * travel
        for x, y in ((nx, ny), (nx, o.y), (o.x, ny)):
            if (x == o.x and y == o.y) or not self.bodies.clear(x, y):
                continue
            if (x - p.x) ** 2 + (y - p.y) ** 2 < .17:
                continue
            for other in self.items:
                radius = KINDS[other.kind][2]
                if other is not o and radius and (x - other.x) ** 2 + (y - other.y) ** 2 < (.2 + radius) ** 2:
                    break
            else:
                o.x, o.y = x, y
                return

    def tick(self, dt, use=False, attack=False, heal=False, bolt=False, guard=False):
        """Advance a live frame. Menus and lost controllers suspend this clock.

        Args:
            dt: Elapsed seconds.
            use: Interact press.
            attack: New sword press.
            heal: Drink a tonic.
            bolt: Fire a magic bolt.
            guard: Hold a shield at the cost of energy regeneration.
        """
        if self.won or not self.hp or self.dialogue:
            return
        if use:
            old_floor = self.floor
            self.use()
            if self.dialogue or self.won or self.floor != old_floor:
                return
        dt = min(.1, max(0, dt))
        self.explore()
        for hit in self.hits:
            hit[4] += dt
        while self.hits and self.hits[0][4] >= HIT_TIME:
            self.hits.pop(0)
        self.cool -= dt
        self.flash -= dt
        self.notice_time -= dt
        self.counter = max(0, self.counter - dt)
        self.rest = max(0, self.rest - dt)
        self.guard_time = self.guard_time + dt if guard else 0
        self.shield = guard and self.energy >= BLOCK_COST and self.cool <= .20
        if not guard and not self.rest:
            self.energy = min(100, self.energy + 22 * dt)
        if heal and self.tonics and self.hp < self.maximum:
            self.tonics -= 1
            self.hp = min(self.maximum, self.hp + 6)
            self.say("Tonic consumed", .6)
        if not use and (bolt or attack) and not guard:
            self.swing(bolt)
        self.ai += dt
        step = self.ai if self.ai >= .09 else 0
        if step:
            self.ai = 0
        changed = False
        for o in self.items:
            if not o.hp and o.kind != "Spikes":
                continue
            d = (o.x - self.player.x) ** 2 + (o.y - self.player.y) ** 2
            if o.kind == "Spikes":
                if d < .14:
                    self.items.remove(o)
                    self.hurt(4)
                    if self.floor == 2 and self.hp and self.progress() == 3:
                        self.quest_update()
                    changed = True
                    break
                continue
            o.timer -= dt
            if o.warning:
                if o.timer <= 0:
                    self.resolve(o, d)
                    changed = True
                continue
            if not step:
                continue
            direct = d <= 16 and self.sight(o)
            if direct and d < 10:
                o.alert = True
            if not o.alert:
                continue
            ranged = o.kind == "Shade" or (o.kind == "Ash King" and o.alternate)
            if direct and d <= (3.5 ** 2 if ranged else 1.35 ** 2):
                if o.timer <= 0:
                    self.windup(o)
                    changed = True
            else:
                self.pursue(o, step, direct)
                changed = True
        if changed:
            self.sync()

    def hint(self):
        """Return the highest priority action or goal for the HUD."""
        threat = None
        clear = False
        for o in self.items:
            if not o.warning:
                continue
            if o.kind in ("Slime", "Shade") or (o.kind == "Ash King" and o.alternate):
                if not self.in_mark(o):
                    clear = True
                    continue
            if threat is None or o.timer < threat.timer:
                threat = o
        if threat:
            return self.warning_hint(threat)
        if clear:
            return "Clear   Stay out"
        if self.counter:
            return "X Free counter +2"
        if self.notice_time > 0:
            return self.notice
        o = self.target()
        if o:
            if o.kind == "Gate" and self.key and self.jobs[self.floor] == ACTIVE:
                return "A Leave and abandon quest"
            if o.kind == "Mira" and self.jobs[self.floor] == OFFERED:
                return "A Quest from Mira"
            return "%s %d HP   X strike" % (o.kind, o.hp) if o.hp else KINDS[o.kind][3]
        if self.jobs[self.floor] == ACTIVE and self.progress() == JOBS[self.floor][2]:
            return "Return to Mira for gold"
        if self.key:
            return "Gate southeast   A enter"
        for o in self.items:
            if o.kind == "Rune":
                return "Collect the fallen key"
        return "Hunt the Ash King" if self.floor == 2 else "Find the Warden  B map"

    def snapshot(self):
        """Return a JSON-compatible checkpoint of the active floor."""
        p = self.player
        return [4, self.seed, self.floor, self.hp, self.tonics, self.gold, self.xp,
                self.gear, self.key, self.energy, p.x, p.y, p.angle, list(self.seen),
                [[o.kind, o.x, o.y, o.hp, o.alert, o.warning, o.timer] for o in self.items], list(self.jobs), dict(self.bag),
                [[o.alternate, o.follow, o.mark_x, o.mark_y] for o in self.items]]

    @staticmethod
    def restore(data):
        """Rebuild a checkpoint, rejecting bad map locations or missing records.

        Args:
            data: Decoded snapshot.

        Returns:
            A playable Run.
        """
        if len(data) == 15 and data[0] == 1:
            data = list(data) + [[OFFERED] * 3]
        elif not ((len(data) == 18 and data[0] == 4) or
                  (len(data) == 17 and data[0] == 3) or (len(data) == 16 and data[0] == 2)):
            raise ValueError("wrong checkpoint version")
        _, seed, floor, hp, pot, gold, xp, gear, key, energy, x, y, angle, seen, items, jobs = data[:16]
        if len(data) >= 17:
            bag = data[16]
        else:
            bag = {name: 1 for i, name in enumerate(ARMORY) if gear & (1 << i)}
        if not isinstance(bag, dict) or gold < 0 or pot < 0:
            raise ValueError("invalid inventory")
        for name, qty in bag.items():
            if name not in GOODS or name == "Tonic" or type(qty) is not int or qty < 1:
                raise ValueError("invalid item")
            if GOODS[name][0] != "loot" and qty != 1:
                raise ValueError("duplicate gear")
        if len(jobs) != 3 or any(s not in (OFFERED, ACTIVE, PAID) for s in jobs):
            raise ValueError("invalid quest log")
        if floor not in (0, 1, 2) or len(seen) not in (169, SIZE * SIZE):
            raise ValueError("wrong checkpoint format")
        game = Run(seed)
        game.enter(floor, 13 if len(seen) == 169 else SIZE)
        game.jobs = list(jobs)
        game.bag = dict(bag)
        game.equip()
        game.hp, game.tonics, game.gold, game.xp = hp, pot, gold, xp
        game.gear, game.key, game.energy = gear, key, energy
        if not 0 < hp <= game.maximum or not 0 <= energy <= 100 or not math.isfinite(angle):
            raise ValueError("invalid player")
        game.items = []
        phases = data[17] if len(data) == 18 else None
        if len(data) == 18 and (not isinstance(phases, list) or len(phases) != len(items)):
            raise ValueError("invalid attack list")
        for index, (name, ox, oy, life, alert, warning, timer) in enumerate(items):
            if name not in KINDS or not game.bodies.clear(ox, oy) or (life > 0) != (name in FOES):
                raise ValueError("invalid object")
            o = Entity(name, ox, oy)
            o.hp, o.alert, o.warning, o.timer = life, alert, warning, timer
            if phases is not None:
                alt, follow, mx, my = phases[index]
                if (type(alt) is not bool or type(follow) is not bool
                        or not (0 <= mx < game.size and 0 <= my < game.size)
                        or (alt and name not in BOSSES)
                        or (follow and (not warning or alt or name not in ("Bat", "Ash King")))):
                    raise ValueError("invalid attack state")
                o.alternate, o.follow, o.mark_x, o.mark_y = alt, follow, mx, my
            elif warning:
                # Old saves lack aim points. Give the player a full warning.
                game.player.x, game.player.y = x, y
                game.windup(o)
            game.items.append(o)
        if not any(o.kind == "Gate" for o in game.items):
            raise ValueError("missing gate")
        game.sync()
        if not game.player.clear(x, y):
            raise ValueError("invalid spawn")
        game.player.x, game.player.y, game.player.angle = x, y, angle
        game.seen = bytearray(seen)
        game.explore()
        return game


def latest(prefix):
    """Find the newest intact save, falling back to the other slot.

    Args:
        prefix: File prefix reserved for this game.

    Returns:
        Sequence number and a Run, or zero and None.
    """
    best, found = 0, None
    for suffix in (".0", ".1"):
        try:
            with open(prefix + suffix) as stream:
                number, data = json.load(stream)
            if number > best:
                found = Run.restore(data)
                best = number
        except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError):
            pass
    return best, found


def save(game, prefix):
    """Write the next slot, preserving the previous valid checkpoint.

    Args:
        game: Active, living campaign.
        prefix: File prefix reserved for this game.
    """
    number, _ = latest(prefix)
    number += 1
    with open(prefix + "." + str(number % 2), "w") as stream:
        json.dump([number, game.snapshot()], stream)
