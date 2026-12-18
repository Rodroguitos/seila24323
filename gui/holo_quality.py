"""Quality presets and adaptive tracking resolution for Holo."""

from dataclasses import dataclass


@dataclass(frozen=True)
class QualityPreset:
    name: str
    tracking_width: int
    max_hands: int
    target_fps: int
    render_interval_ms: int
    min_cutoff: float
    beta: float


PRESETS = {
    "low": QualityPreset("Low", 480, 1, 30, 33, 1.0, 0.035),
    "medium": QualityPreset("Medium", 640, 2, 45, 22, 1.2, 0.04),
    "high": QualityPreset("High", 960, 2, 60, 16, 1.4, 0.045),
    "ultra": QualityPreset("Ultra", 1280, 2, 60, 16, 1.6, 0.05),
}


def get_preset(name: str) -> QualityPreset:
    """Return a named preset, defaulting safely to Medium."""
    return PRESETS.get(str(name).strip().lower(), PRESETS["medium"])


class AdaptiveResolution:
    """Reduce tracking width under sustained load and recover gradually."""

    def __init__(self, base_width: int, min_width: int = 320, step: int = 160,
                 low_fps: float = 24.0, high_fps: float = 38.0,
                 sample_window: int = 30, cooldown: int = 90):
        self.base_width = max(1, int(base_width))
        self.min_width = min(self.base_width, max(1, int(min_width)))
        self.step = max(1, int(step))
        self.low_fps = float(low_fps)
        self.high_fps = float(high_fps)
        self.sample_window = max(1, int(sample_window))
        self.cooldown = max(0, int(cooldown))
        self.width = self.base_width
        self._fps_total = 0.0
        self._samples = 0
        self._cooldown_left = 0

    def update(self, fps: float) -> int:
        """Observe one FPS sample and return the current tracking width."""
        if fps <= 0:
            return self.width
        self._fps_total += float(fps)
        self._samples += 1
        if self._samples < self.sample_window:
            return self.width

        average = self._fps_total / self._samples
        self._fps_total = 0.0
        self._samples = 0
        if self._cooldown_left:
            self._cooldown_left = max(0, self._cooldown_left - self.sample_window)
            return self.width

        if average < self.low_fps and self.width > self.min_width:
            self.width = max(self.min_width, self.width - self.step)
            self._cooldown_left = self.cooldown
        elif average > self.high_fps and self.width < self.base_width:
            self.width = min(self.base_width, self.width + self.step)
            self._cooldown_left = self.cooldown
        return self.width
