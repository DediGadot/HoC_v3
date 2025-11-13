"""
Next-Step Hint Overlay Generation for Predictive Annotations

This module generates subtle next-step hint overlays that appear 2-3 seconds
before an action occurs. Hints include a clock icon and fade-in/out animations.

Third-party packages:
- PIL (Pillow): https://pillow.readthedocs.io/
- numpy: https://numpy.org/doc/

Sample input: NextStepHint object with timing and message
Expected output: Sequence of hint overlay images with fade animations
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from typing import List, Tuple, Optional
from pathlib import Path
import math

from loguru import logger


def hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    """
    Convert hex color to RGBA tuple.

    Args:
        hex_color: Hex color string (e.g., "#4A90E2")
        alpha: Alpha value (0-255)

    Returns:
        tuple: (R, G, B, A) values (0-255)
    """
    hex_color = hex_color.lstrip('#')

    if len(hex_color) == 6:
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        return (r, g, b, alpha)
    else:
        raise ValueError(f"Invalid hex color: {hex_color}")


class NextStepHintGenerator:
    """
    Generate subtle next-step hint overlays with clock icon.

    This class creates professional-looking hint overlays that appear
    2-3 seconds before an action, giving viewers advance notice of
    what's coming next. Includes fade-in/out animations and a clock icon.

    Attributes:
        text_color: Hint text color (hex string)
        bg_color: Background color (hex string with alpha)
        font_size: Font size in points
        padding: Padding around text
        icon_size: Size of clock icon in pixels
        position: Screen position for hint ("top-left", "top-center")

    Example:
        >>> gen = NextStepHintGenerator(
        ...     text_color="#FFFFFF",
        ...     bg_color="#4A90E2",
        ...     position="top-center"
        ... )
        >>> frames = gen.generate_hint_sequence(
        ...     message="Next: Flip the pancake",
        ...     duration_frames=60,
        ...     image_size=(1920, 1080),
        ...     fade_in_frames=10,
        ...     fade_out_frames=10
        ... )
    """

    def __init__(
        self,
        text_color: str = "#FFFFFF",
        bg_color: str = "#4A90E2",
        font_size: int = 32,
        padding: int = 20,
        icon_size: int = 32,
        position: str = "top-center"
    ):
        """
        Initialize next-step hint generator.

        Args:
            text_color: Text color as hex string
            bg_color: Background color as hex string
            font_size: Font size in points
            padding: Padding around text in pixels
            icon_size: Size of clock icon in pixels
            position: Screen position ("top-left", "top-center", "top-right")
        """
        self.text_color = hex_to_rgba(text_color)
        self.bg_color_base = hex_to_rgba(bg_color, alpha=220)
        self.font_size = font_size
        self.padding = padding
        self.icon_size = icon_size
        self.position = position

        # Load font
        self.font = self._load_font()

        logger.debug(
            f"Next-step hint generator initialized: {font_size}px font, "
            f"{icon_size}px icon, position={position}"
        )

    def _load_font(self) -> ImageFont.FreeTypeFont:
        """
        Load font for text rendering.

        Returns:
            ImageFont: Font object
        """
        font_names = [
            "Arial",
            "DejaVuSans.ttf",
            "LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]

        for font_name in font_names:
            try:
                font = ImageFont.truetype(font_name, self.font_size)
                logger.debug(f"Loaded font: {font_name}")
                return font
            except (OSError, IOError):
                continue

        # Fall back to default
        logger.warning("Could not load custom font, using default")
        return ImageFont.load_default()

    def generate_hint_sequence(
        self,
        message: str,
        duration_frames: int,
        image_size: Tuple[int, int],
        fade_in_frames: int = 10,
        fade_out_frames: int = 10
    ) -> List[np.ndarray]:
        """
        Generate animated hint sequence with fade-in/out.

        Args:
            message: Hint message (e.g., "Next: Flip the pancake")
            duration_frames: Total number of frames to display
            image_size: Video frame size (width, height)
            fade_in_frames: Number of frames for fade-in animation
            fade_out_frames: Number of frames for fade-out animation

        Returns:
            list: Sequence of hint overlay images as numpy arrays (RGBA)

        Example:
            >>> frames = gen.generate_hint_sequence(
            ...     message="Next: Add the sauce",
            ...     duration_frames=60,
            ...     image_size=(1920, 1080),
            ...     fade_in_frames=10,
            ...     fade_out_frames=10
            ... )
        """
        logger.debug(
            f"Generating next-step hint: '{message}', "
            f"{duration_frames} frames with fade-in/out"
        )

        frames = []

        for frame_idx in range(duration_frames):
            # Calculate fade alpha
            alpha = self._calculate_fade_alpha(
                frame_idx,
                duration_frames,
                fade_in_frames,
                fade_out_frames
            )

            # Generate hint frame with current alpha
            img = self._create_hint_image(
                message,
                image_size,
                alpha
            )

            frames.append(np.array(img))

        logger.debug(f"Generated {len(frames)} hint frames")

        return frames

    def generate_static_hint(
        self,
        message: str,
        image_size: Tuple[int, int],
        alpha: float = 1.0
    ) -> np.ndarray:
        """
        Generate a single static hint frame (no animation).

        Args:
            message: Hint message
            image_size: Image size (width, height)
            alpha: Opacity (0.0 to 1.0)

        Returns:
            numpy array: Hint image (RGBA)
        """
        img = self._create_hint_image(message, image_size, alpha)
        return np.array(img)

    def _calculate_fade_alpha(
        self,
        frame_idx: int,
        total_frames: int,
        fade_in_frames: int,
        fade_out_frames: int
    ) -> float:
        """
        Calculate alpha value for fade-in/out animation.

        Args:
            frame_idx: Current frame index
            total_frames: Total number of frames
            fade_in_frames: Frames for fade-in
            fade_out_frames: Frames for fade-out

        Returns:
            float: Alpha value (0.0 to 1.0)
        """
        # Fade in
        if frame_idx < fade_in_frames:
            progress = frame_idx / max(fade_in_frames, 1)
            # Ease-out cubic for smooth fade-in
            return 1 - (1 - progress) ** 3

        # Fade out
        elif frame_idx >= total_frames - fade_out_frames:
            frames_from_end = total_frames - frame_idx
            progress = frames_from_end / max(fade_out_frames, 1)
            # Ease-in cubic for smooth fade-out
            return progress ** 3

        # Full opacity
        else:
            return 1.0

    def _create_hint_image(
        self,
        message: str,
        image_size: Tuple[int, int],
        alpha: float = 1.0
    ) -> Image.Image:
        """
        Create a single hint overlay image.

        Args:
            message: Hint text
            image_size: Image size (width, height)
            alpha: Overall opacity (0.0 to 1.0)

        Returns:
            PIL Image: Hint overlay (RGBA)
        """
        # Create transparent image
        img = Image.new('RGBA', image_size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Get text bounding box
        text_bbox = draw.textbbox((0, 0), message, font=self.font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]

        # Calculate hint box dimensions (icon + spacing + text)
        icon_spacing = 15
        box_width = self.icon_size + icon_spacing + text_width + 2 * self.padding
        box_height = max(self.icon_size, text_height) + 2 * self.padding

        # Calculate position based on screen location
        box_x, box_y = self._calculate_position(
            image_size,
            box_width,
            box_height
        )

        # Apply alpha to colors
        bg_color = self._apply_alpha(self.bg_color_base, alpha)
        text_color = self._apply_alpha(self.text_color, alpha)

        # Draw rounded rectangle background
        self._draw_rounded_rectangle(
            draw,
            box_x,
            box_y,
            box_width,
            box_height,
            radius=12,
            fill=bg_color
        )

        # Draw clock icon
        icon_x = box_x + self.padding
        icon_y = box_y + (box_height - self.icon_size) // 2
        self._draw_clock_icon(
            draw,
            icon_x,
            icon_y,
            self.icon_size,
            text_color
        )

        # Draw text
        text_x = icon_x + self.icon_size + icon_spacing
        text_y = box_y + (box_height - text_height) // 2

        draw.text(
            (text_x, text_y),
            message,
            fill=text_color,
            font=self.font
        )

        return img

    def _calculate_position(
        self,
        image_size: Tuple[int, int],
        box_width: int,
        box_height: int
    ) -> Tuple[int, int]:
        """
        Calculate hint box position based on screen location setting.

        Args:
            image_size: Video frame size (width, height)
            box_width: Hint box width
            box_height: Hint box height

        Returns:
            tuple: (x, y) position for hint box
        """
        margin = 30  # Margin from screen edge

        if self.position == "top-left":
            return (margin, margin)

        elif self.position == "top-center":
            x = (image_size[0] - box_width) // 2
            return (x, margin)

        elif self.position == "top-right":
            x = image_size[0] - box_width - margin
            return (x, margin)

        else:
            # Default to top-center
            logger.warning(f"Unknown position '{self.position}', using top-center")
            x = (image_size[0] - box_width) // 2
            return (x, margin)

    def _apply_alpha(
        self,
        color: Tuple[int, int, int, int],
        alpha: float
    ) -> Tuple[int, int, int, int]:
        """
        Apply alpha multiplier to RGBA color.

        Args:
            color: RGBA color tuple
            alpha: Alpha multiplier (0.0 to 1.0)

        Returns:
            tuple: RGBA color with adjusted alpha
        """
        r, g, b, a = color
        new_alpha = int(a * alpha)
        return (r, g, b, new_alpha)

    def _draw_rounded_rectangle(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        width: int,
        height: int,
        radius: int,
        fill: Tuple[int, int, int, int]
    ):
        """
        Draw rounded rectangle.

        Args:
            draw: PIL ImageDraw object
            x, y: Top-left position
            width, height: Dimensions
            radius: Corner radius
            fill: RGBA fill color
        """
        bbox = [x, y, x + width, y + height]
        draw.rounded_rectangle(bbox, radius=radius, fill=fill)

    def _draw_clock_icon(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        size: int,
        color: Tuple[int, int, int, int]
    ):
        """
        Draw simple clock icon (circle with clock hands).

        Args:
            draw: PIL ImageDraw object
            x, y: Top-left position
            size: Icon size (width and height)
            color: Icon color (RGBA)
        """
        # Calculate center and radius
        center_x = x + size // 2
        center_y = y + size // 2
        radius = size // 2 - 2

        # Draw circle outline
        bbox = [
            center_x - radius,
            center_y - radius,
            center_x + radius,
            center_y + radius
        ]
        draw.ellipse(bbox, outline=color, width=3)

        # Draw hour hand (pointing to 10 o'clock)
        hour_length = radius * 0.5
        hour_angle = math.radians(300)  # 10 o'clock position
        hour_end_x = center_x + hour_length * math.cos(hour_angle)
        hour_end_y = center_y + hour_length * math.sin(hour_angle)

        draw.line(
            [(center_x, center_y), (hour_end_x, hour_end_y)],
            fill=color,
            width=3
        )

        # Draw minute hand (pointing to 2)
        minute_length = radius * 0.7
        minute_angle = math.radians(60)  # 2 o'clock position
        minute_end_x = center_x + minute_length * math.cos(minute_angle)
        minute_end_y = center_y + minute_length * math.sin(minute_angle)

        draw.line(
            [(center_x, center_y), (minute_end_x, minute_end_y)],
            fill=color,
            width=2
        )

        # Draw center dot
        dot_radius = 3
        dot_bbox = [
            center_x - dot_radius,
            center_y - dot_radius,
            center_x + dot_radius,
            center_y + dot_radius
        ]
        draw.ellipse(dot_bbox, fill=color)


if __name__ == "__main__":
    """
    Validation: Test next-step hint generation with real data.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Next-Step Hint Generator Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Basic generator initialization
        total_tests += 1
        logger.info("\n[Test 1] Creating NextStepHintGenerator...")

        gen = NextStepHintGenerator(
            text_color="#FFFFFF",
            bg_color="#4A90E2",
            font_size=32,
            position="top-center"
        )

        if gen.font_size != 32:
            all_validation_failures.append(
                f"Test 1: Expected font_size=32, got {gen.font_size}"
            )
        elif gen.position != "top-center":
            all_validation_failures.append(
                f"Test 1: Expected position='top-center', got '{gen.position}'"
            )
        else:
            logger.success(f"✓ Generator created: {gen.font_size}px font, position={gen.position}")

        # Test 2: Generate static hint
        total_tests += 1
        logger.info("\n[Test 2] Generating static hint...")

        static_hint = gen.generate_static_hint(
            message="Next: Flip the pancake",
            image_size=(1920, 1080),
            alpha=1.0
        )

        if static_hint.shape != (1080, 1920, 4):  # RGBA
            all_validation_failures.append(
                f"Test 2: Expected shape (1080, 1920, 4), got {static_hint.shape}"
            )
        elif static_hint.dtype != np.uint8:
            all_validation_failures.append(
                f"Test 2: Expected dtype uint8, got {static_hint.dtype}"
            )
        else:
            logger.success(f"✓ Static hint generated: {static_hint.shape}")

        # Test 3: Generate animated sequence with fade-in/out
        total_tests += 1
        logger.info("\n[Test 3] Generating animated hint sequence...")

        frames = gen.generate_hint_sequence(
            message="Next: Add the sauce",
            duration_frames=60,
            image_size=(1920, 1080),
            fade_in_frames=10,
            fade_out_frames=10
        )

        if len(frames) != 60:
            all_validation_failures.append(
                f"Test 3: Expected 60 frames, got {len(frames)}"
            )
        elif frames[0].shape != (1080, 1920, 4):
            all_validation_failures.append(
                f"Test 3: Expected frame shape (1080, 1920, 4), got {frames[0].shape}"
            )
        else:
            logger.success(f"✓ Generated {len(frames)} animated hint frames")

        # Test 4: Test fade alpha calculations
        total_tests += 1
        logger.info("\n[Test 4] Testing fade-in/out alpha calculations...")

        # Test fade-in (frame 0 should be near 0, frame 10 should be 1.0)
        alpha_start = gen._calculate_fade_alpha(0, 60, 10, 10)
        alpha_mid = gen._calculate_fade_alpha(30, 60, 10, 10)
        alpha_end = gen._calculate_fade_alpha(59, 60, 10, 10)

        if not (0.0 <= alpha_start <= 0.1):
            all_validation_failures.append(
                f"Test 4: Fade-in start alpha should be near 0, got {alpha_start:.2f}"
            )

        if alpha_mid != 1.0:
            all_validation_failures.append(
                f"Test 4: Middle alpha should be 1.0, got {alpha_mid:.2f}"
            )

        if not (0.0 <= alpha_end <= 0.1):
            all_validation_failures.append(
                f"Test 4: Fade-out end alpha should be near 0, got {alpha_end:.2f}"
            )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 4" in f]) == 0:
            logger.success("✓ Fade calculations working correctly")
            logger.info(f"  Frame 0 alpha: {alpha_start:.3f} (fade-in)")
            logger.info(f"  Frame 30 alpha: {alpha_mid:.3f} (full)")
            logger.info(f"  Frame 59 alpha: {alpha_end:.3f} (fade-out)")

        # Test 5: Test different screen positions
        total_tests += 1
        logger.info("\n[Test 5] Testing different screen positions...")

        positions = ["top-left", "top-center", "top-right"]

        for pos in positions:
            try:
                gen_pos = NextStepHintGenerator(position=pos)
                hint = gen_pos.generate_static_hint(
                    message=f"Test {pos}",
                    image_size=(1920, 1080)
                )

                if hint.shape != (1080, 1920, 4):
                    all_validation_failures.append(
                        f"Test 5: {pos} produced wrong shape: {hint.shape}"
                    )
            except Exception as e:
                all_validation_failures.append(
                    f"Test 5: {pos} position failed: {e}"
                )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 5" in f]) == 0:
            logger.success(f"✓ All {len(positions)} screen positions working")

        # Test 6: Test color conversion
        total_tests += 1
        logger.info("\n[Test 6] Testing color conversion...")

        rgba = hex_to_rgba("#4A90E2", alpha=220)
        if rgba != (74, 144, 226, 220):
            all_validation_failures.append(
                f"Test 6: Expected (74, 144, 226, 220), got {rgba}"
            )
        else:
            logger.success("✓ Color conversion working correctly")

        # Test 7: Test alpha application
        total_tests += 1
        logger.info("\n[Test 7] Testing alpha multiplier...")

        base_color = (255, 100, 50, 200)
        half_alpha = gen._apply_alpha(base_color, 0.5)

        if half_alpha[3] != 100:  # 200 * 0.5 = 100
            all_validation_failures.append(
                f"Test 7: Expected alpha 100, got {half_alpha[3]}"
            )
        else:
            logger.success(f"✓ Alpha multiplier working: {base_color} → {half_alpha}")

        # Test 8: Test with long message (text wrapping)
        total_tests += 1
        logger.info("\n[Test 8] Testing with long message...")

        long_message = "Next: Carefully fold the mixture and stir gently"

        long_hint = gen.generate_static_hint(
            message=long_message,
            image_size=(1920, 1080)
        )

        if long_hint.shape != (1080, 1920, 4):
            all_validation_failures.append(
                f"Test 8: Long message produced wrong shape: {long_hint.shape}"
            )
        else:
            logger.success("✓ Long message handled correctly")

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
        logger.success("Next-step hint generator is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
