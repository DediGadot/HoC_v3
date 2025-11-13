"""
Technique Highlight Overlay Generation for Pro Tips

This module generates minimal "Pro Tip" callouts that appear only for
intermediate/advanced viewers. Shows professional techniques and insights.

Third-party packages:
- PIL (Pillow): https://pillow.readthedocs.io/
- numpy: https://numpy.org/doc/

Sample input: Pro tip text and skill level filter
Expected output: Minimalist callout overlay for advanced users
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from typing import List, Tuple, Literal, Optional
from pathlib import Path
import textwrap

from loguru import logger


def hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    """
    Convert hex color to RGBA tuple.

    Args:
        hex_color: Hex color string (e.g., "#6C63FF")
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


class TechniqueHighlightGenerator:
    """
    Generate minimal technique highlight callouts for pro tips.

    This class creates subtle, professional-looking callouts that show
    advanced techniques and insights. Only rendered for intermediate/advanced
    skill levels to avoid overwhelming beginners.

    Attributes:
        font_size: Font size for text
        padding: Padding around content
        max_width: Maximum width for text wrapping
        position: Screen position for callout

    Example:
        >>> gen = TechniqueHighlightGenerator(
        ...     font_size=28,
        ...     position="bottom-center"
        ... )
        >>> frames = gen.generate_highlight_sequence(
        ...     tip_text="Pro Tip: Wrist flip for even coating",
        ...     duration_frames=90,
        ...     image_size=(1920, 1080),
        ...     fade_in_frames=10,
        ...     fade_out_frames=10
        ... )
    """

    def __init__(
        self,
        font_size: int = 28,
        padding: int = 24,
        max_width: int = 600,
        position: str = "bottom-center"
    ):
        """
        Initialize technique highlight generator.

        Args:
            font_size: Font size in points (default: 28)
            padding: Padding around content in pixels (default: 24, increased for modern look)
            max_width: Maximum width for text wrapping (pixels)
            position: Screen position (bottom-center, bottom-left, bottom-right)
        """
        self.font_size = font_size
        self.padding = padding
        self.max_width = max_width
        self.position = position

        # Load fonts
        self.font = self._load_font(font_size, bold=False)
        self.font_italic = self._load_font(font_size, italic=True)

        # Styling colors (purple/indigo theme for "pro" feel)
        self.accent_color = hex_to_rgba("#6C63FF", alpha=255)  # Purple
        self.bg_color_base = hex_to_rgba("#2C2C54", alpha=230)  # Dark blue-gray (increased opacity)
        self.text_color = hex_to_rgba("#FFFFFF", alpha=255)  # White
        self.text_shadow_color = hex_to_rgba("#000000", alpha=128)  # Black shadow for text

        logger.debug(
            f"Technique highlight generator initialized: {font_size}px font, "
            f"max_width={max_width}px, position={position}"
        )

    def _load_font(
        self,
        size: int,
        bold: bool = False,
        italic: bool = False
    ) -> ImageFont.FreeTypeFont:
        """
        Load font for text rendering.

        Args:
            size: Font size in points
            bold: Whether to use bold variant
            italic: Whether to use italic variant

        Returns:
            ImageFont: Font object
        """
        if italic:
            font_names = [
                "Arial Italic",
                "DejaVuSans-Oblique.ttf",
                "LiberationSans-Italic.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf",
            ]
        elif bold:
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

    def generate_highlight_sequence(
        self,
        tip_text: str,
        duration_frames: int,
        image_size: Tuple[int, int],
        fade_in_frames: int = 10,
        fade_out_frames: int = 10,
        skill_level: Literal["beginner", "intermediate", "advanced"] = "intermediate",
        position: Optional[str] = None
    ) -> List[np.ndarray]:
        """
        Generate animated technique highlight sequence.

        Only generates overlays for intermediate/advanced skill levels.
        Returns empty frames for beginner level.

        Args:
            tip_text: Pro tip text (e.g., "Pro Tip: Wrist flip for even coating")
            duration_frames: Total frames to display
            image_size: Video frame size (width, height)
            fade_in_frames: Frames for fade-in animation
            fade_out_frames: Frames for fade-out animation
            skill_level: Current skill level (beginner tips are hidden)
            position: Override position (bottom-center/bottom-left/bottom-right/top-center)

        Returns:
            list: Sequence of highlight overlay images as numpy arrays (RGBA)

        Example:
            >>> frames = gen.generate_highlight_sequence(
            ...     tip_text="Pro Tip: Use circular motion for smoother texture",
            ...     duration_frames=90,
            ...     image_size=(1920, 1080),
            ...     skill_level="advanced"
            ... )
        """
        logger.debug(
            f"Generating technique highlight: '{tip_text}', "
            f"skill_level={skill_level}, {duration_frames} frames"
        )

        # Don't show pro tips for beginners
        if skill_level == "beginner":
            logger.debug("Skipping pro tip for beginner skill level")
            # Return transparent frames
            return [
                np.zeros((image_size[1], image_size[0], 4), dtype=np.uint8)
                for _ in range(duration_frames)
            ]

        frames = []

        for frame_idx in range(duration_frames):
            # Calculate fade alpha
            alpha = self._calculate_fade_alpha(
                frame_idx,
                duration_frames,
                fade_in_frames,
                fade_out_frames
            )

            # Generate highlight frame
            img = self._create_highlight_image(
                tip_text,
                image_size,
                alpha,
                position=position
            )

            frames.append(np.array(img))

        logger.debug(f"Generated {len(frames)} technique highlight frames")

        return frames

    def generate_static_highlight(
        self,
        tip_text: str,
        image_size: Tuple[int, int],
        alpha: float = 1.0,
        skill_level: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    ) -> np.ndarray:
        """
        Generate a single static highlight frame.

        Args:
            tip_text: Pro tip text
            image_size: Image size (width, height)
            alpha: Opacity (0.0 to 1.0)
            skill_level: Current skill level

        Returns:
            numpy array: Highlight image (RGBA)
        """
        # Don't show for beginners
        if skill_level == "beginner":
            return np.zeros((image_size[1], image_size[0], 4), dtype=np.uint8)

        img = self._create_highlight_image(tip_text, image_size, alpha)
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
            # Ease-out cubic
            return 1 - (1 - progress) ** 3

        # Fade out
        elif frame_idx >= total_frames - fade_out_frames:
            frames_from_end = total_frames - frame_idx
            progress = frames_from_end / max(fade_out_frames, 1)
            # Ease-in cubic
            return progress ** 3

        # Full opacity
        else:
            return 1.0

    def _create_highlight_image(
        self,
        tip_text: str,
        image_size: Tuple[int, int],
        alpha: float = 1.0,
        position: Optional[str] = None
    ) -> Image.Image:
        """
        Create a single technique highlight overlay.

        Args:
            tip_text: Pro tip text
            image_size: Image size (width, height)
            alpha: Overall opacity (0.0 to 1.0)
            position: Override position (None = use instance default)

        Returns:
            PIL Image: Highlight overlay (RGBA)
        """
        # Create transparent image
        img = Image.new('RGBA', image_size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Wrap text
        wrapped_text = self._wrap_text(tip_text)

        # Get text dimensions
        text_bbox = draw.multiline_textbbox((0, 0), wrapped_text, font=self.font)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]

        # Calculate box dimensions
        box_width = text_width + 2 * self.padding
        box_height = text_height + 2 * self.padding

        # Add accent bar on left side
        accent_bar_width = 5

        # Use override position if provided, otherwise use instance default
        active_position = position if position is not None else self.position

        # Calculate position
        box_x, box_y = self._calculate_position(
            image_size,
            box_width + accent_bar_width,
            box_height,
            position=active_position
        )

        # Apply alpha to colors
        bg_color = self._apply_alpha(self.bg_color_base, alpha)
        text_color = self._apply_alpha(self.text_color, alpha)
        accent_color = self._apply_alpha(self.accent_color, alpha)

        # Draw accent bar (left edge) with rounded corners
        corner_radius = 10
        accent_bbox = [
            box_x,
            box_y,
            box_x + accent_bar_width,
            box_y + box_height
        ]
        self._draw_rounded_rectangle(draw, accent_bbox, corner_radius, accent_color)

        # Draw main box (right of accent bar) with rounded corners
        main_box_x = box_x + accent_bar_width
        main_bbox = [main_box_x, box_y, main_box_x + box_width, box_y + box_height]
        self._draw_rounded_rectangle(draw, main_bbox, corner_radius, bg_color)

        # Draw text with enhanced legibility (outline + shadow)
        text_x = main_box_x + self.padding
        text_y = box_y + self.padding

        # Apply alpha to shadow color
        shadow_color = self._apply_alpha(self.text_shadow_color, alpha)

        # 1. Draw text outline (4-direction for crisp edges)
        for offset_x, offset_y in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
            draw.multiline_text(
                (text_x + offset_x, text_y + offset_y),
                wrapped_text,
                fill=shadow_color,
                font=self.font
            )

        # 2. Draw drop shadow (2px offset down-right)
        draw.multiline_text(
            (text_x + 2, text_y + 2),
            wrapped_text,
            fill=shadow_color,
            font=self.font
        )

        # 3. Draw main text (on top)
        draw.multiline_text(
            (text_x, text_y),
            wrapped_text,
            fill=text_color,
            font=self.font
        )

        return img

    def _wrap_text(self, text: str) -> str:
        """
        Wrap text to fit within max width.

        Args:
            text: Text to wrap

        Returns:
            str: Wrapped text with newlines
        """
        # Estimate characters per line
        chars_per_line = int(self.max_width / (self.font_size * 0.6))

        if chars_per_line < 10:
            chars_per_line = 10

        wrapped = textwrap.fill(text, width=chars_per_line)

        return wrapped

    def _calculate_position(
        self,
        image_size: Tuple[int, int],
        box_width: int,
        box_height: int,
        position: Optional[str] = None
    ) -> Tuple[int, int]:
        """
        Calculate callout position based on screen location setting.
        Supports 12-position grid: 3 rows × 4 columns.

        Args:
            image_size: Video frame size (width, height)
            box_width: Box width
            box_height: Box height
            position: Position override (None = use self.position)

        Returns:
            tuple: (x, y) position for box
        """
        margin = 40  # Margin from screen edge
        gap = 20  # Gap between adjacent positions

        # Use provided position or fall back to instance position
        active_position = position if position is not None else self.position

        # Calculate grid positions
        width = image_size[0]
        height = image_size[1]

        # X positions (4 columns)
        x_left = margin
        x_center_left = width // 3 - box_width // 2
        x_center_right = 2 * width // 3 - box_width // 2
        x_right = width - box_width - margin

        # Y positions (3 rows)
        y_top = margin
        y_middle = (height - box_height) // 2
        y_bottom = height - box_height - margin

        # Map position names to coordinates
        position_map = {
            # Top row
            "top-left": (x_left, y_top),
            "top-center-left": (x_center_left, y_top),
            "top-center-right": (x_center_right, y_top),
            "top-right": (x_right, y_top),
            "top-center": (x_center_left, y_top),  # Backward compatibility

            # Middle row
            "middle-left": (x_left, y_middle),
            "middle-center-left": (x_center_left, y_middle),
            "middle-center-right": (x_center_right, y_middle),
            "middle-right": (x_right, y_middle),

            # Bottom row
            "bottom-left": (x_left, y_bottom),
            "bottom-center-left": (x_center_left, y_bottom),
            "bottom-center-right": (x_center_right, y_bottom),
            "bottom-right": (x_right, y_bottom),
            "bottom-center": (x_center_left, y_bottom),  # Backward compatibility
        }

        if active_position in position_map:
            x, y = position_map[active_position]
        else:
            # Default to bottom-center-left
            logger.warning(f"Unknown position '{active_position}', using bottom-center-left")
            x, y = (x_center_left, y_bottom)

        return (x, y)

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
        bbox: List[int],
        radius: int,
        fill: Tuple[int, int, int, int]
    ) -> None:
        """
        Draw a rounded rectangle.

        Args:
            draw: ImageDraw object
            bbox: Bounding box [x1, y1, x2, y2]
            radius: Corner radius in pixels
            fill: Fill color (RGBA)
        """
        # Draw using PIL's built-in rounded_rectangle if available (Pillow 8.2+)
        try:
            draw.rounded_rectangle(bbox, radius=radius, fill=fill)
        except AttributeError:
            # Fallback for older Pillow versions - draw rectangle with normal corners
            draw.rectangle(bbox, fill=fill)


