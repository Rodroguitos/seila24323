"""gui/holo_pointer.py — Pointer laser with dwell-based click.

Detects pointing pose (index finger extended, others folded) and uses
click_ratio (thumb touching middle finger tip) for clicking.
Implements dwell timer: hovering over target for ~0.7s auto-clicks.
"""

import math
from dataclasses import dataclass, field
from typing import Optional
from PyQt6.QtCore import QPointF


@dataclass
class PointerState:
    """State of the pointer laser."""
    p: QPointF = field(default_factory=lambda: QPointF(0, 0))  # Current position
    trail: list = field(default_factory=list)  # (timestamp, QPointF) pairs
    down: bool = False  # Thumb-middle touch
    hover: Optional[object] = None  # Current target
    since: float = 0.0  # Time target was hovered
    dwell: float = 0.0  # 0..1, progress toward click


def is_pointing(hand) -> bool:
    """Detect pointing pose: index extended, others folded.
    
    Args:
        hand: 21-point hand landmark array
        
    Returns:
        True if pointing pose detected
    """
    if hand is None or len(hand) < 21:
        return False
    
    def span(a, b):
        """Euclidean distance between landmarks."""
        return math.hypot(hand[a, 0] - hand[b, 0], hand[a, 1] - hand[b, 1])
    
    # Index finger extended (tip far from hand base)
    index_out = span(8, 6) > span(6, 0) * 1.15
    
    # Other fingers folded (tips close to hand base)
    others_in = all(span(t, t-2) < span(t-2, 0) * 1.05 for t in (12, 16, 20))
    
    return index_out and others_in


def click_ratio(hand) -> float:
    """Compute how much thumb is touching middle finger.
    
    Args:
        hand: 21-point hand landmark array
        
    Returns:
        0..1: 0 = not touching, 1 = fully pressed
    """
    if hand is None or len(hand) < 21:
        return 1.0
    
    def span(a, b):
        """Euclidean distance between landmarks."""
        return math.hypot(hand[a, 0] - hand[b, 0], hand[a, 1] - hand[b, 1])
    
    # Reference: hand size (distance from wrist to middle finger tip)
    size = max(
        span(0, 9),  # wrist to middle finger
        span(5, 17) * 1.4,  # thumb to pinky
        1  # avoid division by zero
    )
    
    # Ratio: how close thumb is to middle finger tip
    return span(4, 12) / size  # thumb tip to middle finger tip


def update_pointer(
    hand,
    now: float,
    target_registry,
    W: int,
    H: int,
    pointer_state: Optional[PointerState] = None,
) -> PointerState:
    """Update pointer state based on hand landmarks.
    
    Args:
        hand: 21-point hand landmark array
        now: Current time in seconds
        target_registry: TargetRegistry instance
        W, H: Canvas dimensions
        pointer_state: Previous state (None for new pointer)
        
    Returns:
        Updated PointerState
    """
    if pointer_state is None:
        pointer_state = PointerState(since=now)
    
    # Get index finger tip position (landmark 8)
    if hand is not None and len(hand) >= 9:
        idx_tip = hand[8]
        p = QPointF(idx_tip[0] * W, idx_tip[1] * H)
        
        # Smooth position (exponential moving average)
        alpha = 0.5
        pointer_state.p = QPointF(
            alpha * p.x() + (1 - alpha) * pointer_state.p.x(),
            alpha * p.y() + (1 - alpha) * pointer_state.p.y(),
        )
    
    # Update trail
    pointer_state.trail.append((now, QPointF(pointer_state.p)))
    pointer_state.trail = pointer_state.trail[-18:]  # Keep last 18 points (~300ms @ 60fps)
    
    # Hit test for target
    target = target_registry.hit_test(pointer_state.p, W, H)
    if target != pointer_state.hover:
        pointer_state.hover = target
        pointer_state.since = now
    
    # Click detection: thumb touching middle finger tip
    clicking = click_ratio(hand) < 0.45
    pointer_state.down = clicking
    
    # Dwell timer: execute click after 0.7 seconds
    if pointer_state.hover and pointer_state.hover.on_click:
        elapsed = now - pointer_state.since
        pointer_state.dwell = min(1.0, elapsed / 0.7)
        
        # Auto-click on dwell complete
        if pointer_state.dwell >= 1.0 and not clicking:
            pointer_state.hover.on_click()
            pointer_state.since = now + 1.0  # Prevent repeat for 1 second
    else:
        pointer_state.dwell = 0.0
    
    return pointer_state


def render_pointer(painter, pointer_state: PointerState):
    """Draw pointer laser visualization.
    
    Args:
        painter: QPainter instance
        pointer_state: Current pointer state
    """
    from PyQt6.QtGui import QColor, QPen
    from PyQt6.QtCore import Qt
    
    if pointer_state is None:
        return
    
    # Draw trail (energy streak)
    trail = pointer_state.trail
    for i in range(1, len(trail)):
        t0, p0 = trail[i - 1]
        t1, p1 = trail[i]
        
        # Fade in over trail length
        alpha = int(220 * i / len(trail))
        width = 1 + 3 * i / len(trail)
        
        pen = QPen(QColor(0, 255, 255, alpha), width, Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.drawLine(p0, p1)
    
    # Draw pointer dot
    painter.setPen(QPen(QColor(0, 255, 255), 1))
    painter.setBrush(QColor(0, 200, 255, 200))
    painter.drawEllipse(pointer_state.p, 6, 6)
    
    # Draw dwell progress ring
    if pointer_state.dwell > 0:
        from PyQt6.QtCore import QRectF
        
        r = 14
        rect = QRectF(
            pointer_state.p.x() - r,
            pointer_state.p.y() - r,
            2 * r,
            2 * r,
        )
        
        # Arc: 90* = top, sweep counterclockwise
        # 16 = internal Qt unit (1/16 degree)
        pen = QPen(QColor(255, 165, 0, 240), 3, Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.drawArc(rect, 90 * 16, int(-360 * 16 * min(1.0, pointer_state.dwell)))
