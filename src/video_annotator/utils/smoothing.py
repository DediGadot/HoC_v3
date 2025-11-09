"""
One Euro Filter for Signal Smoothing

This module implements the One Euro Filter, a simple and effective algorithm
for real-time smoothing of noisy signals. It's particularly useful for reducing
jitter in bounding box coordinates while maintaining responsiveness.

Third-party packages:
- numpy: https://numpy.org/doc/stable/

Sample input: Noisy time-series signal (e.g., bbox coordinates)
Expected output: Smoothed signal with reduced jitter

References:
- Casiez, G., Roussel, N., & Vogel, D. (2012). 1€ filter: a simple speed-based
  low-pass filter for noisy input in interactive systems.
  https://cristal.univ-lille.fr/~casiez/1euro/
"""

import math
from typing import List, Dict, Any
import numpy as np

from loguru import logger


class OneEuroFilter:
    """
    One Euro Filter for smooth signal processing.

    The One Euro Filter is a low-pass filter with adaptive cutoff frequency
    that depends on the speed of the signal. It provides smooth results with
    minimal lag for both slow and fast movements.

    Parameters:
        min_cutoff: Minimum cutoff frequency (Hz). Lower = smoother but more lag.
        beta: Speed coefficient. Higher = more responsive to rapid changes.
        d_cutoff: Cutoff frequency for derivative (Hz).

    Attributes:
        x_prev: Previous filtered value
        dx_prev: Previous filtered derivative
        t_prev: Previous timestamp

    Example:
        >>> filter = OneEuroFilter(min_cutoff=1.0, beta=0.007)
        >>> smoothed_values = [filter(x, t) for x, t in zip(noisy_signal, timestamps)]
    """

    def __init__(
        self,
        min_cutoff: float = 1.0,
        beta: float = 0.007,
        d_cutoff: float = 1.0
    ):
        """
        Initialize One Euro Filter.

        Args:
            min_cutoff: Minimum cutoff frequency (default: 1.0 Hz)
            beta: Speed coefficient (default: 0.007)
            d_cutoff: Derivative cutoff frequency (default: 1.0 Hz)
        """
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff

        # Internal state
        self.x_prev = None
        self.dx_prev = 0.0
        self.t_prev = None

    def __call__(self, x: float, t: float) -> float:
        """
        Filter a new value.

        Args:
            x: New signal value
            t: Timestamp (seconds)

        Returns:
            float: Filtered value
        """
        # First value - no filtering
        if self.x_prev is None:
            self.x_prev = x
            self.t_prev = t
            return x

        # Compute time delta
        dt = t - self.t_prev

        # Guard against zero or negative dt
        if dt <= 0:
            logger.warning(f"Invalid time delta: {dt} (t={t}, t_prev={self.t_prev})")
            return self.x_prev

        # Estimate velocity (derivative)
        dx = (x - self.x_prev) / dt

        # Smooth derivative
        alpha_d = self._alpha(dt, self.d_cutoff)
        dx_hat = self._smooth(dx, self.dx_prev, alpha_d)

        # Compute adaptive cutoff frequency
        # Cutoff increases with speed, making filter more responsive
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)

        # Smooth signal with adaptive cutoff
        alpha = self._alpha(dt, cutoff)
        x_hat = self._smooth(x, self.x_prev, alpha)

        # Update internal state
        self.x_prev = x_hat
        self.dx_prev = dx_hat
        self.t_prev = t

        return x_hat

    def reset(self):
        """Reset filter state (useful when tracking is lost)."""
        self.x_prev = None
        self.dx_prev = 0.0
        self.t_prev = None

    @staticmethod
    def _smooth(x: float, x_prev: float, alpha: float) -> float:
        """
        Exponential smoothing.

        Args:
            x: Current value
            x_prev: Previous filtered value
            alpha: Smoothing factor (0 = keep old, 1 = use new)

        Returns:
            float: Smoothed value
        """
        return alpha * x + (1.0 - alpha) * x_prev

    @staticmethod
    def _alpha(dt: float, cutoff: float) -> float:
        """
        Compute smoothing factor from cutoff frequency.

        Args:
            dt: Time delta (seconds)
            cutoff: Cutoff frequency (Hz)

        Returns:
            float: Alpha (smoothing factor)
        """
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)


