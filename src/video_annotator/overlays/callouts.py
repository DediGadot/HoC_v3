"""
Callout Box Generation for Video Overlays

This module generates professional callout boxes (speech bubbles, rounded
rectangles) with text labels, shadows, and customizable styling.

Third-party packages:
- PIL (Pillow): https://pillow.readthedocs.io/
- numpy: https://numpy.org/doc/

Sample input: Text, position, style, colors
Expected output: Callout box image as numpy array
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from typing import Tuple, Optional, List
from pathlib import Path
import textwrap

from loguru import logger


def hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    """
    Convert hex color to RGBA tuple.

    Args:
        hex_color: Hex color string (e.g., "#000000AA" with optional alpha)
        alpha: Alpha value (0-255), used if not in hex string

    Returns:
        tuple: (R, G, B, A) values (0-255)
    """
    hex_color = hex_color.lstrip('#')

    # Check if alpha is included in hex string
    if len(hex_color) == 8:
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        a = int(hex_color[6:8], 16)
        return (r, g, b, a)
    elif len(hex_color) == 6:
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        return (r, g, b, alpha)
    else:
        raise ValueError(f"Invalid hex color: {hex_color}")


class CalloutGenerator:
    """
    Generate professional callout boxes with text labels.

    This class creates various styles of callout boxes including rounded
    rectangles, speech bubbles, and simple boxes with text, shadows,
    and professional styling.

    Attributes:
        text_color: Text color (hex string)
        bg_color: Background color (hex string with alpha)
        font_size: Font size in points
        padding: Padding around text in pixels
        shadow: Whether to include drop shadow

    Example:
        >>> gen = CalloutGenerator(
        ...     text_color="#FFFFFF",
        ...     bg_color="#000000AA",
        ...     font_size=36
        ... )
        >>> img = gen.generate_callout(
        ...     text="Mix ingredients",
        ...     position=(400, 300),
        ...     image_size=(1920, 1080),
        ...     style="rounded_rectangle"
        ... )
    """

    def __init__(
        self,
        text_color: str = "#FFFFFF",
        bg_color: str = "#000000AA",
        font_size: int = 36,
        padding: int = 20,
        shadow: bool = True
    ):
        """
        Initialize callout generator.

        Args:
            text_color: Text color as hex string
            bg_color: Background color as hex string (with alpha)
            font_size: Font size in points
            padding: Padding around text in pixels
            shadow: Whether to add drop shadow
        """
        self.text_color = hex_to_rgba(text_color)
        self.bg_color = hex_to_rgba(bg_color)
        self.font_size = font_size
        self.padding = padding
        self.shadow = shadow

        # Try to load a nice font, fall back to default
        self.font = self._load_font()

        logger.debug(
            f"Callout generator initialized: font_size={font_size}px, "
            f"padding={padding}px, shadow={shadow}"
        )

    def _load_font(self) -> ImageFont.FreeTypeFont:
        """
        Load font for text rendering.

        Tries to load common fonts, falls back to default if none available.

        Returns:
            ImageFont: Font object
        """
        font_names = [
            "Arial Bold",
            "DejaVuSans-Bold.ttf",
            "LiberationSans-Bold.ttf",
            "Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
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

    def generate_callout(
        self,
        text: str,
        position: Tuple[int, int],
        image_size: Tuple[int, int],
        style: str = "rounded_rectangle",
        max_width: int = 400,
        pointer_to: Optional[Tuple[int, int]] = None
    ) -> np.ndarray:
        """
        Generate a callout box with text.

        Args:
            text: Text to display
            position: Callout position (x, y) - center of box
            image_size: Image size (width, height)
            style: Callout style (rounded_rectangle, speech_bubble, simple_box)
            max_width: Maximum width for text wrapping
            pointer_to: Optional position to point to (for speech bubbles)

        Returns:
            numpy array: Callout image (RGBA)

        Example:
            >>> img = gen.generate_callout(
            ...     text="Chop the onions finely",
            ...     position=(400, 300),
            ...     image_size=(1920, 1080),
            ...     style="speech_bubble",
            ...     pointer_to=(350, 450)
            ... )
        """
        logger.debug(f"Generating callout: '{text}' at {position}, style={style}")

        # Wrap text to fit max width
        wrapped_text = self._wrap_text(text, max_width)

        # Create transparent image
        img = Image.new('RGBA', image_size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Get text bounding box
        text_bbox = self._get_text_bbox(draw, wrapped_text)
        text_width = text_bbox[2] - text_bbox[0]
        text_height = text_bbox[3] - text_bbox[1]

        # Calculate box dimensions
        box_width = text_width + 2 * self.padding
        box_height = text_height + 2 * self.padding

        # Calculate box position (centered on position)
        box_x = position[0] - box_width // 2
        box_y = position[1] - box_height // 2

        # Draw shadow if enabled
        if self.shadow:
            self._draw_shadow(draw, box_x, box_y, box_width, box_height, style)

        # Draw callout box based on style
        if style == "rounded_rectangle":
            self._draw_rounded_rectangle(draw, box_x, box_y, box_width, box_height)

        elif style == "speech_bubble":
            self._draw_speech_bubble(
                draw, box_x, box_y, box_width, box_height, pointer_to
            )

        elif style == "simple_box":
            self._draw_simple_box(draw, box_x, box_y, box_width, box_height)

        else:
            logger.warning(f"Unknown style '{style}', using rounded_rectangle")
            self._draw_rounded_rectangle(draw, box_x, box_y, box_width, box_height)

        # Draw text
        text_x = box_x + self.padding
        text_y = box_y + self.padding

        self._draw_text(draw, wrapped_text, text_x, text_y)

        return np.array(img)

    def _wrap_text(self, text: str, max_width: int) -> str:
        """
        Wrap text to fit within max width.

        Args:
            text: Text to wrap
            max_width: Maximum width in pixels

        Returns:
            str: Wrapped text with newlines
        """
        # Estimate characters per line based on font size
        # Rough approximation: 1 char ≈ font_size * 0.6 pixels
        chars_per_line = int(max_width / (self.font_size * 0.6))

        if chars_per_line < 10:
            chars_per_line = 10  # Minimum

        wrapped = textwrap.fill(text, width=chars_per_line)

        return wrapped

    def _get_text_bbox(
        self,
        draw: ImageDraw.ImageDraw,
        text: str
    ) -> Tuple[int, int, int, int]:
        """
        Get bounding box for text.

        Args:
            draw: PIL ImageDraw object
            text: Text string (may contain newlines)

        Returns:
            tuple: (left, top, right, bottom) bounding box
        """
        bbox = draw.multiline_textbbox((0, 0), text, font=self.font)
        return bbox

    def _draw_shadow(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        width: int,
        height: int,
        style: str
    ):
        """
        Draw drop shadow for callout box.

        Args:
            draw: PIL ImageDraw object
            x, y: Box position
            width, height: Box dimensions
            style: Callout style (for appropriate shadow shape)
        """
        # Shadow offset and color
        offset = 4
        shadow_color = (0, 0, 0, 100)  # Semi-transparent black

        if style == "rounded_rectangle":
            # Rounded rectangle shadow
            radius = 10
            shadow_bbox = [
                x + offset,
                y + offset,
                x + width + offset,
                y + height + offset
            ]
            draw.rounded_rectangle(
                shadow_bbox,
                radius=radius,
                fill=shadow_color
            )

        else:
            # Simple rectangle shadow for other styles
            shadow_bbox = [
                x + offset,
                y + offset,
                x + width + offset,
                y + height + offset
            ]
            draw.rectangle(shadow_bbox, fill=shadow_color)

    def _draw_rounded_rectangle(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        width: int,
        height: int
    ):
        """
        Draw rounded rectangle callout.

        Args:
            draw: PIL ImageDraw object
            x, y: Box position
            width, height: Box dimensions
        """
        radius = 10
        bbox = [x, y, x + width, y + height]

        draw.rounded_rectangle(
            bbox,
            radius=radius,
            fill=self.bg_color
        )

    def _draw_speech_bubble(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        width: int,
        height: int,
        pointer_to: Optional[Tuple[int, int]] = None
    ):
        """
        Draw speech bubble callout with pointer.

        Args:
            draw: PIL ImageDraw object
            x, y: Box position
            width, height: Box dimensions
            pointer_to: Optional position to point to
        """
        radius = 15

        # Draw rounded rectangle body
        bbox = [x, y, x + width, y + height]
        draw.rounded_rectangle(
            bbox,
            radius=radius,
            fill=self.bg_color
        )

        # Draw pointer triangle if target specified
        if pointer_to:
            # Pointer from bottom center of box
            pointer_base_x = x + width // 2
            pointer_base_y = y + height

            # Calculate pointer direction
            dx = pointer_to[0] - pointer_base_x
            dy = pointer_to[1] - pointer_base_y

            # Pointer size
            pointer_width = 20
            pointer_height = 30

            # Pointer points
            if dy > 0:  # Point downward
                points = [
                    (pointer_base_x - pointer_width, pointer_base_y),
                    (pointer_base_x + pointer_width, pointer_base_y),
                    (pointer_to[0], pointer_to[1])
                ]
                draw.polygon(points, fill=self.bg_color)

    def _draw_simple_box(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        width: int,
        height: int
    ):
        """
        Draw simple rectangular callout.

        Args:
            draw: PIL ImageDraw object
            x, y: Box position
            width, height: Box dimensions
        """
        bbox = [x, y, x + width, y + height]
        draw.rectangle(bbox, fill=self.bg_color)

    def _draw_text(
        self,
        draw: ImageDraw.ImageDraw,
        text: str,
        x: int,
        y: int
    ):
        """
        Draw text on callout.

        Args:
            draw: PIL ImageDraw object
            text: Text to draw (may contain newlines)
            x, y: Text position
        """
        draw.multiline_text(
            (x, y),
            text,
            fill=self.text_color,
            font=self.font
        )


if __name__ == "__main__":
    """
    Validation: Test callout generation with various configurations.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Callout Generator Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Basic callout generator initialization
        total_tests += 1
        logger.info("\n[Test 1] Creating CalloutGenerator...")

        gen = CalloutGenerator(
            text_color="#FFFFFF",
            bg_color="#000000AA",
            font_size=36,
            padding=20,
            shadow=True
        )

        if gen.font_size != 36:
            all_validation_failures.append(
                f"Test 1: Expected font_size=36, got {gen.font_size}"
            )
        elif gen.padding != 20:
            all_validation_failures.append(
                f"Test 1: Expected padding=20, got {gen.padding}"
            )
        else:
            logger.success(f"✓ Generator created: {gen.font_size}px font, {gen.padding}px padding")

        # Test 2: Generate rounded rectangle callout
        total_tests += 1
        logger.info("\n[Test 2] Generating rounded rectangle callout...")

        img = gen.generate_callout(
            text="Mix ingredients thoroughly",
            position=(400, 300),
            image_size=(800, 600),
            style="rounded_rectangle"
        )

        if img.shape != (600, 800, 4):
            all_validation_failures.append(
                f"Test 2: Expected shape (600, 800, 4), got {img.shape}"
            )
        elif img.dtype != np.uint8:
            all_validation_failures.append(
                f"Test 2: Expected dtype uint8, got {img.dtype}"
            )
        else:
            logger.success(f"✓ Rounded rectangle generated: {img.shape}")

        # Test 3: Generate speech bubble
        total_tests += 1
        logger.info("\n[Test 3] Generating speech bubble callout...")

        img_bubble = gen.generate_callout(
            text="Chop the onions",
            position=(400, 200),
            image_size=(800, 600),
            style="speech_bubble",
            pointer_to=(350, 400)
        )

        if img_bubble.shape != (600, 800, 4):
            all_validation_failures.append(
                f"Test 3: Expected shape (600, 800, 4), got {img_bubble.shape}"
            )
        else:
            logger.success(f"✓ Speech bubble generated: {img_bubble.shape}")

        # Test 4: Generate simple box
        total_tests += 1
        logger.info("\n[Test 4] Generating simple box callout...")

        img_simple = gen.generate_callout(
            text="Heat oil",
            position=(400, 300),
            image_size=(800, 600),
            style="simple_box"
        )

        if img_simple.shape != (600, 800, 4):
            all_validation_failures.append(
                f"Test 4: Expected shape (600, 800, 4), got {img_simple.shape}"
            )
        else:
            logger.success(f"✓ Simple box generated: {img_simple.shape}")

        # Test 5: Test text wrapping
        total_tests += 1
        logger.info("\n[Test 5] Testing text wrapping...")

        long_text = "This is a very long piece of text that should be wrapped across multiple lines to fit within the maximum width constraint"

        wrapped = gen._wrap_text(long_text, max_width=300)

        if '\n' not in wrapped:
            all_validation_failures.append(
                "Test 5: Long text not wrapped (no newlines found)"
            )
        else:
            num_lines = wrapped.count('\n') + 1
            logger.success(f"✓ Text wrapped into {num_lines} lines")

        # Test 6: Test color conversion
        total_tests += 1
        logger.info("\n[Test 6] Testing color conversion...")

        # Test with alpha in hex
        rgba1 = hex_to_rgba("#000000AA")
        if rgba1 != (0, 0, 0, 170):  # AA = 170 in decimal
            all_validation_failures.append(
                f"Test 6: Expected (0, 0, 0, 170), got {rgba1}"
            )

        # Test with separate alpha
        rgba2 = hex_to_rgba("#FFFFFF", alpha=128)
        if rgba2 != (255, 255, 255, 128):
            all_validation_failures.append(
                f"Test 6: Expected (255, 255, 255, 128), got {rgba2}"
            )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 6" in f]) == 0:
            logger.success("✓ Color conversion working correctly")

        # Test 7: Test different styles
        total_tests += 1
        logger.info("\n[Test 7] Testing all callout styles...")

        styles = ["rounded_rectangle", "speech_bubble", "simple_box"]

        for style in styles:
            try:
                img_test = gen.generate_callout(
                    text=f"Test {style}",
                    position=(400, 300),
                    image_size=(800, 600),
                    style=style
                )

                if img_test.shape != (600, 800, 4):
                    all_validation_failures.append(
                        f"Test 7: {style} produced wrong shape: {img_test.shape}"
                    )
            except Exception as e:
                all_validation_failures.append(
                    f"Test 7: {style} failed: {e}"
                )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 7" in f]) == 0:
            logger.success(f"✓ All {len(styles)} callout styles working")

        # Test 8: Test without shadow
        total_tests += 1
        logger.info("\n[Test 8] Testing callout without shadow...")

        gen_no_shadow = CalloutGenerator(shadow=False)

        img_no_shadow = gen_no_shadow.generate_callout(
            text="No shadow",
            position=(400, 300),
            image_size=(800, 600),
            style="rounded_rectangle"
        )

        if img_no_shadow.shape != (600, 800, 4):
            all_validation_failures.append(
                f"Test 8: Expected shape (600, 800, 4), got {img_no_shadow.shape}"
            )
        else:
            logger.success("✓ Callout without shadow generated")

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
        logger.success("Callout generator is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
