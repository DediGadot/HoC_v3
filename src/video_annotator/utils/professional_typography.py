"""
Professional Typography System for Video Annotations

This module provides a centralized typography and color system for professional-mode
video overlays. It ensures consistent styling across all professional overlay generators.

Design Specifications:
- Style: Modern Minimal (Inter/Roboto sans-serif fonts)
- Color Palette: Neutral with muted accents
- Typography: Clean, readable, high-contrast

Third-party packages:
- PIL/Pillow: https://pillow.readthedocs.io/
- NumPy: https://numpy.org/doc/

Sample Input:
    palette = ProfessionalColorPalette.get_palette("modern")
    font = ProfessionalFontLoader.load("Inter", 32, "medium")

Expected Output:
    Professional-grade color schemes and fonts for overlay rendering
"""

from pathlib import Path
from typing import Dict, Tuple, Optional
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from loguru import logger


class ProfessionalColorPalette:
    """Professional color schemes for video overlays.

    Provides carefully selected color palettes that work well for
    professional cooking tutorial overlays with high readability.
    """

    # Modern Minimal palette (selected by user)
    MODERN = {
        'primary': '#2C3E50',      # Dark blue-gray for primary elements
        'accent': '#3498DB',        # Vibrant blue for highlights
        'text': '#FFFFFF',          # Pure white for maximum readability
        'text_secondary': '#ECF0F1', # Light gray for secondary text
        'background': '#000000',    # Pure black for backgrounds
        'success': '#27AE60',       # Green for positive feedback
        'warning': '#F39C12',       # Orange for warnings
        'error': '#E74C3C',         # Red for errors
        'step_indicator': '#34495E', # Medium gray for step counter bg
        'bbox_refined': '#4A90E2',  # Muted blue for object detection boxes
    }

    # RGBA versions with alpha channel (for semi-transparent overlays)
    MODERN_RGBA = {
        'background_subtle': (0, 0, 0, 179),      # 70% opacity (179/255)
        'background_medium': (0, 0, 0, 204),      # 80% opacity
        'background_strong': (0, 0, 0, 230),      # 90% opacity
        'step_indicator_bg': (52, 73, 94, 204),   # 80% opacity
        'bbox_refined': (74, 144, 226, 153),      # 60% opacity
        'instruction_bg': (0, 0, 0, 179),         # 70% opacity
    }

    @classmethod
    def get_palette(cls, style: str = "modern") -> Dict[str, str]:
        """Get color palette by style name.

        Args:
            style: Palette style ("modern" currently supported)

        Returns:
            Dictionary of color names to hex values
        """
        if style.lower() == "modern":
            return cls.MODERN.copy()
        else:
            logger.warning(f"Unknown style '{style}', defaulting to 'modern'")
            return cls.MODERN.copy()

    @classmethod
    def get_rgba_palette(cls, style: str = "modern") -> Dict[str, Tuple[int, int, int, int]]:
        """Get RGBA color palette by style name.

        Args:
            style: Palette style ("modern" currently supported)

        Returns:
            Dictionary of color names to RGBA tuples
        """
        if style.lower() == "modern":
            return cls.MODERN_RGBA.copy()
        else:
            logger.warning(f"Unknown style '{style}', defaulting to 'modern'")
            return cls.MODERN_RGBA.copy()

    @classmethod
    def hex_to_rgb(cls, hex_color: str) -> Tuple[int, int, int]:
        """Convert hex color to RGB tuple.

        Args:
            hex_color: Hex color string (e.g., "#3498DB")

        Returns:
            RGB tuple (0-255 range)
        """
        hex_color = hex_color.lstrip('#')
        return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

    @classmethod
    def hex_to_rgba(cls, hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
        """Convert hex color to RGBA tuple.

        Args:
            hex_color: Hex color string (e.g., "#3498DB")
            alpha: Alpha channel value (0-255, default 255 for opaque)

        Returns:
            RGBA tuple (0-255 range)
        """
        rgb = cls.hex_to_rgb(hex_color)
        return (*rgb, alpha)


class ProfessionalFontLoader:
    """Professional font loading system.

    Loads high-quality fonts for professional overlays with fallback support.
    Supports Inter, Roboto, and system default fonts.
    """

    # Font search paths (common locations for custom fonts)
    FONT_PATHS = [
        Path("/usr/share/fonts/truetype"),
        Path("/usr/share/fonts/opentype"),
        Path("/usr/local/share/fonts"),
        Path.home() / ".fonts",
        Path.home() / ".local" / "share" / "fonts",
    ]

    # Font family mappings (filenames for different weights)
    FONT_FAMILIES = {
        'inter': {
            'regular': 'Inter-Regular.ttf',
            'medium': 'Inter-Medium.ttf',
            'semibold': 'Inter-SemiBold.ttf',
            'bold': 'Inter-Bold.ttf',
        },
        'roboto': {
            'regular': 'Roboto-Regular.ttf',
            'medium': 'Roboto-Medium.ttf',
            'bold': 'Roboto-Bold.ttf',
        },
        'dejavu': {  # System fallback
            'regular': 'DejaVuSans.ttf',
            'bold': 'DejaVuSans-Bold.ttf',
        }
    }

    @classmethod
    def find_font(cls, family: str, weight: str = "regular") -> Optional[Path]:
        """Find font file by family and weight.

        Args:
            family: Font family name (e.g., "inter", "roboto")
            weight: Font weight (e.g., "regular", "medium", "bold")

        Returns:
            Path to font file, or None if not found
        """
        family_lower = family.lower()
        weight_lower = weight.lower()

        # Get filename for this family/weight combination
        if family_lower not in cls.FONT_FAMILIES:
            logger.warning(f"Unknown font family '{family}', trying fallback")
            family_lower = 'dejavu'

        font_files = cls.FONT_FAMILIES[family_lower]
        if weight_lower not in font_files:
            logger.warning(f"Weight '{weight}' not available for '{family}', using regular")
            weight_lower = 'regular'

        filename = font_files[weight_lower]

        # Search for font file in common paths
        for base_path in cls.FONT_PATHS:
            if not base_path.exists():
                continue

            # Search recursively for the font file
            for font_path in base_path.rglob(filename):
                logger.info(f"Found font: {font_path}")
                return font_path

        logger.warning(f"Font file '{filename}' not found in system paths")
        return None

    @classmethod
    def load(
        cls,
        family: str = "Inter",
        size: int = 32,
        weight: str = "regular"
    ) -> ImageFont.FreeTypeFont:
        """Load font with specified family, size, and weight.

        Args:
            family: Font family name (default: "Inter")
            size: Font size in pixels (default: 32)
            weight: Font weight (default: "regular")

        Returns:
            PIL ImageFont object
        """
        font_path = cls.find_font(family, weight)

        if font_path:
            try:
                font = ImageFont.truetype(str(font_path), size)
                logger.info(f"Loaded font: {family} {weight} @ {size}px")
                return font
            except Exception as e:
                logger.error(f"Error loading font {font_path}: {e}")

        # Fallback to PIL default font
        logger.warning(f"Using PIL default font as fallback (size={size})")
        return ImageFont.load_default()


class TextRenderer:
    """Professional text rendering utilities.

    Provides consistent text rendering with proper spacing, kerning,
    and multi-line support for professional overlays.
    """

    @staticmethod
    def measure_text(
        text: str,
        font: ImageFont.FreeTypeFont,
        max_width: Optional[int] = None
    ) -> Tuple[int, int]:
        """Measure text dimensions.

        Args:
            text: Text to measure
            font: PIL font object
            max_width: Optional max width for wrapping

        Returns:
            (width, height) tuple in pixels
        """
        # Create temporary image for measurement
        temp_img = Image.new('RGBA', (1, 1), (0, 0, 0, 0))
        draw = ImageDraw.Draw(temp_img)

        if max_width:
            # Wrap text if max_width specified
            wrapped_text = TextRenderer.wrap_text(text, font, max_width, draw)
            bbox = draw.multiline_textbbox((0, 0), wrapped_text, font=font)
        else:
            bbox = draw.textbbox((0, 0), text, font=font)

        width = bbox[2] - bbox[0]
        height = bbox[3] - bbox[1]

        return (width, height)

    @staticmethod
    def wrap_text(
        text: str,
        font: ImageFont.FreeTypeFont,
        max_width: int,
        draw: ImageDraw.ImageDraw
    ) -> str:
        """Wrap text to fit within max width.

        Args:
            text: Text to wrap
            font: PIL font object
            max_width: Maximum width in pixels
            draw: PIL ImageDraw object for measurement

        Returns:
            Wrapped text with newlines
        """
        words = text.split()
        lines = []
        current_line = []

        for word in words:
            test_line = ' '.join(current_line + [word])
            bbox = draw.textbbox((0, 0), test_line, font=font)
            width = bbox[2] - bbox[0]

            if width <= max_width:
                current_line.append(word)
            else:
                if current_line:
                    lines.append(' '.join(current_line))
                    current_line = [word]
                else:
                    # Single word exceeds max_width, add it anyway
                    lines.append(word)

        if current_line:
            lines.append(' '.join(current_line))

        return '\n'.join(lines)

    @staticmethod
    def render_text_with_background(
        image: np.ndarray,
        text: str,
        position: Tuple[int, int],
        font: ImageFont.FreeTypeFont,
        text_color: Tuple[int, int, int, int],
        bg_color: Tuple[int, int, int, int],
        padding: int = 10,
        border_radius: int = 8,
        max_width: Optional[int] = None
    ) -> np.ndarray:
        """Render text with rounded rectangle background.

        Args:
            image: Input image (numpy array)
            text: Text to render
            position: (x, y) top-left position
            font: PIL font object
            text_color: RGBA tuple for text
            bg_color: RGBA tuple for background
            padding: Padding around text (pixels)
            border_radius: Corner radius for rounded rectangle
            max_width: Optional max width for text wrapping

        Returns:
            Image with text rendered (numpy array)
        """
        # Convert numpy array to PIL Image
        pil_img = Image.fromarray(image)
        overlay = Image.new('RGBA', pil_img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        # Wrap text if needed
        if max_width:
            text = TextRenderer.wrap_text(text, font, max_width - 2*padding, draw)

        # Measure text
        bbox = draw.multiline_textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        # Calculate background rectangle
        x, y = position
        bg_rect = [
            x - padding,
            y - padding,
            x + text_width + padding,
            y + text_height + padding
        ]

        # Draw rounded rectangle background
        draw.rounded_rectangle(bg_rect, radius=border_radius, fill=bg_color)

        # Draw text
        draw.multiline_text((x, y), text, font=font, fill=text_color)

        # Composite overlay onto original image
        result = Image.alpha_composite(pil_img.convert('RGBA'), overlay)

        # Convert back to numpy array
        return np.array(result.convert('RGB'))


if __name__ == "__main__":
    """Validation test for professional typography system."""
    import sys

    all_validation_failures = []
    total_tests = 0

    # Test 1: Color palette retrieval
    total_tests += 1
    try:
        palette = ProfessionalColorPalette.get_palette("modern")
        expected_keys = {'primary', 'accent', 'text', 'background', 'warning', 'bbox_refined'}
        if not expected_keys.issubset(palette.keys()):
            all_validation_failures.append(f"Color palette missing expected keys: {expected_keys - palette.keys()}")
        elif palette['text'] != '#FFFFFF':
            all_validation_failures.append(f"Text color incorrect: expected #FFFFFF, got {palette['text']}")
    except Exception as e:
        all_validation_failures.append(f"Color palette retrieval failed: {e}")

    # Test 2: RGBA palette retrieval
    total_tests += 1
    try:
        rgba_palette = ProfessionalColorPalette.get_rgba_palette("modern")
        expected_keys = {'background_subtle', 'bbox_refined', 'instruction_bg'}
        if not expected_keys.issubset(rgba_palette.keys()):
            all_validation_failures.append(f"RGBA palette missing expected keys: {expected_keys - rgba_palette.keys()}")
        elif len(rgba_palette['background_subtle']) != 4:
            all_validation_failures.append(f"RGBA tuple incorrect length: expected 4, got {len(rgba_palette['background_subtle'])}")
    except Exception as e:
        all_validation_failures.append(f"RGBA palette retrieval failed: {e}")

    # Test 3: Hex to RGB conversion
    total_tests += 1
    try:
        rgb = ProfessionalColorPalette.hex_to_rgb("#3498DB")
        expected_rgb = (52, 152, 219)
        if rgb != expected_rgb:
            all_validation_failures.append(f"Hex to RGB conversion incorrect: expected {expected_rgb}, got {rgb}")
    except Exception as e:
        all_validation_failures.append(f"Hex to RGB conversion failed: {e}")

    # Test 4: Hex to RGBA conversion
    total_tests += 1
    try:
        rgba = ProfessionalColorPalette.hex_to_rgba("#3498DB", alpha=179)
        expected_rgba = (52, 152, 219, 179)
        if rgba != expected_rgba:
            all_validation_failures.append(f"Hex to RGBA conversion incorrect: expected {expected_rgba}, got {rgba}")
    except Exception as e:
        all_validation_failures.append(f"Hex to RGBA conversion failed: {e}")

    # Test 5: Font loading (with fallback)
    total_tests += 1
    try:
        font = ProfessionalFontLoader.load("Inter", 32, "medium")
        if font is None:
            all_validation_failures.append("Font loading returned None")
        # Font loaded successfully (even if fallback)
    except Exception as e:
        all_validation_failures.append(f"Font loading failed: {e}")

    # Test 6: Text measurement
    total_tests += 1
    try:
        font = ProfessionalFontLoader.load("Inter", 24, "regular")
        width, height = TextRenderer.measure_text("Test Text", font)
        if width <= 0 or height <= 0:
            all_validation_failures.append(f"Text measurement returned invalid dimensions: ({width}, {height})")
    except Exception as e:
        all_validation_failures.append(f"Text measurement failed: {e}")

    # Test 7: Text wrapping
    total_tests += 1
    try:
        font = ProfessionalFontLoader.load("Inter", 24, "regular")
        temp_img = Image.new('RGBA', (1, 1), (0, 0, 0, 0))
        draw = ImageDraw.Draw(temp_img)

        long_text = "This is a very long line of text that should be wrapped to multiple lines"
        wrapped = TextRenderer.wrap_text(long_text, font, 200, draw)

        if '\n' not in wrapped:
            all_validation_failures.append(f"Text wrapping failed: no newlines in wrapped text")
    except Exception as e:
        all_validation_failures.append(f"Text wrapping failed: {e}")

    # Test 8: Text rendering with background
    total_tests += 1
    try:
        # Create test image
        test_img = np.zeros((200, 400, 3), dtype=np.uint8)
        font = ProfessionalFontLoader.load("Inter", 24, "regular")

        result = TextRenderer.render_text_with_background(
            test_img,
            "Test Overlay",
            (50, 50),
            font,
            text_color=(255, 255, 255, 255),
            bg_color=(0, 0, 0, 179),
            padding=10,
            border_radius=8
        )

        if result.shape != test_img.shape:
            all_validation_failures.append(f"Text rendering changed image shape: {test_img.shape} -> {result.shape}")
        elif np.array_equal(result, test_img):
            all_validation_failures.append("Text rendering produced no visible changes")
    except Exception as e:
        all_validation_failures.append(f"Text rendering with background failed: {e}")

    # Final validation result
    if all_validation_failures:
        print(f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:")
        for failure in all_validation_failures:
            print(f"  - {failure}")
        sys.exit(1)
    else:
        print(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        print("Professional typography system is validated and ready for use")
        sys.exit(0)
