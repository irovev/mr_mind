"""Easing functions, color blending, and particle effects for 60 FPS Canvas animations."""

from __future__ import annotations

from dataclasses import dataclass
import math
import random


def clamp01(value: float) -> float:
    if value < 0.0:
        return 0.0
    if value > 1.0:
        return 1.0
    return value


def ease_out_cubic(t: float) -> float:
    t = clamp01(t)
    inv = 1.0 - t
    return 1.0 - inv * inv * inv


def ease_out_back(t: float) -> float:
    """Overshoot spring easing ideal for peg pop-in animations."""
    t = clamp01(t)
    c1 = 1.70158
    c3 = c1 + 1.0
    x = t - 1.0
    return 1.0 + c3 * (x * x * x) + c1 * (x * x)


def pulse_sine(elapsed_s: float, speed: float = 3.2) -> float:
    """Smooth 0..1 oscillation for glowing active slot rings."""
    return 0.5 + 0.5 * math.sin(elapsed_s * speed)


_BLEND_CACHE: dict[tuple[str, str, int], str] = {}


def blend_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
    """Simulate alpha blending of `fg_hex` over `bg_hex` for Tkinter Canvas."""
    alpha_bucket = int(clamp01(alpha) * 100)
    key = (fg_hex, bg_hex, alpha_bucket)
    cached = _BLEND_CACHE.get(key)
    if cached is not None:
        return cached

    a = alpha_bucket / 100.0
    inv = 1.0 - a

    fg_r = int(fg_hex[1:3], 16)
    fg_g = int(fg_hex[3:5], 16)
    fg_b = int(fg_hex[5:7], 16)

    bg_r = int(bg_hex[1:3], 16)
    bg_g = int(bg_hex[3:5], 16)
    bg_b = int(bg_hex[5:7], 16)

    r = int(fg_r * a + bg_r * inv)
    g = int(fg_g * a + bg_g * inv)
    b = int(fg_b * a + bg_b * inv)

    result = f"#{r:02x}{g:02x}{b:02x}"
    if len(_BLEND_CACHE) > 2048:
        _BLEND_CACHE.clear()
    _BLEND_CACHE[key] = result
    return result


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    color: str
    age: float
    lifetime: float


class ParticleSystem:
    """Lightweight neon confetti burst for victory celebrations."""

    def __init__(self) -> None:
        self.particles: list[Particle] = []

    def clear(self) -> None:
        self.particles.clear()

    def emit_burst(
        self,
        cx: float,
        cy: float,
        colors: list[str],
        count: int = 56,
    ) -> None:
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(110.0, 420.0)
            self.particles.append(
                Particle(
                    x=cx + random.uniform(-24.0, 24.0),
                    y=cy + random.uniform(-16.0, 16.0),
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed - random.uniform(60.0, 150.0),
                    radius=random.uniform(2.5, 5.5),
                    color=random.choice(colors),
                    age=0.0,
                    lifetime=random.uniform(1.1, 2.2),
                )
            )

    def update(self, dt: float) -> None:
        alive: list[Particle] = []
        for p in self.particles:
            p.age += dt
            if p.age >= p.lifetime:
                continue
            p.vy += 420.0 * dt  # subtle gravity
            p.vx *= 0.985
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive.append(p)
        self.particles = alive

    def draw(self, canvas, bg_hex: str) -> None:
        for p in self.particles:
            remaining = max(0.0, 1.0 - p.age / p.lifetime)
            fill = blend_hex(p.color, bg_hex, remaining)
            halo = blend_hex(p.color, bg_hex, remaining * 0.35)
            r = p.radius * (0.5 + 0.5 * remaining)
            canvas.create_oval(
                p.x - r * 1.9,
                p.y - r * 1.9,
                p.x + r * 1.9,
                p.y + r * 1.9,
                fill=halo,
                outline="",
            )
            canvas.create_oval(
                p.x - r,
                p.y - r,
                p.x + r,
                p.y + r,
                fill=fill,
                outline="",
            )
