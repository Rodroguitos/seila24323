"""gui/holo_scene.py — Scene management for multiple holographic objects.

Each object maintains its own transform (position, rotation, zoom, explode).
Scene provides picking, selection, and state management.
"""

import math
from dataclasses import dataclass, field
from PyQt6.QtCore import QPointF


@dataclass
class HoloObject:
    """A 3D holographic object in the scene."""
    
    name: str
    mesh: list = field(default_factory=list)  # List of polylines (N×3 numpy arrays)
    src: str = ""  # "builtin:reactor" or file path
    pos: tuple = (0.5, 0.485)  # Normalized position (0–1) on screen
    rot: list = field(default_factory=lambda: [-0.3, 0.5, 0.0])  # Euler angles (rad)
    spin: list = field(default_factory=lambda: [0.0, 0.006])  # Angular velocity
    zoom: float = 1.0
    explode: float = 0.0  # 0..1, explosion factor
    held: bool = False
    color: tuple = (0, 255, 65)  # RGB for rendering

    def screen_center(self, W: int, H: int) -> QPointF:
        """Get screen position in pixels."""
        return QPointF(self.pos[0] * W, self.pos[1] * H)

    def radius(self, W: int, H: int) -> float:
        """Get approximate radius for hit testing."""
        return min(W, H) * 0.205 * self.zoom * 1.1

    def step(self, dt: float = 0.016):
        """Update rotation with inertia."""
        if not self.held:
            self.rot[0] += self.spin[0]
            self.rot[1] += self.spin[1]
            
            # Damp spin
            sy = self.spin[1] * 0.95
            self.spin[0] *= 0.95
            self.spin[1] = max(sy, 0.006) if self.spin[1] >= 0 else min(sy, -0.006)

    def set_position(self, x_norm: float, y_norm: float):
        """Set normalized position (0–1)."""
        self.pos = (max(0, min(1, x_norm)), max(0, min(1, y_norm)))

    def apply_rotation(self, drot_x: float, drot_y: float):
        """Apply delta rotation."""
        self.rot[0] += drot_x
        self.rot[1] += drot_y

    def apply_zoom(self, factor: float):
        """Apply zoom multiplier."""
        self.zoom = max(0.1, min(10.0, self.zoom * factor))

    def apply_explode(self, factor: float):
        """Apply explode factor."""
        self.explode = max(0, min(1, self.explode + factor))


class Scene:
    """Container for all holographic objects in the scene."""

    def __init__(self):
        self.objects: list[HoloObject] = []
        self.selected: HoloObject | None = None

    def add(self, obj: HoloObject) -> HoloObject:
        """Add object to scene."""
        self.objects.append(obj)
        if self.selected is None:
            self.selected = obj
        return obj

    def remove(self, obj: HoloObject):
        """Remove object from scene."""
        if obj in self.objects:
            self.objects.remove(obj)
        if self.selected is obj:
            self.selected = self.objects[0] if self.objects else None

    def pick(self, p: QPointF, W: int, H: int) -> HoloObject | None:
        """Get the closest object within interaction radius, or None.
        
        Args:
            p: Point in pixel coordinates
            W, H: Canvas dimensions
            
        Returns:
            Closest HoloObject or None
        """
        best, bd = None, 1e9
        for o in self.objects:
            dx = p.x() - o.pos[0] * W
            dy = p.y() - o.pos[1] * H
            d = math.hypot(dx, dy)
            if d < o.radius(W, H) and d < bd:
                best, bd = o, d
        return best

    def select(self, obj: HoloObject | None):
        """Select an object (for UI highlighting)."""
        self.selected = obj

    def pick_and_select(self, p: QPointF, W: int, H: int) -> HoloObject | None:
        """Pick and select an object in one call."""
        obj = self.pick(p, W, H)
        self.select(obj)
        return obj

    def step_all(self, dt: float = 0.016):
        """Update all objects."""
        for obj in self.objects:
            obj.step(dt)

    def cycle_selection(self) -> HoloObject | None:
        """Cycle to next object in selection."""
        if not self.objects:
            return None
        
        try:
            current_idx = self.objects.index(self.selected)
            next_idx = (current_idx + 1) % len(self.objects)
        except ValueError:
            next_idx = 0
        
        self.selected = self.objects[next_idx]
        return self.selected

    def to_dict(self) -> dict:
        """Serialize scene to dict (for saving)."""
        return {
            "objects": [
                {
                    "name": o.name,
                    "src": o.src,
                    "pos": o.pos,
                    "rot": o.rot,
                    "zoom": o.zoom,
                    "explode": o.explode,
                    "color": o.color,
                }
                for o in self.objects
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Scene":
        """Deserialize scene from dict (for loading)."""
        scene = cls()
        for obj_data in data.get("objects", []):
            obj = HoloObject(
                name=obj_data.get("name", "object"),
                src=obj_data.get("src", ""),
                pos=tuple(obj_data.get("pos", (0.5, 0.485))),
                rot=obj_data.get("rot", [-0.3, 0.5, 0.0]),
                zoom=obj_data.get("zoom", 1.0),
                explode=obj_data.get("explode", 0.0),
                color=tuple(obj_data.get("color", (0, 255, 65))),
            )
            scene.add(obj)
        return scene

    def clear(self):
        """Remove all objects."""
        self.objects.clear()
        self.selected = None

    def count(self) -> int:
        """Get number of objects."""
        return len(self.objects)

    def dump(self) -> str:
        """Debug: print all objects."""
        lines = [f"Scene ({len(self.objects)} objects):"]
        for i, o in enumerate(self.objects):
            selected = " [SEL]" if o is self.selected else ""
            lines.append(f"  {i}: {o.name} @ ({o.pos[0]:.2f}, {o.pos[1]:.2f}) zoom={o.zoom:.2f}{selected}")
        return "\n".join(lines)