class BBoxSmoother:
    """
    Smooth bounding box coordinates using One Euro Filter.

    This class applies a One Euro Filter to each coordinate of a bounding box
    independently, reducing jitter while maintaining responsiveness to actual
    object movement.

    Example:
        >>> smoother = BBoxSmoother()
        >>> for bbox, timestamp in zip(detections, timestamps):
        ...     smoothed = smoother.smooth(bbox, timestamp)
        ...     print(f"Smoothed: {smoothed}")
    """

    def __init__(
        self,
        min_cutoff: float = 1.0,
        beta: float = 0.007,
        d_cutoff: float = 1.0
    ):
        """
        Initialize BBox smoother.

        Args:
            min_cutoff: Minimum cutoff frequency (Hz)
            beta: Speed coefficient
            d_cutoff: Derivative cutoff frequency (Hz)
        """
        self.filters = {
            'x1': OneEuroFilter(min_cutoff, beta, d_cutoff),
            'y1': OneEuroFilter(min_cutoff, beta, d_cutoff),
            'x2': OneEuroFilter(min_cutoff, beta, d_cutoff),
            'y2': OneEuroFilter(min_cutoff, beta, d_cutoff)
        }

    def smooth(self, bbox: List[float], timestamp: float) -> List[float]:
        """
        Smooth bounding box coordinates.

        Args:
            bbox: Bounding box [x1, y1, x2, y2]
            timestamp: Timestamp (seconds)

        Returns:
            list: Smoothed bbox [x1, y1, x2, y2]
        """
        if len(bbox) != 4:
            raise ValueError(f"Expected bbox with 4 coordinates, got {len(bbox)}")

        x1, y1, x2, y2 = bbox

        smoothed = [
            self.filters['x1'](x1, timestamp),
            self.filters['y1'](y1, timestamp),
            self.filters['x2'](x2, timestamp),
            self.filters['y2'](y2, timestamp)
        ]

        return smoothed

    def reset(self):
        """Reset all filters (e.g., when object tracking is lost)."""
        for filter in self.filters.values():
            filter.reset()


def compute_jitter(signal: np.ndarray) -> float:
    """
    Compute jitter (variance of second derivative).

    Jitter measures the smoothness of a signal. Lower jitter means smoother signal.

    Args:
        signal: 1D numpy array

    Returns:
        float: Jitter value (variance of acceleration)
    """
    if len(signal) < 3:
        return 0.0

    # Compute second derivative (acceleration)
    velocity = np.diff(signal)
    acceleration = np.diff(velocity)

    # Jitter is variance of acceleration
    jitter = np.var(acceleration)

    return float(jitter)


