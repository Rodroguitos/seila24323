"""gui/holo_fx.py — Visual effects system (particles, explosions, glitch).

Effects are lightweight and rendered as geometric shapes with opacity/motion.
Used for grab feedback, explosions, draw trails, etc.
"""

from dataclasses import dataclass, field
from enum import Enum
import math
import time


class FXType(Enum):
    """Effect types."""

    BURST = "burst"
    STEP = "step"
    DRAW = "draw"
    GLITCH = "glitch"
    RIPPLE = "ripple"


@dataclass
class Particle:
    """A single moving or fading particle."""

    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    lifetime: float = 1.0
    born: float = field(default_factory=time.time)
    size: float = 5.0
    color: tuple = (0, 255, 255)

    def age(self) -> float:
        return time.time() - self.born

    def opacity(self) -> float:
        if math.isinf(self.lifetime):
            return 1.0
        return max(0.0, 1.0 - self.age() / max(self.lifetime, 1e-6))

    def alive(self) -> bool:
        return self.age() < self.lifetime

    def update(self, dt: float):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 200 * dt


@dataclass
class Effect:
    """A visual effect and its particles."""

    type: FXType
    x: float
    y: float
    lifetime: float = 1.0
    born: float = field(default_factory=time.time)
    particles: list[Particle] = field(default_factory=list)
    color: tuple = (0, 255, 255)

    def age(self) -> float:
        return time.time() - self.born

    def alive(self) -> bool:
        if self.type == FXType.DRAW:
            return True
        if self.type == FXType.GLITCH:
            return self.age() < self.lifetime
        return self.age() < self.lifetime and any(p.alive() for p in self.particles)

    def opacity(self) -> float:
        if math.isinf(self.lifetime):
            return 1.0
        return max(0.0, 1.0 - self.age() / max(self.lifetime, 1e-6))


class FXSystem:
    """Creates, updates, and renders lightweight visual effects."""

    def __init__(self):
        self.effects: list[Effect] = []

    def burst(self, x: float, y: float, count: int = 20, speed: float = 500,
              color: tuple = (0, 255, 255)):
        effect = Effect(FXType.BURST, x, y, lifetime=0.8, color=color)
        count = max(0, int(count))
        for i in range(count):
            angle = (2 * math.pi * i) / count
            effect.particles.append(Particle(
                x=x,
                y=y,
                vx=math.cos(angle) * speed,
                vy=math.sin(angle) * speed,
                lifetime=0.8,
                size=4,
                color=color,
            ))
        self.effects.append(effect)

    def step(self, x: float, y: float, size: float = 20,
             color: tuple = (0, 255, 255), lifetime: float = 0.3):
        effect = Effect(FXType.STEP, x, y, lifetime=lifetime, color=color)
        effect.particles.append(Particle(
            x=x, y=y, lifetime=lifetime, size=size, color=color,
        ))
        self.effects.append(effect)

    def draw_trail(self, x: float, y: float, size: float = 3,
                   color: tuple = (0, 255, 255)):
        draw_effect = next(
            (effect for effect in self.effects if effect.type == FXType.DRAW),
            None,
        )
        if draw_effect is None:
            draw_effect = Effect(
                FXType.DRAW, x, y, lifetime=float("inf"), color=color,
            )
            self.effects.append(draw_effect)
        draw_effect.particles.append(Particle(
            x=x, y=y, lifetime=2.0, size=size, color=color,
        ))

    def clear_trail(self):
        self.effects = [effect for effect in self.effects if effect.type != FXType.DRAW]

    def glitch(self, x: float, y: float, strength: float = 10,
               color: tuple = (255, 0, 255)):
        self.effects.append(Effect(
            FXType.GLITCH, x, y, lifetime=0.1, color=color,
        ))

    def ripple(self, x: float, y: float, speed: float = 300,
               color: tuple = (0, 255, 255)):
        self.effects.append(Effect(
            FXType.RIPPLE, x, y, lifetime=0.5, color=color,
        ))

    def update(self, dt: float):
        for effect in self.effects:
            for particle in effect.particles:
                if particle.alive():
                    particle.update(dt)
        self.effects = [effect for effect in self.effects if effect.alive()]

    def render(self, painter, W: int, H: int):
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QColor, QPen

        for effect in self.effects:
            painter.setOpacity(effect.opacity())
            if effect.type == FXType.RIPPLE:
                radius = effect.age() / max(effect.lifetime, 1e-6) * 150
                painter.setPen(QPen(QColor(*effect.color), 2))
                painter.drawEllipse(
                    int(effect.x - radius), int(effect.y - radius),
                    int(radius * 2), int(radius * 2),
                )
            elif effect.type == FXType.GLITCH:
                painter.setPen(QPen(QColor(*effect.color), 2))
                for i in range(5):
                    dx = (hash((effect, i)) % 20) - 10
                    painter.drawRect(
                        int(effect.x - 20 + dx),
                        int(effect.y - 10 + i * 5),
                        40,
                        3,
                    )
            else:
                for particle in effect.particles:
                    if not particle.alive():
                        continue
                    painter.setOpacity(effect.opacity() * particle.opacity())
                    painter.setPen(QPen(QColor(*particle.color), 1))
                    painter.setBrush(QColor(*particle.color))
                    painter.drawEllipse(
                        int(particle.x - particle.size / 2),
                        int(particle.y - particle.size / 2),
                        int(particle.size),
                        int(particle.size),
                    )
        painter.setOpacity(1.0)
