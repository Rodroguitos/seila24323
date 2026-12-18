"""gui/holo_cards.py — Floating holographic cards with animation and TTL.

Cards are floating UI elements that can display messages, have expiration times,
and be dragged/thrown with inertia. They integrate with the target system for clicking.
"""

import time
import math
from dataclasses import dataclass, field
from PyQt6.QtCore import QPointF


@dataclass
class HoloCard:
    """A floating holographic card."""
    
    id: str  # Unique identifier
    title: str  # Card title
    body: str = ""  # Card content
    kind: str = "info"  # "info", "jarvis", "task", "warning"
    
    # Position and physics
    x: float = 0.1  # Normalized (0..1)
    y: float = 0.3
    w: float = 0.2  # Width/height normalized
    h: float = 0.15
    vx: float = 0.0  # Velocity
    vy: float = 0.0
    held: bool = False  # Being dragged
    
    # Lifecycle
    born: float = field(default_factory=time.time)  # Creation time
    ttl: float | None = 10.0  # Time to live (seconds), None = infinite
    pinned: bool = False  # If True, ttl is ignored
    
    # Animation
    opacity: float = 0.0  # 0..1
    scale: float = 1.0  # Animation scale
    
    # Appearance
    color: tuple = (0, 255, 255)  # RGB
    
    def age(self, now: float) -> float:
        """Get age in seconds."""
        return now - self.born
    
    def is_expired(self, now: float) -> bool:
        """Check if card should be removed."""
        if self.pinned:
            return False
        if self.ttl is None:
            return False
        return self.age(now) > self.ttl
    
    def should_remove_by_throw(self, vx: float, vy: float) -> bool:
        """Check if card was thrown fast enough to remove."""
        speed = math.hypot(vx, vy)
        return speed > 1.5  # Threshold
    
    def screen_rect(self, W: int, H: int):
        """Get screen coordinates (x1, y1, x2, y2)."""
        x1 = self.x * W
        y1 = self.y * H
        x2 = x1 + self.w * W
        y2 = y1 + self.h * H
        return (x1, y1, x2, y2)


class CardManager:
    """Manages all floating cards."""
    
    def __init__(self):
        self.cards: list[HoloCard] = []
        self.card_counter = 0
    
    def create_card(
        self,
        title: str,
        body: str = "",
        kind: str = "info",
        ttl: float | None = 10.0,
        x: float = 0.1,
        y: float = 0.3,
    ) -> HoloCard:
        """Create a new card.
        
        Args:
            title: Card title
            body: Card content
            kind: "info", "jarvis", "task", "warning"
            ttl: Time to live in seconds (None = infinite)
            x, y: Normalized starting position
            
        Returns:
            New HoloCard
        """
        card_id = f"card_{self.card_counter}"
        self.card_counter += 1
        
        card = HoloCard(
            id=card_id,
            title=title,
            body=body,
            kind=kind,
            x=x,
            y=y,
            ttl=ttl,
            born=time.time(),
        )
        
        self.cards.append(card)
        return card
    
    def remove_card(self, card_id: str):
        """Remove a card by ID."""
        self.cards = [c for c in self.cards if c.id != card_id]
    
    def update(self, now: float, dt: float):
        """Update all cards (animation, physics, expiration).
        
        Args:
            now: Current time (seconds)
            dt: Delta time (seconds)
        """
        # Update animation (fade in over 0.3s)
        for card in self.cards:
            age = card.age(now)
            if age < 0.3:
                # Ease-out cubic: 1 - (1-t)^3
                t = age / 0.3
                card.opacity = 1 - (1 - t) ** 3
                card.scale = 0.8 + 0.2 * card.opacity
            else:
                card.opacity = 1.0
                card.scale = 1.0
            
            # Physics: inertia
            if not card.held and (abs(card.vx) > 0.001 or abs(card.vy) > 0.001):
                card.x += card.vx * dt
                card.y += card.vy * dt
                card.vx *= 0.9  # Damping
                card.vy *= 0.9
                
                # Clamp to screen
                card.x = max(0, min(1 - card.w, card.x))
                card.y = max(0, min(1 - card.h, card.y))
        
        # Remove expired cards
        self.cards = [c for c in self.cards if not c.is_expired(now)]
    
    def grab_card(self, card_id: str) -> HoloCard | None:
        """Mark card as held."""
        for card in self.cards:
            if card.id == card_id:
                card.held = True
                return card
        return None
    
    def release_card(self, card_id: str, vx: float, vy: float) -> bool:
        """Release card and check if it should be thrown away.
        
        Args:
            card_id: Card ID
            vx, vy: Release velocity
            
        Returns:
            True if card was thrown away (should remove)
        """
        for card in self.cards:
            if card.id == card_id:
                card.held = False
                
                if card.should_remove_by_throw(vx, vy):
                    self.remove_card(card_id)
                    return True
                else:
                    card.vx = vx
                    card.vy = vy
                    return False
        return False
    
    def pin_card(self, card_id: str, pinned: bool = True):
        """Pin/unpin a card (makes it immune to expiration)."""
        for card in self.cards:
            if card.id == card_id:
                card.pinned = pinned
                card.ttl = None if pinned else 10.0
                return
    
    def get_card_at(self, x: float, y: float, W: int, H: int) -> HoloCard | None:
        """Find topmost card at screen position (x, y)."""
        for card in reversed(self.cards):  # Top-down (last added = top)
            x1, y1, x2, y2 = card.screen_rect(W, H)
            if x1 <= x <= x2 and y1 <= y <= y2:
                return card
        return None
    
    def clear_all(self):
        """Remove all cards."""
        self.cards.clear()
    
    def dump(self) -> str:
        """Debug: print all cards."""
        lines = [f"Cards ({len(self.cards)}):"]
        for card in self.cards:
            pinned = " [PINNED]" if card.pinned else ""
            lines.append(f"  {card.id}: {card.title} @ ({card.x:.2f}, {card.y:.2f}){pinned}")
        return "\n".join(lines)
