"""World rules for The Amber Seal. All timers run on active play time."""

import math
from .player import Player

# Artwork, height, collision radius and action prompt are independent of map tiles.
KINDS = {
    "mage": (11, 0.90, 0.26, "A  Talk to Mira"),
    "guard": (10, 0.88, 0.26, "A  Talk to the guard"),
    "slime": (12, 0.62, 0.20, "X  Strike slime"),
    "potion": (13, 0.46, 0, "A  Take potion"),
    "key": (17, 0.42, 0, "A  Take brass key"),
    "chest": (14, 0.58, 0.25, "A  Unlock chest"),
    "open": (15, 0.58, 0.25, "Empty chest"),
    "trap": (16, 0.44, 0, "A  Disarm spikes"),
}


class Thing:
    """One placed object, independent of the image used to draw it."""

    def __init__(self, kind, x, y):
        """Place an object.

        Args:
            kind: Identifier in KINDS.
            x: Column coordinate.
            y: Row coordinate.
        """
        self.kind, self.x, self.y = kind, x, y
        self.hp = 3 if kind == "slime" else 0
        self.windup = False
        self.timer = 0


class Quest:
    """Track the player's inventory, enemies, hazards and dialogue."""

    def __init__(self, world):
        """Begin a new run on the ten-column Guition map.

        Args:
            world: The same cell buffer used by the renderer.
        """
        self.player = Player(world, 10, 5.0, 4.5)
        self.objects = [
            Thing("mage", 6.1, 4.5), Thing("guard", 3.6, 3.4),
            Thing("slime", 3.4, 6.6), Thing("slime", 7.8, 3.6),
            Thing("potion", 4.3, 5.5), Thing("potion", 5.3, 1.6),
            Thing("trap", 5.6, 6.4), Thing("trap", 7.9, 5.6),
            Thing("chest", 5.5, 8.2),
        ]
        self.hp = 10
        self.potions = 0
        self.key = self.seal = self.won = False
        self.cooldown = self.notice_time = 0
        self.notice = ""
        self.sync()

    def sync(self):
        """Refresh collision circles and the renderer snapshot after a change."""
        circles = []
        self.sprites = []
        for obj in self.objects:
            tile, height, radius, _ = KINDS[obj.kind]
            self.sprites.append((18 if obj.windup else tile, obj.x, obj.y, height))
            if radius:
                circles.append((obj.x, obj.y, (radius + self.player.RADIUS) ** 2))
        self.player.obstacles = circles
        self.dirty = True

    def visible(self, obj):
        """Trace the segment between player and object through the grid.

        Args:
            obj: Potential interaction target.

        Returns:
            True if no wall separates the two positions.
        """
        p = self.player
        x, y = int(p.x), int(p.y)
        dx, dy = obj.x - p.x, obj.y - p.y
        sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
        tx = ((x + (sx > 0)) - p.x) / dx if dx else 1e9
        ty = ((y + (sy > 0)) - p.y) / dy if dy else 1e9
        while x != int(obj.x) or y != int(obj.y):
            if tx < ty:
                x += sx
                tx += sx / dx
            else:
                y += sy
                ty += sy / dy
            if p.world[y * p.width + x]:
                return False
        return True

    def target(self, attack=False):
        """Find a nearby object in front of the player.

        Args:
            attack: Select only hostiles for a sword strike.

        Returns:
            The nearest eligible object or None.
        """
        p = self.player
        c, s = math.cos(p.angle), math.sin(p.angle)
        best, result = 1.25 ** 2, None
        for obj in self.objects:
            if attack and obj.kind != "slime":
                continue
            dx, dy = obj.x - p.x, obj.y - p.y
            dist = dx * dx + dy * dy
            dot = dx * c + dy * s
            if dist >= best:
                continue
            if not (obj.kind in ("key", "potion") and dist < 0.12):
                if dot <= 0 or dot * dot < 0.78 * dist:
                    continue
            if self.visible(obj):
                best, result = dist, obj
        return result

    def say(self, message, duration=1.6):
        """Show temporary feedback.

        Args:
            message: Text for the lower strip.
            duration: Active seconds to display it.
        """
        self.notice, self.notice_time = message, duration

    def interact(self):
        """Use a nearby object or talk to a friendly character."""
        obj = self.target()
        if not obj:
            self.say("Move closer and face it", 0.7)
            return
        kind = obj.kind
        if kind == "mage":
            if self.seal:
                self.won = True
            else:
                self.say("Mira: Bring my seal back", 3)
        elif kind == "guard":
            self.say("Guard: Slimes ate the key", 3)
        elif kind == "chest":
            if self.key:
                self.key, self.seal = False, True
                obj.kind = "open"
                self.sync()
                self.say("Amber Seal! Return to Mira")
            else:
                self.say("Locked. Find a slime's key")
        elif kind in ("potion", "key", "trap"):
            if kind == "potion":
                self.potions += 1
                self.say("Potion taken. Y to heal")
            elif kind == "key":
                self.key = True
                self.say("Key found! Chest at south")
            else:
                self.say("Spikes disarmed")
            self.objects.remove(obj)
            self.sync()
        else:
            self.say(KINDS[kind][3])

    def strike(self):
        """Swing once, leaving a key or potion in place of a defeated slime."""
        if self.cooldown > 0:
            return
        self.cooldown = 0.38
        enemy = self.target(True)
        if not enemy:
            self.say("Miss", 0.35)
            return
        enemy.hp -= 1
        if enemy.hp:
            self.say("Slime   %d / 3" % enemy.hp, 0.5)
        else:
            has_key = self.key or self.seal or any(o.kind == "key" for o in self.objects)
            enemy.kind = "potion" if has_key else "key"
            enemy.windup = False
            self.sync()
            self.say("Slime defeated!", 0.6)

    def tick(self, dt, use=False, attack=False, heal=False):
        """Advance real-time combat and trigger nearby hazards.

        Args:
            dt: Elapsed seconds since the last active frame.
            use: Interact button pressed.
            attack: Sword button held or tapped.
            heal: Drink potion button pressed.
        """
        if self.won or not self.hp:
            return
        dt = max(0, min(dt, 0.1))
        self.notice_time -= dt
        self.cooldown -= dt
        if heal:
            if self.potions and self.hp < 10:
                self.potions -= 1
                self.hp = min(10, self.hp + 4)
                self.say("Healed")
            else:
                self.say("Full health" if self.hp == 10 else "No potions")
        if use:
            self.interact()
            if self.won:
                return
        elif attack:
            self.strike()
        for obj in self.objects:
            if obj.kind not in ("trap", "slime"):
                continue
            dx, dy = obj.x - self.player.x, obj.y - self.player.y
            dist = dx * dx + dy * dy
            if obj.kind == "trap":
                if dist < 0.36 ** 2:
                    self.hp = max(0, self.hp - 3)
                    self.objects.remove(obj)
                    self.sync()
                    self.say("Spikes!  -3 HP")
                    break
                continue
            obj.timer -= dt
            if obj.timer > 0:
                continue
            close = dist < 1.25 ** 2 and self.visible(obj)
            if obj.windup:
                obj.windup, obj.timer = False, 1.0
                if close:
                    self.hp = max(0, self.hp - 2)
                    self.say("Slime hit!  -2 HP", 0.6)
                self.sync()
            elif close:
                obj.windup, obj.timer = True, 0.70
                self.sync()

    def hint(self):
        """Return the current action prompt or quest objective."""
        if self.won:
            return "Seal restored!  B to replay"
        if not self.hp:
            return "Defeated   B to retry"
        for obj in self.objects:
            if obj.windup:
                return "SLIME ATTACK!  Back away"
        if self.notice_time > 0:
            return self.notice
        obj = self.target()
        if obj:
            return KINDS[obj.kind][3]
        if self.seal:
            return "Return the seal to Mira"
        if self.key:
            return "Find the chest to the south"
        if any(o.kind == "key" for o in self.objects):
            return "Pick up the brass key"
        return "Find a slime   X to strike"
