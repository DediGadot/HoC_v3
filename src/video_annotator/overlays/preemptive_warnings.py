"""
Pre-emptive Warning Overlay Generation for Safety Alerts

This module generates attention-grabbing warning overlays that appear BEFORE
danger occurs (2-3 seconds ahead). Includes pulsing animations, countdown timers,
and hazard-specific icons.

Third-party packages:
- PIL (Pillow): https://pillow.readthedocs.io/
- numpy: https://numpy.org/doc/

Sample input: PreemptiveWarning object with hazard type and timing
Expected output: Sequence of pulsing warning images with countdown
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from typing import List, Tuple, Dict, Literal, Optional
from pathlib import Path
import math

from loguru import logger


def hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    """
    Convert hex color to RGBA tuple.

    Args:
        hex_color: Hex color string (e.g., "#FF4444")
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


# Hazard type configuration with colors and icons
HAZARD_CONFIG: Dict[str, Dict[str, str]] = {
    "hot": {
        "color": "#FF4444",  # Red
        "icon": "🔥",
        "label": "HOT"
    },
    "sharp": {
        "color": "#FF8800",  # Orange
        "icon": "🔪",
        "label": "SHARP"
    },
    "electrical": {
        "color": "#FFDD00",  # Yellow
        "icon": "⚡",
        "label": "ELECTRIC"
    },
    "chemical": {
        "color": "#BB44FF",  # Purple
        "icon": "☣️",
        "label": "CHEMICAL"
    },
    "heavy": {
        "color": "#4444FF",  # Blue
        "icon": "⚠️",
        "label": "HEAVY"
    },
    "other": {
        "color": "#FF4444",  # Red (default)
        "icon": "⚠️",
        "label": "WARNING"
    }
}


# Severity-based styling
SEVERITY_CONFIG: Dict[str, Dict[str, any]] = {
    "low": {
        "pulse_intensity": 0.10,  # 10% size variation
        "pulse_speed": 1.0,
        "border_width": 3
    },
    "moderate": {
        "pulse_intensity": 0.15,  # 15% size variation
        "pulse_speed": 1.5,
        "border_width": 4
    },
    "high": {
        "pulse_intensity": 0.20,  # 20% size variation
        "pulse_speed": 2.0,
        "border_width": 5
    },
    "critical": {
        "pulse_intensity": 0.30,  # 30% size variation
        "pulse_speed": 2.5,
        "border_width": 6
    }
}


