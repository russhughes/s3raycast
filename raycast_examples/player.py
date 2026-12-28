"""Frame-rate-independent first-person movement on a row-major grid."""

import math


class Player:
    """Move a circular player across open cells, sliding along solid walls."""

    RADIUS = 0.20

    def __init__(self, world, width, x, y, angle=0.0, obstacles=()):
        """Set the initial pose.

        Args:
            world: Row-major cells with zero for walkable space.
            width: Map width in cells.
            x: Initial column coordinate.
            y: Initial row coordinate.
            angle: Clockwise radians from east.
            obstacles: Static (x, y, radius) circles in map cells.
        """
        if width <= 0 or len(world) % width:
            raise ValueError("invalid map dimensions")
        self.world = world
        self.width = width
        self.height = len(world) // width
        # Precompute squared contact distances once for the movement loop.
        self.obstacles = tuple((cx, cy, (self.RADIUS + radius) ** 2)
                               for cx, cy, radius in obstacles)
        if not self.clear(x, y):
            raise ValueError("blocked spawn")
        self.x, self.y, self.angle = x, y, angle

    def clear(self, x, y):
        """Check the player's circular footprint against walls and solid sprites.

        Args:
            x: Candidate center column.
            y: Candidate center row.

        Returns:
            True when the entire player fits inside the walkable map.
        """
        r = self.RADIUS
        if not (r <= x <= self.width - r and r <= y <= self.height - r):
            return False
        for row in range(int(y - r), min(int(y + r) + 1, self.height)):
            for col in range(int(x - r), min(int(x + r) + 1, self.width)):
                if self.world[row * self.width + col]:
                    dx = max(col - x, x - col - 1, 0)
                    dy = max(row - y, y - row - 1, 0)
                    if dx * dx + dy * dy < r * r:
                        return False
        for cx, cy, contact_sq in self.obstacles:
            dx = x - cx
            dy = y - cy
            if dx * dx + dy * dy < contact_sq:
                return False
        return True

    def update(self, seconds, forward, strafe, turn, sprint=0):
        """Apply one frame of normalized controls, limiting stalls to 100 ms.

        Args:
            seconds: Elapsed frame time.
            forward: Signed forward input.
            strafe: Signed rightward input.
            turn: Signed clockwise input.
            sprint: Trigger pressure from zero to one.
        """
        dt = min(0.1, max(0, seconds))
        self.angle = (self.angle + turn * 2.8 * dt) % (2 * math.pi)
        if not dt or not (forward or strafe):
            return
        length = max(1, math.sqrt(forward * forward + strafe * strafe))
        distance = (2.2 + 1.8 * sprint) * dt / length
        c, s = math.cos(self.angle), math.sin(self.angle)
        # Test each axis independently in steps no longer than half the radius.
        steps = max(1, math.ceil(distance / (self.RADIUS * 0.5)))
        dx = (forward * c - strafe * s) * distance / steps
        dy = (forward * s + strafe * c) * distance / steps
        for _ in range(steps):
            if dx and self.clear(self.x + dx, self.y):
                self.x += dx
            if dy and self.clear(self.x, self.y + dy):
                self.y += dy

    def control(self, pad, seconds):
        """Read a ready s3pad session, preferring the D-pad over the left stick.

        Args:
            pad: Gamepad after a successful poll.
            seconds: Elapsed time in seconds.
        """
        zone = pad.dead_zone
        if pad.hat:
            forward = (0, 1, 1, 0, -1, -1, -1, 0, 1)[pad.hat]
            strafe = (0, 0, 1, 1, 1, 0, -1, -1, -1)[pad.hat]
        else:
            forward = -axis(pad.ly, zone)
            strafe = axis(pad.lx, zone)
        self.update(seconds, forward, strafe, axis(pad.rx, zone), pad.rt / 1023)


def axis(value, zone):
    """Rescale an Xbox stick axis continuously outside its dead zone.

    Args:
        value: Signed 16-bit axis.
        zone: Dead zone in raw axis units.

    Returns:
        A value between minus one and one.
    """
    if abs(value) <= zone:
        return 0
    return (value - zone) / (32767 - zone) if value > 0 else (value + zone) / (32768 - zone)
