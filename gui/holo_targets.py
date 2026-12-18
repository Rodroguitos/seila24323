"""gui/holo_targets.py — Unified hit-testing system for Holo UI elements.

All clickable elements (menu, dock, cards, volume, buttons) register as targets.
Pointer laser, mouse, and pinch gestures query the same target list for
hit detection, ensuring consistent behavior across input methods.
"""

import math
from dataclasses import dataclass
from typing import Callable, Optional
from PyQt6.QtCore import QPointF, QRectF


@dataclass
class Target:
    """A clickable element in the holographic interface."""
    key: tuple | str  # Unique identifier, e.g., ("menu", "load_model") or ("app", "firefox")
    shape: QRectF | tuple  # QRectF for rectangles, (QPointF center, float radius) for circles
    on_click: Optional[Callable] = None  # Called on click
    on_hold: Optional[Callable] = None   # Called on sustained press
    hold_time: float = 0.0  # Time in seconds before on_hold triggers
    z: int = 0  # Stacking order (higher = on top)
    data: dict = None  # Optional extra data

    def __post_init__(self):
        if self.data is None:
            self.data = {}

    def contains(self, p: QPointF, W: int = 1, H: int = 1) -> bool:
        """Check if point p is inside this target."""
        if isinstance(self.shape, QRectF):
            return self.shape.contains(p)
        else:
            # Circle: (center, radius)
            center, radius = self.shape
            dist = math.hypot(p.x() - center.x(), p.y() - center.y())
            return dist <= radius


class TargetRegistry:
    """Manages all clickable targets in a scene."""

    def __init__(self):
        self.targets: list[Target] = []

    def add(
        self,
        key: tuple | str,
        shape: QRectF | tuple,
        on_click: Optional[Callable] = None,
        on_hold: Optional[Callable] = None,
        hold_time: float = 0.0,
        z: int = 0,
        data: dict = None,
    ) -> Target:
        """Register a new target.

        Args:
            key: Unique identifier
            shape: QRectF or (center QPointF, radius float)
            on_click: Callback on click
            on_hold: Callback on sustained press
            hold_time: Seconds before hold triggers
            z: Stacking order
            data: Optional metadata

        Returns:
            The created Target
        """
        target = Target(key, shape, on_click, on_hold, hold_time, z, data or {})
        self.targets.append(target)
        return target

    def clear(self):
        """Remove all targets (call at start of each frame's UI rendering)."""
        self.targets.clear()

    def hit_test(self, p: QPointF, W: int = 1, H: int = 1) -> Optional[Target]:
        """Find the topmost target at point p, or None."""
        # Sort by Z descending (highest on top)
        sorted_targets = sorted(self.targets, key=lambda t: -t.z)
        for target in sorted_targets:
            if target.contains(p, W, H):
                return target
        return None

    def all_at(self, p: QPointF, W: int = 1, H: int = 1) -> list[Target]:
        """Find all targets at point p (for multi-select, debugging)."""
        return [t for t in self.targets if t.contains(p, W, H)]

    def find_by_key(self, key: tuple | str) -> Optional[Target]:
        """Find a target by its key."""
        for target in self.targets:
            if target.key == key:
                return target
        return None

    def find_all_by_key(self, key_prefix: tuple | str) -> list[Target]:
        """Find all targets whose key starts with prefix (for menu items)."""
        if isinstance(key_prefix, str):
            return [t for t in self.targets if isinstance(t.key, str) and t.key.startswith(key_prefix)]
        else:
            return [t for t in self.targets if isinstance(t.key, tuple) and t.key[0] == key_prefix[0]]

    def dump(self) -> str:
        """Debug: print all registered targets."""
        lines = [f"Targets ({len(self.targets)}):"]
        for t in sorted(self.targets, key=lambda x: -x.z):
            lines.append(f"  {t.key} @ z={t.z} (click={t.on_click is not None})")
        return "\n".join(lines)