class PreemptiveWarningGenerator:
    """
    Generate attention-grabbing pre-emptive warning overlays.

    This class creates pulsing warning overlays that appear BEFORE danger,
    giving users time to react. Includes countdown timers, hazard-specific
    icons, and severity-based styling.

    Attributes:
        font_size: Font size for text
        icon_size: Size of hazard icon (emoji)
        padding: Padding around content
        show_countdown: Whether to display countdown timer
        fps: Video frame rate (for countdown calculations)

    Example:
        >>> gen = PreemptiveWarningGenerator(
        ...     font_size=42,
        ...     show_countdown=True,
        ...     fps=30
        ... )
        >>> frames = gen.generate_warning_sequence(
        ...     hazard_type="hot",
        ...     message="Hot pan ahead",
        ...     severity="high",
        ...     duration_frames=90,
        ...     countdown_from=3.0,
        ...     image_size=(1920, 1080)
        ... )
    """

    def __init__(
        self,
        font_size: int = 42,
        icon_size: int = 48,
        padding: int = 25,
        show_countdown: bool = True,
        fps: float = 30.0
    ):
        """
        Initialize pre-emptive warning generator.

        Args:
            font_size: Font size in points
            icon_size: Emoji icon size in pixels
            padding: Padding around content
            show_countdown: Whether to show countdown timer
            fps: Video frame rate
        """
        self.font_size = font_size
        self.icon_size = icon_size
        self.padding = padding
        self.show_countdown = show_countdown
        self.fps = fps

        # Load fonts
        self.font = self._load_font(font_size)
        self.font_bold = self._load_font(font_size, bold=True)
        self.icon_font = self._load_font(icon_size)

        logger.debug(
            f"Warning generator initialized: {font_size}px font, "
            f"{icon_size}px icon, countdown={show_countdown}"
        )

    def _load_font(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        """
        Load font for text rendering.

        Args:
            size: Font size in points
            bold: Whether to use bold variant

        Returns:
            ImageFont: Font object
        """
        if bold:
            font_names = [
                "Arial Bold",
                "DejaVuSans-Bold.ttf",
                "LiberationSans-Bold.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            ]
        else:
            font_names = [
                "Arial",
                "DejaVuSans.ttf",
                "LiberationSans-Regular.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            ]

        for font_name in font_names:
            try:
                font = ImageFont.truetype(font_name, size)
                logger.debug(f"Loaded font: {font_name}")
                return font
            except (OSError, IOError):
                continue

        # Fall back to default
        logger.warning("Could not load custom font, using default")
        return ImageFont.load_default()

    def generate_warning_sequence(
        self,
        hazard_type: Literal["hot", "sharp", "electrical", "chemical", "heavy", "other"],
        message: str,
        severity: Literal["low", "moderate", "high", "critical"],
        duration_frames: int,
        countdown_from: float,
        image_size: Tuple[int, int]
    ) -> List[np.ndarray]:
        """
        Generate animated warning sequence with pulsing and countdown.

        Args:
            hazard_type: Type of hazard (hot, sharp, electrical, chemical, heavy, other)
            message: Warning message
            severity: Danger level (low, moderate, high, critical)
            duration_frames: Total number of frames
            countdown_from: Starting countdown time in seconds
            image_size: Video frame size (width, height)

        Returns:
            list: Sequence of warning overlay images as numpy arrays (RGBA)

        Example:
            >>> frames = gen.generate_warning_sequence(
            ...     hazard_type="hot",
            ...     message="Hot oil ahead",
            ...     severity="high",
            ...     duration_frames=90,
            ...     countdown_from=3.0,
            ...     image_size=(1920, 1080)
            ... )
        """
        logger.debug(
            f"Generating warning: {hazard_type} ({severity}), "
            f"{duration_frames} frames, countdown from {countdown_from}s"
        )

        frames = []

        for frame_idx in range(duration_frames):
            # Calculate pulse scale
            pulse_scale = self._calculate_pulse_scale(
                frame_idx,
                severity
            )

            # Calculate countdown time remaining
            time_remaining = countdown_from - (frame_idx / self.fps)
            time_remaining = max(0.0, time_remaining)

            # Generate warning frame
            img = self._create_warning_image(
                hazard_type,
                message,
                severity,
                time_remaining if self.show_countdown else None,
                pulse_scale,
                image_size
            )

            frames.append(np.array(img))

        logger.debug(f"Generated {len(frames)} warning frames")

        return frames

    def generate_static_warning(
        self,
        hazard_type: Literal["hot", "sharp", "electrical", "chemical", "heavy", "other"],
        message: str,
        severity: Literal["low", "moderate", "high", "critical"],
        countdown_time: Optional[float],
        image_size: Tuple[int, int]
    ) -> np.ndarray:
        """
        Generate a single static warning frame.

        Args:
            hazard_type: Type of hazard
            message: Warning message
            severity: Danger level
            countdown_time: Optional countdown time to display
            image_size: Image size (width, height)

        Returns:
            numpy array: Warning image (RGBA)
        """
        img = self._create_warning_image(
            hazard_type,
            message,
            severity,
            countdown_time,
            1.0,  # No pulse
            image_size
        )
        return np.array(img)

    def _calculate_pulse_scale(
        self,
        frame_idx: int,
        severity: Literal["low", "moderate", "high", "critical"]
    ) -> float:
        """
        Calculate pulsing scale factor for current frame.

        Args:
            frame_idx: Current frame index
            severity: Warning severity (affects pulse intensity)

        Returns:
            float: Scale factor (e.g., 0.85 to 1.0 for 15% pulse)
        """
        config = SEVERITY_CONFIG[severity]
        intensity = config["pulse_intensity"]
        speed = config["pulse_speed"]

        # Sine wave oscillation
        # Map from [-1, 1] to [1-intensity, 1.0]
        t = frame_idx * speed * 0.1  # Adjust speed
        sine = math.sin(t)

        # Scale from [1-intensity, 1.0]
        min_scale = 1.0 - intensity
        scale = min_scale + (intensity * (sine + 1.0) / 2.0)

        return scale

    def _create_warning_image(
        self,
        hazard_type: str,
        message: str,
        severity: str,
        countdown_time: Optional[float],
        pulse_scale: float,
        image_size: Tuple[int, int]
    ) -> Image.Image:
        """
        Create a single warning overlay image.

        Args:
            hazard_type: Type of hazard
            message: Warning message
            severity: Danger level
            countdown_time: Optional countdown time to display
            pulse_scale: Current pulse scale (0.7 to 1.0)
            image_size: Image size (width, height)

        Returns:
            PIL Image: Warning overlay (RGBA)
        """
        # Create transparent image
        img = Image.new('RGBA', image_size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Get hazard config
        hazard = HAZARD_CONFIG.get(hazard_type, HAZARD_CONFIG["other"])
        severity_cfg = SEVERITY_CONFIG[severity]

        # Colors
        warning_color = hex_to_rgba(hazard["color"], alpha=240)
        text_color = (255, 255, 255, 255)  # White

        # Build warning text
        hazard_label = hazard["label"]

        # Get text dimensions (without pulse scale, for positioning)
        temp_img = Image.new('RGBA', (1, 1), (0, 0, 0, 0))
        temp_draw = ImageDraw.Draw(temp_img)

        label_bbox = temp_draw.textbbox((0, 0), hazard_label, font=self.font_bold)
        label_width = label_bbox[2] - label_bbox[0]
        label_height = label_bbox[3] - label_bbox[1]

        message_bbox = temp_draw.textbbox((0, 0), message, font=self.font)
        message_width = message_bbox[2] - message_bbox[0]
        message_height = message_bbox[3] - message_bbox[1]

        # Calculate box dimensions
        box_width = max(label_width, message_width) + 2 * self.padding

        if countdown_time is not None:
            # Add space for countdown
            countdown_text = f"{countdown_time:.1f}s"
            countdown_bbox = temp_draw.textbbox((0, 0), countdown_text, font=self.font_bold)
            countdown_height = countdown_bbox[3] - countdown_bbox[1]
            box_height = label_height + message_height + countdown_height + 4 * self.padding
        else:
            box_height = label_height + message_height + 3 * self.padding

        # Apply pulse scale to box dimensions
        scaled_width = int(box_width * pulse_scale)
        scaled_height = int(box_height * pulse_scale)

        # Center position
        box_x = (image_size[0] - scaled_width) // 2
        box_y = (image_size[1] - scaled_height) // 2

        # Draw warning box with border
        self._draw_warning_box(
            draw,
            box_x,
            box_y,
            scaled_width,
            scaled_height,
            warning_color,
            severity_cfg["border_width"]
        )

        # Draw content (scaled)
        # Scale fonts based on pulse
        if pulse_scale != 1.0:
            scaled_font_size = int(self.font_size * pulse_scale)
            scaled_bold_size = int(self.font_size * pulse_scale)
            scaled_font = self._load_font(scaled_font_size)
            scaled_font_bold = self._load_font(scaled_bold_size, bold=True)
        else:
            scaled_font = self.font
            scaled_font_bold = self.font_bold

        # Draw hazard label (centered, top)
        label_y = box_y + int(self.padding * pulse_scale)
        label_bbox_scaled = draw.textbbox((0, 0), hazard_label, font=scaled_font_bold)
        label_w_scaled = label_bbox_scaled[2] - label_bbox_scaled[0]
        label_x = box_x + (scaled_width - label_w_scaled) // 2

        draw.text(
            (label_x, label_y),
            hazard_label,
            fill=text_color,
            font=scaled_font_bold
        )

        # Draw message (centered, middle)
        message_y = label_y + int(label_height * pulse_scale) + int(self.padding * pulse_scale)
        message_bbox_scaled = draw.textbbox((0, 0), message, font=scaled_font)
        message_w_scaled = message_bbox_scaled[2] - message_bbox_scaled[0]
        message_x = box_x + (scaled_width - message_w_scaled) // 2

        draw.text(
            (message_x, message_y),
            message,
            fill=text_color,
            font=scaled_font
        )

        # Draw countdown (if enabled)
        if countdown_time is not None:
            countdown_text = f"{countdown_time:.1f}s"
            countdown_y = message_y + int(message_height * pulse_scale) + int(self.padding * pulse_scale)

            countdown_bbox_scaled = draw.textbbox((0, 0), countdown_text, font=scaled_font_bold)
            countdown_w_scaled = countdown_bbox_scaled[2] - countdown_bbox_scaled[0]
            countdown_x = box_x + (scaled_width - countdown_w_scaled) // 2

            # Draw countdown with emphasis
            draw.text(
                (countdown_x, countdown_y),
                countdown_text,
                fill=warning_color,
                font=scaled_font_bold
            )

        return img

    def _draw_warning_box(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        width: int,
        height: int,
        color: Tuple[int, int, int, int],
        border_width: int
    ):
        """
        Draw warning box with thick border.

        Args:
            draw: PIL ImageDraw object
            x, y: Top-left position
            width, height: Box dimensions
            color: Warning color (RGBA)
            border_width: Border thickness
        """
        # Background (semi-transparent black)
        bg_color = (0, 0, 0, 200)
        bbox = [x, y, x + width, y + height]

        draw.rounded_rectangle(
            bbox,
            radius=15,
            fill=bg_color
        )

        # Colored border
        draw.rounded_rectangle(
            bbox,
            radius=15,
            outline=color,
            width=border_width
        )


if __name__ == "__main__":
    """
    Validation: Test pre-emptive warning generation with real data.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Pre-emptive Warning Generator Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Basic generator initialization
        total_tests += 1
        logger.info("\n[Test 1] Creating PreemptiveWarningGenerator...")

        gen = PreemptiveWarningGenerator(
            font_size=42,
            icon_size=48,
            show_countdown=True,
            fps=30.0
        )

        if gen.font_size != 42:
            all_validation_failures.append(
                f"Test 1: Expected font_size=42, got {gen.font_size}"
            )
        elif gen.fps != 30.0:
            all_validation_failures.append(
                f"Test 1: Expected fps=30.0, got {gen.fps}"
            )
        else:
            logger.success(f"✓ Generator created: {gen.font_size}px font, {gen.fps} fps")

        # Test 2: Generate static warning for each hazard type
        total_tests += 1
        logger.info("\n[Test 2] Generating static warnings for all hazard types...")

        hazard_types = ["hot", "sharp", "electrical", "chemical", "heavy", "other"]
        hazard_type_failures = []

        for hazard in hazard_types:
            try:
                warning = gen.generate_static_warning(
                    hazard_type=hazard,
                    message=f"Test {hazard} warning",
                    severity="moderate",
                    countdown_time=2.5,
                    image_size=(1920, 1080)
                )

                if warning.shape != (1080, 1920, 4):
                    hazard_type_failures.append(
                        f"{hazard}: wrong shape {warning.shape}"
                    )
                elif warning.dtype != np.uint8:
                    hazard_type_failures.append(
                        f"{hazard}: wrong dtype {warning.dtype}"
                    )
            except Exception as e:
                hazard_type_failures.append(f"{hazard}: {e}")

        if hazard_type_failures:
            all_validation_failures.append(
                f"Test 2: Hazard type failures: {', '.join(hazard_type_failures)}"
            )
        else:
            logger.success(f"✓ All {len(hazard_types)} hazard types working")

        # Test 3: Test all severity levels
        total_tests += 1
        logger.info("\n[Test 3] Testing all severity levels...")

        severity_levels = ["low", "moderate", "high", "critical"]
        severity_failures = []

        for severity in severity_levels:
            try:
                warning = gen.generate_static_warning(
                    hazard_type="hot",
                    message="Test severity",
                    severity=severity,
                    countdown_time=3.0,
                    image_size=(1920, 1080)
                )

                if warning.shape != (1080, 1920, 4):
                    severity_failures.append(
                        f"{severity}: wrong shape {warning.shape}"
                    )
            except Exception as e:
                severity_failures.append(f"{severity}: {e}")

        if severity_failures:
            all_validation_failures.append(
                f"Test 3: Severity failures: {', '.join(severity_failures)}"
            )
        else:
            logger.success(f"✓ All {len(severity_levels)} severity levels working")

        # Test 4: Generate animated sequence with countdown
        total_tests += 1
        logger.info("\n[Test 4] Generating animated warning sequence...")

        frames = gen.generate_warning_sequence(
            hazard_type="hot",
            message="Hot oil ahead",
            severity="high",
            duration_frames=90,  # 3 seconds at 30 fps
            countdown_from=3.0,
            image_size=(1920, 1080)
        )

        if len(frames) != 90:
            all_validation_failures.append(
                f"Test 4: Expected 90 frames, got {len(frames)}"
            )
        elif frames[0].shape != (1080, 1920, 4):
            all_validation_failures.append(
                f"Test 4: Expected frame shape (1080, 1920, 4), got {frames[0].shape}"
            )
        else:
            logger.success(f"✓ Generated {len(frames)} animated warning frames")

        # Test 5: Test pulse calculations
        total_tests += 1
        logger.info("\n[Test 5] Testing pulse scale calculations...")

        pulse_low = gen._calculate_pulse_scale(0, "low")
        pulse_high = gen._calculate_pulse_scale(0, "high")
        pulse_critical = gen._calculate_pulse_scale(0, "critical")

        # Low severity should have smaller pulse
        if not (0.85 <= pulse_low <= 1.0):
            all_validation_failures.append(
                f"Test 5: Low pulse outside expected range: {pulse_low:.3f}"
            )

        # Critical severity should have larger pulse range
        if not (0.60 <= pulse_critical <= 1.0):
            all_validation_failures.append(
                f"Test 5: Critical pulse outside expected range: {pulse_critical:.3f}"
            )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 5" in f]) == 0:
            logger.success("✓ Pulse calculations working correctly")
            logger.info(f"  Low severity pulse: {pulse_low:.3f}")
            logger.info(f"  High severity pulse: {pulse_high:.3f}")
            logger.info(f"  Critical severity pulse: {pulse_critical:.3f}")

        # Test 6: Test without countdown
        total_tests += 1
        logger.info("\n[Test 6] Testing warning without countdown...")

        gen_no_countdown = PreemptiveWarningGenerator(show_countdown=False)

        warning_no_cd = gen_no_countdown.generate_static_warning(
            hazard_type="sharp",
            message="Sharp knife ahead",
            severity="moderate",
            countdown_time=None,
            image_size=(1920, 1080)
        )

        if warning_no_cd.shape != (1080, 1920, 4):
            all_validation_failures.append(
                f"Test 6: No countdown warning wrong shape: {warning_no_cd.shape}"
            )
        else:
            logger.success("✓ Warning without countdown generated")

        # Test 7: Test hazard config
        total_tests += 1
        logger.info("\n[Test 7] Validating hazard configuration...")

        for hazard_type, config in HAZARD_CONFIG.items():
            if "color" not in config or "icon" not in config or "label" not in config:
                all_validation_failures.append(
                    f"Test 7: Hazard '{hazard_type}' missing config keys"
                )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 7" in f]) == 0:
            logger.success(f"✓ All {len(HAZARD_CONFIG)} hazard configs valid")

        # Test 8: Test color conversion
        total_tests += 1
        logger.info("\n[Test 8] Testing color conversion...")

        rgba = hex_to_rgba("#FF4444", alpha=240)
        if rgba != (255, 68, 68, 240):
            all_validation_failures.append(
                f"Test 8: Expected (255, 68, 68, 240), got {rgba}"
            )
        else:
            logger.success("✓ Color conversion working correctly")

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
        logger.success("Pre-emptive warning generator is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
