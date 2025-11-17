"""
Animated Arrow Generation for Video Overlays

This module generates professional animated arrows using Bézier curves
with smooth easing functions. Arrows can point to objects, track movement,
and include text labels.

Third-party packages:
- PIL (Pillow): https://pillow.readthedocs.io/
- numpy: https://numpy.org/doc/

Sample input: Start/end positions, duration, animation type
Expected output: Sequence of arrow images as numpy arrays
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from typing import List, Tuple, Optional
from pathlib import Path

from loguru import logger


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """
    Convert hex color to RGB tuple.

    Args:
        hex_color: Hex color string (e.g., "#FF6B6B" or "FF6B6B")

    Returns:
        tuple: (R, G, B) values (0-255)

    Example:
        >>> hex_to_rgb("#FF6B6B")
        (255, 107, 107)
    """
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    """
    Convert hex color to RGBA tuple.

    Args:
        hex_color: Hex color string
        alpha: Alpha value (0-255), default 255 (opaque)

    Returns:
        tuple: (R, G, B, A) values (0-255)
    """
    r, g, b = hex_to_rgb(hex_color)
    return (r, g, b, alpha)


class ArrowGenerator:
    """
    Generate animated arrows with Bézier curves and easing functions.

    This class creates professional-looking animated arrows that can
    point to objects, show motion, or indicate important areas. Arrows
    use smooth Bézier curve paths and customizable easing functions.

    Attributes:
        color: Arrow color (hex string)
        width: Arrow line width in pixels
        head_size: Arrowhead size in pixels

    Example:
        >>> gen = ArrowGenerator(color="#FF6B6B", width=5)
        >>> frames = gen.generate_arrow_sequence(
        ...     start_pos=(100, 100),
        ...     end_pos=(400, 300),
        ...     duration_frames=30,
        ...     image_size=(1920, 1080)
        ... )
        >>> print(f"Generated {len(frames)} arrow frames")
    """

    def __init__(
        self,
        color: str = "#FF6B6B",
        width: int = 5,
        head_size: int = 20
    ):
        """
        Initialize arrow generator.

        Args:
            color: Arrow color as hex string (e.g., "#FF6B6B")
            width: Line width in pixels
            head_size: Arrowhead size in pixels
        """
        self.color = color
        self.color_rgb = hex_to_rgb(color)
        self.color_rgba = hex_to_rgba(color)
        self.width = width
        self.head_size = head_size

        logger.debug(
            f"Arrow generator initialized: color={color}, "
            f"width={width}px, head_size={head_size}px"
        )

    def generate_arrow_sequence(
        self,
        start_pos: Tuple[int, int],
        end_pos: Tuple[int, int],
        duration_frames: int,
        image_size: Tuple[int, int],
        animation: str = "bezier_ease_in_out",
        control_point_offset: int = -50,
        color: Optional[str] = None
    ) -> List[np.ndarray]:
        """
        Generate animated arrow sequence.

        Creates a sequence of arrow images that animate from start to end
        position using a smooth Bézier curve path.

        Args:
            start_pos: Starting position (x, y)
            end_pos: Ending position (x, y)
            duration_frames: Number of frames for animation
            image_size: Image size (width, height)
            animation: Animation type (linear, ease_in_out_cubic, bezier_ease_in_out)
            control_point_offset: Offset for Bézier control point (negative = above)

        Returns:
            list: Sequence of arrow images as numpy arrays (RGBA)

        Example:
            >>> frames = gen.generate_arrow_sequence(
            ...     start_pos=(100, 100),
            ...     end_pos=(400, 300),
            ...     duration_frames=30,
            ...     image_size=(1920, 1080),
            ...     animation="bezier_ease_in_out"
            ... )
        """
        logger.debug(
            f"Generating arrow: {start_pos} → {end_pos}, "
            f"{duration_frames} frames, {animation}"
        )

        frames = []
        color_rgba = self._resolve_color(color)

        for t in range(duration_frames):
            # Calculate animation progress (0.0 to 1.0)
            progress = t / max(duration_frames - 1, 1)

            # Apply easing function
            eased_progress = self._easing_function(progress, animation)

            # Calculate current arrow endpoint using Bézier curve
            current_end = self._interpolate_bezier(
                start_pos,
                end_pos,
                eased_progress,
                control_point_offset
            )

            # Create arrow image
            img = self._create_arrow_image(
                start_pos,
                current_end,
                image_size,
                color_rgba
            )

            # Convert to numpy array
            frames.append(np.array(img))

        logger.debug(f"Generated {len(frames)} arrow frames")

        return frames

    def generate_static_arrow(
        self,
        start_pos: Tuple[int, int],
        end_pos: Tuple[int, int],
        image_size: Tuple[int, int],
        color: Optional[str] = None
    ) -> np.ndarray:
        """
        Generate a static arrow (single frame).

        Args:
            start_pos: Arrow start position (x, y)
            end_pos: Arrow end position (x, y)
            image_size: Image size (width, height)

        Returns:
            numpy array: Arrow image (RGBA)
        """
        color_rgba = self._resolve_color(color)
        img = self._create_arrow_image(start_pos, end_pos, image_size, color_rgba)
        return np.array(img)

    def _easing_function(self, t: float, animation_type: str) -> float:
        """
        Apply easing function to animation progress.

        Args:
            t: Progress value (0.0 to 1.0)
            animation_type: Type of easing

        Returns:
            float: Eased progress value (0.0 to 1.0)
        """
        if animation_type == "linear":
            return t

        elif animation_type == "ease_in_out_cubic":
            # Cubic ease-in-out
            if t < 0.5:
                return 4 * t ** 3
            else:
                return 1 - (-2 * t + 2) ** 3 / 2

        elif animation_type == "bezier_ease_in_out":
            # Cubic Bézier approximation (similar to CSS ease-in-out)
            return 3 * t ** 2 - 2 * t ** 3

        elif animation_type == "ease_out_back":
            # Slight overshoot for emphasis
            c1 = 1.70158
            c3 = c1 + 1
            return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2

        else:
            logger.warning(f"Unknown animation type '{animation_type}', using linear")
            return t

    def _interpolate_bezier(
        self,
        start: Tuple[int, int],
        end: Tuple[int, int],
        t: float,
        control_offset: int = -50
    ) -> Tuple[int, int]:
        """
        Quadratic Bézier curve interpolation.

        Creates a smooth curve path between start and end points
        using a control point offset from the midpoint.

        Args:
            start: Start position (x, y)
            end: End position (x, y)
            t: Progress value (0.0 to 1.0)
            control_offset: Y-offset for control point (negative = above)

        Returns:
            tuple: Interpolated position (x, y)
        """
        # Calculate control point (midpoint with offset)
        mid_x = (start[0] + end[0]) / 2
        mid_y = (start[1] + end[1]) / 2 + control_offset

        control = (mid_x, mid_y)

        # Quadratic Bézier formula: B(t) = (1-t)²P₀ + 2(1-t)tP₁ + t²P₂
        x = (1 - t) ** 2 * start[0] + 2 * (1 - t) * t * control[0] + t ** 2 * end[0]
        y = (1 - t) ** 2 * start[1] + 2 * (1 - t) * t * control[1] + t ** 2 * end[1]

        return (int(x), int(y))

    def _create_arrow_image(
        self,
        start: Tuple[int, int],
        end: Tuple[int, int],
        image_size: Tuple[int, int],
        color_rgba: Tuple[int, int, int, int]
    ) -> Image.Image:
        """
        Create a single arrow image.

        Args:
            start: Arrow start position (x, y)
            end: Arrow end position (x, y)
            image_size: Image size (width, height)

        Returns:
            PIL Image: Arrow image with transparency (RGBA)
        """
        # Create transparent image
        img = Image.new('RGBA', image_size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Draw arrow shaft (line)
        draw.line([start, end], fill=color_rgba, width=self.width)

        # Draw arrowhead
        self._draw_arrowhead(draw, start, end, color_rgba)

        return img

    def _draw_arrowhead(
        self,
        draw: ImageDraw.ImageDraw,
        start: Tuple[int, int],
        end: Tuple[int, int],
        color_rgba: Tuple[int, int, int, int]
    ):
        """
        Draw arrowhead at the end of the arrow.

        Args:
            draw: PIL ImageDraw object
            start: Arrow start position (for direction calculation)
            end: Arrow end position (where arrowhead is placed)
        """
        # Calculate arrow angle
        dx = end[0] - start[0]
        dy = end[1] - start[1]
        angle = np.arctan2(dy, dx)

        # Arrowhead angle (30 degrees)
        arrow_angle = np.pi / 6

        # Calculate arrowhead points
        # Point 1: left wing
        p1_x = end[0] - self.head_size * np.cos(angle - arrow_angle)
        p1_y = end[1] - self.head_size * np.sin(angle - arrow_angle)

        # Point 2: right wing
        p2_x = end[0] - self.head_size * np.cos(angle + arrow_angle)
        p2_y = end[1] - self.head_size * np.sin(angle + arrow_angle)

        # Draw filled triangle arrowhead
        points = [
            end,
            (int(p1_x), int(p1_y)),
            (int(p2_x), int(p2_y))
        ]

        draw.polygon(points, fill=color_rgba)

    def _resolve_color(self, color: Optional[str]) -> Tuple[int, int, int, int]:
        """
        Resolve requested color to RGBA tuple.
        """
        if color is None:
            return self.color_rgba

        try:
            return hex_to_rgba(color)
        except Exception:
            logger.warning(f"Invalid arrow color '{color}', falling back to default")
            return self.color_rgba


if __name__ == "__main__":
    """
    Validation: Test arrow generation with various configurations.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Arrow Generator Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Basic arrow generator initialization
        total_tests += 1
        logger.info("\n[Test 1] Creating ArrowGenerator...")

        gen = ArrowGenerator(color="#FF6B6B", width=5, head_size=20)

        if gen.color != "#FF6B6B":
            all_validation_failures.append(
                f"Test 1: Expected color='#FF6B6B', got '{gen.color}'"
            )
        elif gen.width != 5:
            all_validation_failures.append(
                f"Test 1: Expected width=5, got {gen.width}"
            )
        elif gen.color_rgb != (255, 107, 107):
            all_validation_failures.append(
                f"Test 1: Expected RGB (255, 107, 107), got {gen.color_rgb}"
            )
        else:
            logger.success(f"✓ Generator created: {gen.color}, {gen.width}px line")

        # Test 2: Generate static arrow
        total_tests += 1
        logger.info("\n[Test 2] Generating static arrow...")

        static_arrow = gen.generate_static_arrow(
            start_pos=(100, 100),
            end_pos=(400, 300),
            image_size=(800, 600)
        )

        if static_arrow.shape != (600, 800, 4):  # RGBA
            all_validation_failures.append(
                f"Test 2: Expected shape (600, 800, 4), got {static_arrow.shape}"
            )
        elif static_arrow.dtype != np.uint8:
            all_validation_failures.append(
                f"Test 2: Expected dtype uint8, got {static_arrow.dtype}"
            )
        else:
            logger.success(f"✓ Static arrow generated: {static_arrow.shape}")

        # Test 3: Generate animated arrow sequence
        total_tests += 1
        logger.info("\n[Test 3] Generating animated arrow sequence...")

        frames = gen.generate_arrow_sequence(
            start_pos=(100, 100),
            end_pos=(400, 300),
            duration_frames=30,
            image_size=(800, 600),
            animation="bezier_ease_in_out"
        )

        if len(frames) != 30:
            all_validation_failures.append(
                f"Test 3: Expected 30 frames, got {len(frames)}"
            )
        elif frames[0].shape != (600, 800, 4):
            all_validation_failures.append(
                f"Test 3: Expected frame shape (600, 800, 4), got {frames[0].shape}"
            )
        else:
            logger.success(f"✓ Generated {len(frames)} animated frames")

        # Test 4: Test easing functions
        total_tests += 1
        logger.info("\n[Test 4] Testing easing functions...")

        easing_tests = {
            "linear": gen._easing_function(0.5, "linear"),
            "ease_in_out_cubic": gen._easing_function(0.5, "ease_in_out_cubic"),
            "bezier_ease_in_out": gen._easing_function(0.5, "bezier_ease_in_out"),
        }

        # All easing functions should return values between 0 and 1
        for name, value in easing_tests.items():
            if not (0.0 <= value <= 1.0):
                all_validation_failures.append(
                    f"Test 4: {name} returned value outside [0, 1]: {value}"
                )

        # Linear at 0.5 should be exactly 0.5
        if easing_tests["linear"] != 0.5:
            all_validation_failures.append(
                f"Test 4: Linear easing at 0.5 should be 0.5, got {easing_tests['linear']}"
            )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 4" in f]) == 0:
            logger.success("✓ All easing functions working correctly")
            logger.info(f"  Linear(0.5) = {easing_tests['linear']:.2f}")
            logger.info(f"  Cubic(0.5) = {easing_tests['ease_in_out_cubic']:.2f}")
            logger.info(f"  Bezier(0.5) = {easing_tests['bezier_ease_in_out']:.2f}")

        # Test 5: Test Bézier interpolation
        total_tests += 1
        logger.info("\n[Test 5] Testing Bézier interpolation...")

        # At t=0, should be at start
        pos_0 = gen._interpolate_bezier((100, 100), (400, 300), 0.0)
        if pos_0 != (100, 100):
            all_validation_failures.append(
                f"Test 5: At t=0, expected (100, 100), got {pos_0}"
            )

        # At t=1, should be at end
        pos_1 = gen._interpolate_bezier((100, 100), (400, 300), 1.0)
        if pos_1 != (400, 300):
            all_validation_failures.append(
                f"Test 5: At t=1, expected (400, 300), got {pos_1}"
            )

        # At t=0.5, should be somewhere in between
        pos_mid = gen._interpolate_bezier((100, 100), (400, 300), 0.5)
        if not (100 < pos_mid[0] < 400 and pos_mid[1] < 200):  # Should curve upward
            all_validation_failures.append(
                f"Test 5: Midpoint position unexpected: {pos_mid}"
            )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 5" in f]) == 0:
            logger.success("✓ Bézier interpolation working correctly")
            logger.info(f"  t=0.0: {pos_0}")
            logger.info(f"  t=0.5: {pos_mid} (curved)")
            logger.info(f"  t=1.0: {pos_1}")

        # Test 6: Test color conversion
        total_tests += 1
        logger.info("\n[Test 6] Testing color conversion...")

        rgb = hex_to_rgb("#FF6B6B")
        if rgb != (255, 107, 107):
            all_validation_failures.append(
                f"Test 6: hex_to_rgb failed, expected (255, 107, 107), got {rgb}"
            )

        rgba = hex_to_rgba("#FF6B6B", alpha=128)
        if rgba != (255, 107, 107, 128):
            all_validation_failures.append(
                f"Test 6: hex_to_rgba failed, expected (255, 107, 107, 128), got {rgba}"
            )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 6" in f]) == 0:
            logger.success("✓ Color conversion working correctly")

        # Test 7: Test different animation types
        total_tests += 1
        logger.info("\n[Test 7] Testing different animation types...")

        animations = ["linear", "ease_in_out_cubic", "bezier_ease_in_out", "ease_out_back"]

        for anim_type in animations:
            try:
                frames = gen.generate_arrow_sequence(
                    start_pos=(100, 100),
                    end_pos=(400, 300),
                    duration_frames=10,
                    image_size=(800, 600),
                    animation=anim_type
                )

                if len(frames) != 10:
                    all_validation_failures.append(
                        f"Test 7: {anim_type} produced {len(frames)} frames, expected 10"
                    )
            except Exception as e:
                all_validation_failures.append(
                    f"Test 7: {anim_type} animation failed: {e}"
                )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 7" in f]) == 0:
            logger.success(f"✓ All {len(animations)} animation types working")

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
        logger.success("Arrow generator is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