if __name__ == "__main__":
    """
    Validation: Test technique highlight generation with real data.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Technique Highlight Generator Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Basic generator initialization
        total_tests += 1
        logger.info("\n[Test 1] Creating TechniqueHighlightGenerator...")

        gen = TechniqueHighlightGenerator(
            font_size=28,
            padding=18,
            max_width=600,
            position="bottom-center"
        )

        if gen.font_size != 28:
            all_validation_failures.append(
                f"Test 1: Expected font_size=28, got {gen.font_size}"
            )
        elif gen.max_width != 600:
            all_validation_failures.append(
                f"Test 1: Expected max_width=600, got {gen.max_width}"
            )
        else:
            logger.success(f"✓ Generator created: {gen.font_size}px font, {gen.max_width}px max width")

        # Test 2: Generate static highlight for intermediate level
        total_tests += 1
        logger.info("\n[Test 2] Generating static highlight for intermediate level...")

        highlight = gen.generate_static_highlight(
            tip_text="Pro Tip: Use circular motion for smoother texture",
            image_size=(1920, 1080),
            skill_level="intermediate"
        )

        if highlight.shape != (1080, 1920, 4):
            all_validation_failures.append(
                f"Test 2: Expected shape (1080, 1920, 4), got {highlight.shape}"
            )
        elif highlight.dtype != np.uint8:
            all_validation_failures.append(
                f"Test 2: Expected dtype uint8, got {highlight.dtype}"
            )
        else:
            logger.success(f"✓ Intermediate highlight generated: {highlight.shape}")

        # Test 3: Verify beginner level is skipped
        total_tests += 1
        logger.info("\n[Test 3] Verifying beginner level is hidden...")

        beginner_highlight = gen.generate_static_highlight(
            tip_text="Pro Tip: This should not appear",
            image_size=(1920, 1080),
            skill_level="beginner"
        )

        # Should be all zeros (transparent)
        if not np.all(beginner_highlight == 0):
            all_validation_failures.append(
                "Test 3: Beginner highlight should be transparent, but has visible content"
            )
        else:
            logger.success("✓ Beginner tips correctly hidden")

        # Test 4: Test all skill levels
        total_tests += 1
        logger.info("\n[Test 4] Testing all skill levels...")

        skill_levels = ["beginner", "intermediate", "advanced"]
        skill_failures = []

        for level in skill_levels:
            try:
                highlight = gen.generate_static_highlight(
                    tip_text=f"Test {level}",
                    image_size=(1920, 1080),
                    skill_level=level
                )

                if highlight.shape != (1080, 1920, 4):
                    skill_failures.append(
                        f"{level}: wrong shape {highlight.shape}"
                    )

                # Beginner should be transparent
                if level == "beginner" and not np.all(highlight == 0):
                    skill_failures.append(
                        f"{level}: should be transparent"
                    )

                # Others should have content
                if level != "beginner" and np.all(highlight == 0):
                    skill_failures.append(
                        f"{level}: should have visible content"
                    )

            except Exception as e:
                skill_failures.append(f"{level}: {e}")

        if skill_failures:
            all_validation_failures.append(
                f"Test 4: Skill level failures: {', '.join(skill_failures)}"
            )
        else:
            logger.success(f"✓ All {len(skill_levels)} skill levels working correctly")

        # Test 5: Generate animated sequence
        total_tests += 1
        logger.info("\n[Test 5] Generating animated highlight sequence...")

        frames = gen.generate_highlight_sequence(
            tip_text="Pro Tip: Wrist flip technique for even coating",
            duration_frames=90,
            image_size=(1920, 1080),
            fade_in_frames=10,
            fade_out_frames=10,
            skill_level="advanced"
        )

        if len(frames) != 90:
            all_validation_failures.append(
                f"Test 5: Expected 90 frames, got {len(frames)}"
            )
        elif frames[0].shape != (1080, 1920, 4):
            all_validation_failures.append(
                f"Test 5: Expected frame shape (1080, 1920, 4), got {frames[0].shape}"
            )
        else:
            logger.success(f"✓ Generated {len(frames)} animated highlight frames")

        # Test 6: Test fade alpha calculations
        total_tests += 1
        logger.info("\n[Test 6] Testing fade-in/out alpha calculations...")

        alpha_start = gen._calculate_fade_alpha(0, 90, 10, 10)
        alpha_mid = gen._calculate_fade_alpha(45, 90, 10, 10)
        alpha_end = gen._calculate_fade_alpha(89, 90, 10, 10)

        if not (0.0 <= alpha_start <= 0.1):
            all_validation_failures.append(
                f"Test 6: Start alpha should be near 0, got {alpha_start:.2f}"
            )

        if alpha_mid != 1.0:
            all_validation_failures.append(
                f"Test 6: Middle alpha should be 1.0, got {alpha_mid:.2f}"
            )

        if not (0.0 <= alpha_end <= 0.1):
            all_validation_failures.append(
                f"Test 6: End alpha should be near 0, got {alpha_end:.2f}"
            )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 6" in f]) == 0:
            logger.success("✓ Fade calculations working correctly")
            logger.info(f"  Frame 0 alpha: {alpha_start:.3f}")
            logger.info(f"  Frame 45 alpha: {alpha_mid:.3f}")
            logger.info(f"  Frame 89 alpha: {alpha_end:.3f}")

        # Test 7: Test different positions
        total_tests += 1
        logger.info("\n[Test 7] Testing different screen positions...")

        positions = ["bottom-center", "bottom-left", "bottom-right", "top-center"]
        position_failures = []

        for pos in positions:
            try:
                gen_pos = TechniqueHighlightGenerator(position=pos)
                highlight = gen_pos.generate_static_highlight(
                    tip_text="Test position",
                    image_size=(1920, 1080),
                    skill_level="advanced"
                )

                if highlight.shape != (1080, 1920, 4):
                    position_failures.append(
                        f"{pos}: wrong shape {highlight.shape}"
                    )
            except Exception as e:
                position_failures.append(f"{pos}: {e}")

        if position_failures:
            all_validation_failures.append(
                f"Test 7: Position failures: {', '.join(position_failures)}"
            )
        else:
            logger.success(f"✓ All {len(positions)} screen positions working")

        # Test 8: Test long text wrapping
        total_tests += 1
        logger.info("\n[Test 8] Testing long text wrapping...")

        long_tip = "Pro Tip: For the most authentic results, use traditional techniques passed down through generations, maintaining consistent heat and gentle stirring motions throughout the process"

        long_highlight = gen.generate_static_highlight(
            tip_text=long_tip,
            image_size=(1920, 1080),
            skill_level="advanced"
        )

        if long_highlight.shape != (1080, 1920, 4):
            all_validation_failures.append(
                f"Test 8: Long text produced wrong shape: {long_highlight.shape}"
            )
        else:
            logger.success("✓ Long text wrapping handled correctly")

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
        logger.success("Technique highlight generator is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
