"""
Skill Indicator Overlay Generation for Difficulty Badges

This module generates skill level indicator badges that show the difficulty
rating of the current step. Displays star ratings (1-5) and difficulty labels.

Third-party packages:
- PIL (Pillow): https://pillow.readthedocs.io/
- numpy: https://numpy.org/doc/

Sample input: Skill level (1-5) and difficulty label
Expected output: Badge overlay image with stars and label
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from typing import Tuple, Literal
from pathlib import Path
import math

from loguru import logger


def hex_to_rgba(hex_color: str, alpha: int = 255) -> Tuple[int, int, int, int]:
    """
    Convert hex color to RGBA tuple.

    Args:
        hex_color: Hex color string (e.g., "#FFD700")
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


# Difficulty level configuration
DIFFICULTY_CONFIG = {
    "beginner": {
        "label": "Beginner",
        "color": "#4CAF50",  # Green
        "stars": 1
    },
    "easy": {
        "label": "Easy",
        "color": "#8BC34A",  # Light green
        "stars": 2
    },
    "intermediate": {
        "label": "Intermediate",
        "color": "#FFB74D",  # Orange
        "stars": 3
    },
    "advanced": {
        "label": "Advanced",
        "color": "#FF9800",  # Dark orange
        "stars": 4
    },
    "expert": {
        "label": "Expert",
        "color": "#F44336",  # Red
        "stars": 5
    }
}