if __name__ == "__main__":
    """
    Validation: Test One Euro Filter with noisy synthetic data.
    """
    import sys
    from .log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("One Euro Filter Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Basic filter initialization
        total_tests += 1
        logger.info("\n[Test 1] Testing filter initialization...")

        filter1 = OneEuroFilter()
        if filter1.min_cutoff != 1.0 or filter1.beta != 0.007 or filter1.d_cutoff != 1.0:
            all_validation_failures.append(
                "Test 1: Default parameters not set correctly"
            )
        else:
            logger.success("✓ Filter initialized with default parameters")

        # Test 2: Smooth sine wave with noise
        total_tests += 1
        logger.info("\n[Test 2] Testing filter on noisy sine wave...")

        # Generate clean sine wave
        t = np.linspace(0, 10, 300)  # 10 seconds, 30 FPS
        clean_signal = 100.0 * np.sin(2 * np.pi * 0.5 * t)  # 0.5 Hz sine

        # Add noise
        np.random.seed(42)  # For reproducibility
        noise = np.random.normal(0, 10.0, len(t))  # Gaussian noise
        noisy_signal = clean_signal + noise

        # Filter signal
        filter2 = OneEuroFilter(min_cutoff=1.0, beta=0.007, d_cutoff=1.0)
        filtered_signal = np.array([filter2(s, ti) for s, ti in zip(noisy_signal, t)])

        # Compute jitter reduction
        jitter_noisy = compute_jitter(noisy_signal)
        jitter_filtered = compute_jitter(filtered_signal)
        jitter_reduction = (1.0 - jitter_filtered / jitter_noisy) * 100

        logger.info(f"  Noisy signal jitter: {jitter_noisy:.2f}")
        logger.info(f"  Filtered signal jitter: {jitter_filtered:.2f}")
        logger.info(f"  Jitter reduction: {jitter_reduction:.1f}%")

        if jitter_reduction < 50.0:  # Expect at least 50% reduction
            all_validation_failures.append(
                f"Test 2: Insufficient jitter reduction ({jitter_reduction:.1f}%), expected >50%"
            )
        else:
            logger.success(f"✓ Jitter reduced by {jitter_reduction:.1f}%")

        # Test 3: BBoxSmoother
        total_tests += 1
        logger.info("\n[Test 3] Testing BBoxSmoother...")

        smoother = BBoxSmoother()

        # Simulate jittery bbox sequence
        bbox_sequence = []
        timestamps = np.linspace(0, 3, 90)  # 3 seconds @ 30 FPS

        for ti in timestamps:
            # Object moving diagonally with noise
            x1 = 100 + 50 * ti + np.random.normal(0, 2)
            y1 = 100 + 30 * ti + np.random.normal(0, 2)
            x2 = 200 + 50 * ti + np.random.normal(0, 2)
            y2 = 200 + 30 * ti + np.random.normal(0, 2)
            bbox_sequence.append([x1, y1, x2, y2])

        # Smooth bbox sequence
        smoothed_sequence = []
        for bbox, timestamp in zip(bbox_sequence, timestamps):
            smoothed = smoother.smooth(bbox, timestamp)
            smoothed_sequence.append(smoothed)

        # Compute jitter for x1 coordinate
        x1_noisy = np.array([b[0] for b in bbox_sequence])
        x1_smoothed = np.array([b[0] for b in smoothed_sequence])

        jitter_bbox_noisy = compute_jitter(x1_noisy)
        jitter_bbox_smoothed = compute_jitter(x1_smoothed)
        bbox_jitter_reduction = (1.0 - jitter_bbox_smoothed / jitter_bbox_noisy) * 100

        logger.info(f"  BBox jitter (noisy): {jitter_bbox_noisy:.2f}")
        logger.info(f"  BBox jitter (smoothed): {jitter_bbox_smoothed:.2f}")
        logger.info(f"  BBox jitter reduction: {bbox_jitter_reduction:.1f}%")

        if bbox_jitter_reduction < 50.0:
            all_validation_failures.append(
                f"Test 3: Insufficient bbox jitter reduction ({bbox_jitter_reduction:.1f}%)"
            )
        else:
            logger.success(f"✓ BBox jitter reduced by {bbox_jitter_reduction:.1f}%")

        # Test 4: Reset functionality
        total_tests += 1
        logger.info("\n[Test 4] Testing filter reset...")

        filter3 = OneEuroFilter()
        filter3(10.0, 1.0)
        filter3(20.0, 2.0)

        # Check state is set
        if filter3.x_prev is None or filter3.t_prev is None:
            all_validation_failures.append("Test 4: Filter state not set after filtering")
        else:
            # Reset
            filter3.reset()

            # Check state is cleared
            if filter3.x_prev is not None or filter3.t_prev is not None:
                all_validation_failures.append("Test 4: Filter state not cleared after reset")
            else:
                logger.success("✓ Filter reset works correctly")

        # Test 5: Edge cases
        total_tests += 1
        logger.info("\n[Test 5] Testing edge cases...")

        filter4 = OneEuroFilter()

        # Test with identical timestamps (should return previous value)
        val1 = filter4(10.0, 1.0)
        val2 = filter4(20.0, 1.0)  # Same timestamp

        if val2 != val1:
            all_validation_failures.append(
                f"Test 5: Expected same value for identical timestamp, got {val2} != {val1}"
            )
        else:
            logger.success("✓ Edge case: identical timestamps handled correctly")

        # Test 6: Signal lag measurement
        total_tests += 1
        logger.info("\n[Test 6] Testing signal lag...")

        # Generate step function
        t_step = np.linspace(0, 2, 60)
        step_signal = np.where(t_step < 1.0, 100.0, 200.0)

        # Filter
        filter5 = OneEuroFilter(min_cutoff=1.0, beta=0.007)
        filtered_step = np.array([filter5(s, ti) for s, ti in zip(step_signal, t_step)])

        # Find where filtered signal reaches 50% of step (150.0)
        step_idx = np.argmax(step_signal > 150.0)  # Step occurs here
        response_idx = np.argmax(filtered_step > 150.0)  # Filter responds here
        lag_frames = response_idx - step_idx

        logger.info(f"  Step occurs at frame: {step_idx}")
        logger.info(f"  Filter responds at frame: {response_idx}")
        logger.info(f"  Lag: {lag_frames} frames")

        if lag_frames > 10:  # Expect reasonable responsiveness
            all_validation_failures.append(
                f"Test 6: Excessive lag ({lag_frames} frames), expected <10"
            )
        else:
            logger.success(f"✓ Lag is acceptable ({lag_frames} frames)")

    except Exception as e:
        all_validation_failures.append(f"Unexpected error: {e}")
        logger.exception("Validation encountered an exception")

    # Final validation result
    logger.info("\n" + "=" * 70)
    if all_validation_failures:
        logger.error(
            f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:"
        )
        for failure in all_validation_failures:
            logger.error(f"  - {failure}")
        logger.info("=" * 70)
        sys.exit(1)
    else:
        logger.success(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        logger.success("One Euro Filter is validated and ready for Stage 2 integration")
        logger.info("=" * 70)
        sys.exit(0)
