"""One Euro filter for hand landmark smoothing in Holo mode.
Filters hand landmarks from MediaPipe to reduce jitter while preserving fast movements.
"""

import math
import numpy as np


class OneEuro:
    """Smooth 1D or ND signals with adaptive filtering.
    
    Attributes:
        min_cutoff: Minimum frequency cutoff (Hz). Lower = more smoothing when stationary.
        beta: Velocity influence. Higher = less lag during movement.
        d_cutoff: Derivative cutoff frequency (Hz).
    """
    
    def __init__(self, min_cutoff=1.2, beta=0.04, d_cutoff=1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.x = None
        self.dx = None
        self.t = None
    
    @staticmethod
    def _alpha(cutoff, dt):
        """Compute alpha for exponential smoothing from cutoff frequency and dt."""
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)
    
    def reset(self):
        """Reset filter state."""
        self.x = self.dx = self.t = None
    
    def __call__(self, x, t):
        """Filter signal x at time t (in seconds).
        
        Args:
            x: Scalar or numpy array to filter
            t: Current time in seconds
            
        Returns:
            Filtered value (same shape as x)
        """
        x = np.asarray(x, dtype=float)
        
        # Initialize on first call
        if self.x is None:
            self.x = x.copy()
            self.dx = np.zeros_like(x)
            self.t = t
            return x.copy()
        
        # Compute dt (clamp to avoid division issues)
        dt = max(t - self.t, 1e-3)
        
        # Estimate velocity
        dx = (x - self.x) / dt
        
        # Filter the derivative
        a_d = self._alpha(self.d_cutoff, dt)
        self.dx = a_d * dx + (1.0 - a_d) * self.dx
        
        # Adaptive cutoff: higher velocity → higher cutoff (less smoothing)
        cutoff = self.min_cutoff + self.beta * np.abs(self.dx)
        
        # Filter the signal
        a = self._alpha(cutoff, dt)
        self.x = a * x + (1.0 - a) * self.x
        
        self.t = t
        return self.x.copy()


class HandLandmarkFilter:
    """Filter for 21-point hand landmarks from MediaPipe Hand Landmarker.
    
    Maintains separate OneEuro filters for each hand to smooth tracking.
    """
    
    def __init__(self, num_hands=2, min_cutoff=1.2, beta=0.04, d_cutoff=1.0):
        """Initialize filters for multiple hands.
        
        Args:
            num_hands: Number of hands to track
            min_cutoff: One Euro min_cutoff parameter
            beta: One Euro beta parameter
            d_cutoff: One Euro d_cutoff parameter
        """
        self.filters = [
            OneEuro(min_cutoff=min_cutoff, beta=beta, d_cutoff=d_cutoff)
            for _ in range(num_hands)
        ]
        self.prev_count = 0
    
    def filter_landmarks(self, landmarks_per_hand, t):
        """Apply One Euro filter to hand landmarks.
        
        Args:
            landmarks_per_hand: List of hand landmark arrays, each shape (21, 2) or (21, 3)
            t: Current time in seconds
            
        Returns:
            List of filtered landmark arrays (same shapes as input)
        """
        # If hand count changed, reset filters (hands may have switched order)
        if len(landmarks_per_hand) != self.prev_count:
            for f in self.filters:
                f.reset()
            self.prev_count = len(landmarks_per_hand)
        
        # Filter each hand
        filtered = []
        for i, landmarks in enumerate(landmarks_per_hand):
            if i < len(self.filters):
                # landmarks shape: (21, 2) or (21, 3)
                filtered_hand = self.filters[i](np.array(landmarks, dtype=float), t)
                filtered.append(filtered_hand)
            else:
                filtered.append(np.array(landmarks, dtype=float))
        
        return filtered
    
    def reset(self):
        """Reset all filters."""
        for f in self.filters:
            f.reset()
        self.prev_count = 0