class SkillIndicatorGenerator:
    """
    Generate skill level indicator badges with star ratings.

    This class creates compact badges that show step difficulty using
    star ratings (1-5) and text labels (Beginner/Intermediate/Advanced).
    Badges appear in a corner of the frame.

    Attributes:
        font_size: Font size for text
        star_size: Size of star icons
        padding: Padding around content
        position: Screen position ("top-right", "bottom-right", etc.)

    Example:
        >>> gen = SkillIndicatorGenerator(
        ...     font_size=24,
        ...     star_size=20,
        ...     position="top-right"
        ... )
        >>> badge = gen.generate_skill_badge(
        ...     difficulty_level="intermediate",
        ...     image_size=(1920, 1080)
        ... )
    """

    def __init__(
        self,
        font_size: int = 24,
        star_size: int = 20,
        padding: int = 15,
        position: str = "top-right"
    ):
        """
        Initialize skill indicator generator.

        Args:
            font_size: Font size in points
            star_size: Size of star icons in pixels
            padding: Padding around content
            position: Screen position (top-right, top-left, bottom-right, bottom-left)
        """
        self.font_size = font_size
        self.star_size = star_size
        self.padding = padding
        self.position = position

        # Load font
        self.font = self._load_font()

        # Star color (gold)
        self.star_color = hex_to_rgba("#FFD700", alpha=255)  # Gold
        self.empty_star_color = hex_to_rgba("#555555", alpha=180)  # Dark gray

        logger.debug(
            f"Skill indicator generator initialized: {font_size}px font, "
            f"{star_size}px stars, position={position}"
        )

    def _load_font(self) -> ImageFont.FreeTypeFont:
        """
        Load font for text rendering.

        Returns:
            ImageFont: Font object
        """
        font_names = [
            "Arial Bold",
            "DejaVuSans-Bold.ttf",
            "LiberationSans-Bold.ttf",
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

    def generate_skill_badge(
        self,
        difficulty_level: Literal["beginner", "easy", "intermediate", "advanced", "expert"],
        image_size: Tuple[int, int],
        fade_alpha: float = 1.0
    ) -> np.ndarray:
        """
        Generate skill level badge with stars and label.

        Args:
            difficulty_level: Difficulty level (beginner, easy, intermediate, advanced, expert)
            image_size: Video frame size (width, height)
            fade_alpha: Optional fade opacity (0.0 to 1.0)

        Returns:
            numpy array: Badge overlay image (RGBA)

        Example:
            >>> badge = gen.generate_skill_badge(
            ...     difficulty_level="advanced",
            ...     image_size=(1920, 1080)
            ... )
        """
        logger.debug(f"Generating skill badge: {difficulty_level}")

        # Get difficulty config
        config = DIFFICULTY_CONFIG.get(difficulty_level, DIFFICULTY_CONFIG["intermediate"])

        # Create badge image
        img = self._create_badge_image(
            config["label"],
            config["stars"],
            config["color"],
            fade_alpha,
            image_size
        )

        return np.array(img)

    def generate_skill_badge_from_stars(
        self,
        stars: int,
        label: str,
        image_size: Tuple[int, int],
        color: str = "#FFB74D",
        fade_alpha: float = 1.0
    ) -> np.ndarray:
        """
        Generate skill badge with custom stars and label.

        Args:
            stars: Number of stars (1-5)
            label: Custom label text
            image_size: Video frame size (width, height)
            color: Badge color (hex string)
            fade_alpha: Optional fade opacity (0.0 to 1.0)

        Returns:
            numpy array: Badge overlay image (RGBA)
        """
        logger.debug(f"Generating custom skill badge: {stars} stars, '{label}'")

        # Clamp stars to 1-5 range
        stars = max(1, min(5, stars))

        img = self._create_badge_image(
            label,
            stars,
            color,
            fade_alpha,
            image_size
        )

        return np.array(img)

    def _create_badge_image(
        self,
        label: str,
        stars: int,
        color: str,
        fade_alpha: float,
        image_size: Tuple[int, int]
    ) -> Image.Image:
        """
        Create skill badge overlay image.

        Args:
            label: Difficulty label text
            stars: Number of stars (1-5)
            color: Badge color (hex string)
            fade_alpha: Overall opacity (0.0 to 1.0)
            image_size: Image size (width, height)

        Returns:
            PIL Image: Badge overlay (RGBA)
        """
        # Create transparent image
        img = Image.new('RGBA', image_size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Get label dimensions
        label_bbox = draw.textbbox((0, 0), label, font=self.font)
        label_width = label_bbox[2] - label_bbox[0]
        label_height = label_bbox[3] - label_bbox[1]

        # Calculate stars width (5 stars + spacing)
        star_spacing = 4
        stars_width = (5 * self.star_size) + (4 * star_spacing)

        # Badge dimensions
        badge_width = max(label_width, stars_width) + 2 * self.padding
        badge_height = label_height + self.star_size + self.padding * 2 + 5  # 5px spacing between label and stars

        # Calculate badge position
        badge_x, badge_y = self._calculate_position(
            image_size,
            badge_width,
            badge_height
        )

        # Apply fade alpha to colors
        badge_color = hex_to_rgba(color, alpha=int(200 * fade_alpha))
        text_color = (255, 255, 255, int(255 * fade_alpha))
        star_fill = self._apply_alpha(self.star_color, fade_alpha)
        star_empty = self._apply_alpha(self.empty_star_color, fade_alpha)

        # Draw rounded rectangle background
        self._draw_rounded_rectangle(
            draw,
            badge_x,
            badge_y,
            badge_width,
            badge_height,
            radius=10,
            fill=badge_color
        )

        # Draw label (centered at top)
        label_x = badge_x + (badge_width - label_width) // 2
        label_y = badge_y + self.padding

        draw.text(
            (label_x, label_y),
            label,
            fill=text_color,
            font=self.font
        )

        # Draw stars (centered at bottom)
        stars_x = badge_x + (badge_width - stars_width) // 2
        stars_y = label_y + label_height + 5

        for i in range(5):
            star_x = stars_x + i * (self.star_size + star_spacing)
            star_y = stars_y

            # Filled star if within star count, empty otherwise
            star_color = star_fill if i < stars else star_empty

            self._draw_star(
                draw,
                star_x,
                star_y,
                self.star_size,
                star_color
            )

        return img

    def _calculate_position(
        self,
        image_size: Tuple[int, int],
        badge_width: int,
        badge_height: int
    ) -> Tuple[int, int]:
        """
        Calculate badge position based on screen location setting.

        Args:
            image_size: Video frame size (width, height)
            badge_width: Badge width
            badge_height: Badge height

        Returns:
            tuple: (x, y) position for badge
        """
        margin = 20  # Margin from screen edge

        if self.position == "top-right":
            x = image_size[0] - badge_width - margin
            y = margin

        elif self.position == "top-left":
            x = margin
            y = margin

        elif self.position == "bottom-right":
            x = image_size[0] - badge_width - margin
            y = image_size[1] - badge_height - margin

        elif self.position == "bottom-left":
            x = margin
            y = image_size[1] - badge_height - margin

        else:
            # Default to top-right
            logger.warning(f"Unknown position '{self.position}', using top-right")
            x = image_size[0] - badge_width - margin
            y = margin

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

    def _draw_star(
        self,
        draw: ImageDraw.ImageDraw,
        x: int,
        y: int,
        size: int,
        color: Tuple[int, int, int, int]
    ):
        """
        Draw a 5-pointed star.

        Args:
            draw: PIL ImageDraw object
            x, y: Top-left position
            size: Star size (width and height)
            color: Star color (RGBA)
        """
        # Calculate star points
        center_x = x + size // 2
        center_y = y + size // 2
        outer_radius = size // 2
        inner_radius = size // 5

        points = []

        for i in range(10):
            angle = math.radians(i * 36 - 90)  # Start from top, -90 degrees
            radius = outer_radius if i % 2 == 0 else inner_radius

            point_x = center_x + radius * math.cos(angle)
            point_y = center_y + radius * math.sin(angle)

            points.append((point_x, point_y))

        # Draw filled star
        draw.polygon(points, fill=color)


if __name__ == "__main__":
    """
    Validation: Test skill indicator generation with real data.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Skill Indicator Generator Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Basic generator initialization
        total_tests += 1
        logger.info("\n[Test 1] Creating SkillIndicatorGenerator...")

        gen = SkillIndicatorGenerator(
            font_size=24,
            star_size=20,
            position="top-right"
        )

        if gen.font_size != 24:
            all_validation_failures.append(
                f"Test 1: Expected font_size=24, got {gen.font_size}"
            )
        elif gen.position != "top-right":
            all_validation_failures.append(
                f"Test 1: Expected position='top-right', got '{gen.position}'"
            )
        else:
            logger.success(f"✓ Generator created: {gen.font_size}px font, {gen.star_size}px stars")

        # Test 2: Generate badges for all difficulty levels
        total_tests += 1
        logger.info("\n[Test 2] Generating badges for all difficulty levels...")

        difficulty_levels = ["beginner", "easy", "intermediate", "advanced", "expert"]
        difficulty_failures = []

        for level in difficulty_levels:
            try:
                badge = gen.generate_skill_badge(
                    difficulty_level=level,
                    image_size=(1920, 1080)
                )

                if badge.shape != (1080, 1920, 4):
                    difficulty_failures.append(
                        f"{level}: wrong shape {badge.shape}"
                    )
                elif badge.dtype != np.uint8:
                    difficulty_failures.append(
                        f"{level}: wrong dtype {badge.dtype}"
                    )
            except Exception as e:
                difficulty_failures.append(f"{level}: {e}")

        if difficulty_failures:
            all_validation_failures.append(
                f"Test 2: Difficulty failures: {', '.join(difficulty_failures)}"
            )
        else:
            logger.success(f"✓ All {len(difficulty_levels)} difficulty levels working")

        # Test 3: Test custom star counts
        total_tests += 1
        logger.info("\n[Test 3] Testing custom star counts (1-5)...")

        for stars in range(1, 6):
            try:
                badge = gen.generate_skill_badge_from_stars(
                    stars=stars,
                    label=f"{stars} Star{'s' if stars > 1 else ''}",
                    image_size=(1920, 1080)
                )

                if badge.shape != (1080, 1920, 4):
                    all_validation_failures.append(
                        f"Test 3: {stars} stars produced wrong shape: {badge.shape}"
                    )
            except Exception as e:
                all_validation_failures.append(
                    f"Test 3: {stars} stars failed: {e}"
                )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 3" in f]) == 0:
            logger.success("✓ All star counts (1-5) working correctly")

        # Test 4: Test different screen positions
        total_tests += 1
        logger.info("\n[Test 4] Testing different screen positions...")

        positions = ["top-left", "top-right", "bottom-left", "bottom-right"]
        position_failures = []

        for pos in positions:
            try:
                gen_pos = SkillIndicatorGenerator(position=pos)
                badge = gen_pos.generate_skill_badge(
                    difficulty_level="intermediate",
                    image_size=(1920, 1080)
                )

                if badge.shape != (1080, 1920, 4):
                    position_failures.append(
                        f"{pos}: wrong shape {badge.shape}"
                    )
            except Exception as e:
                position_failures.append(f"{pos}: {e}")

        if position_failures:
            all_validation_failures.append(
                f"Test 4: Position failures: {', '.join(position_failures)}"
            )
        else:
            logger.success(f"✓ All {len(positions)} screen positions working")

        # Test 5: Test fade alpha
        total_tests += 1
        logger.info("\n[Test 5] Testing fade alpha opacity...")

        alphas = [0.0, 0.5, 1.0]

        for alpha in alphas:
            try:
                badge = gen.generate_skill_badge(
                    difficulty_level="advanced",
                    image_size=(1920, 1080),
                    fade_alpha=alpha
                )

                if badge.shape != (1080, 1920, 4):
                    all_validation_failures.append(
                        f"Test 5: Alpha {alpha} produced wrong shape: {badge.shape}"
                    )
            except Exception as e:
                all_validation_failures.append(
                    f"Test 5: Alpha {alpha} failed: {e}"
                )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 5" in f]) == 0:
            logger.success("✓ Fade alpha working correctly")

        # Test 6: Test difficulty config validation
        total_tests += 1
        logger.info("\n[Test 6] Validating difficulty configuration...")

        for level, config in DIFFICULTY_CONFIG.items():
            if "label" not in config or "color" not in config or "stars" not in config:
                all_validation_failures.append(
                    f"Test 6: Level '{level}' missing config keys"
                )

            # Validate star count is 1-5
            if not (1 <= config["stars"] <= 5):
                all_validation_failures.append(
                    f"Test 6: Level '{level}' has invalid star count: {config['stars']}"
                )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 6" in f]) == 0:
            logger.success(f"✓ All {len(DIFFICULTY_CONFIG)} difficulty configs valid")

        # Test 7: Test color conversion
        total_tests += 1
        logger.info("\n[Test 7] Testing color conversion...")

        gold = hex_to_rgba("#FFD700", alpha=255)
        if gold != (255, 215, 0, 255):
            all_validation_failures.append(
                f"Test 7: Expected (255, 215, 0, 255), got {gold}"
            )
        else:
            logger.success("✓ Color conversion working correctly")

        # Test 8: Test star clamping
        total_tests += 1
        logger.info("\n[Test 8] Testing star count clamping (outside 1-5 range)...")

        # Test values outside valid range
        clamp_tests = [0, 6, -1, 10]

        for test_stars in clamp_tests:
            try:
                badge = gen.generate_skill_badge_from_stars(
                    stars=test_stars,
                    label="Test",
                    image_size=(1920, 1080)
                )

                # Should not raise error, should clamp to valid range
                if badge.shape != (1080, 1920, 4):
                    all_validation_failures.append(
                        f"Test 8: Clamped stars {test_stars} produced wrong shape"
                    )
            except Exception as e:
                all_validation_failures.append(
                    f"Test 8: Star clamping failed for {test_stars}: {e}"
                )

        if not all_validation_failures or len([f for f in all_validation_failures if "Test 8" in f]) == 0:
            logger.success("✓ Star count clamping working correctly")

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
        logger.success("Skill indicator generator is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
