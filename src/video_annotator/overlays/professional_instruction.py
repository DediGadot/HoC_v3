"""
Professional Instruction Generator

This module generates clean, minimalist instruction overlays for professional-mode
video annotations. Displays instructions as bottom-center subtitles with smooth animations.

Design: Modern Minimal
- Position: Bottom-center (subtitle style)
- Typography: Inter Regular 32px, white text
- Background: Subtle dark rounded rectangle (70% opacity)
- Animation: 25-frame fade in/out (prominent transitions)
- Confidence Filtering: Only shows annotations ≥0.70

Third-party packages:
- PIL/Pillow: https://pillow.readthedocs.io/
- NumPy: https://numpy.org/doc/

Sample Input:
    generator = ProfessionalInstructionGenerator(style="modern")
    frames = generator.generate_instruction_sequence(
        message="Aim for uniform cuts for even cooking!",
        duration_frames=144, image_size=(1920, 1080)
    )

Expected Output:
    List of PNG frames (RGBA numpy arrays) with instruction overlay
"""

from pathlib import Path
from typing import List, Tuple, Optional
from PIL import Image, ImageDraw
import numpy as np
from loguru import logger

# Handle imports for both module usage and standalone execution
try:
    from ..utils.professional_typography import (
        ProfessionalColorPalette,
        ProfessionalFontLoader,
        TextRenderer
    )
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from video_annotator.utils.professional_typography import (
        ProfessionalColorPalette,
        ProfessionalFontLoader,
        TextRenderer
    )


class ProfessionalInstructionGenerator:
    """Professional instruction overlay generator.

    Generates clean, minimalist instruction overlays with proper text wrapping,
    smooth fade animations, and professional typography.
    """

    def __init__(
        self,
        style: str = "modern",
        font_size: int = 32,
        max_width_ratio: float = 0.8,
        position: str = "bottom-center",
        padding: int = 50
    ):
        """Initialize professional instruction generator.

        Args:
            style: Color palette style ("modern")
            font_size: Font size in pixels (default: 32)
            max_width_ratio: Maximum width as ratio of screen width (default: 0.8)
            position: Position on screen ("bottom-center", "bottom-left", "bottom-right")
            padding: Padding from edge in pixels (default: 50)
        """
        self.style = style
        self.font_size = font_size
        self.max_width_ratio = max_width_ratio
        self.position = position
        self.padding = padding

        # Load color palette
        self.colors = ProfessionalColorPalette.get_rgba_palette(style)
        self.hex_colors = ProfessionalColorPalette.get_palette(style)

        # Load fonts
        self.font_regular = ProfessionalFontLoader.load("Inter", font_size, "regular")
        self.font_bold = ProfessionalFontLoader.load("Inter", font_size, "bold")

        logger.info(f"ProfessionalInstructionGenerator initialized (style={style}, size={font_size})")

    def generate_instruction_sequence(
        self,
        message: str,
        duration_frames: int,
        image_size: Tuple[int, int],
        confidence: float = 1.0,
        fade_in_frames: int = 25,
        fade_out_frames: int = 25,
        is_bold: bool = False
    ) -> List[np.ndarray]:
        """Generate PNG sequence for instruction overlay with fade animations.

        Args:
            message: Instruction text to display
            duration_frames: Total duration in frames
            image_size: (width, height) of output frames
            confidence: Confidence score for this instruction (0.0-1.0)
            fade_in_frames: Number of frames for fade-in animation (default: 25)
            fade_out_frames: Number of frames for fade-out animation (default: 25)
            is_bold: Use bold font for emphasis (default: False)

        Returns:
            List of RGBA numpy arrays (PNG frames)
        """
        frames = []
        width, height = image_size

        # Filter by confidence (≥0.70 threshold)
        if confidence < 0.70:
            logger.warning(f"Instruction filtered out (confidence {confidence:.2f} < 0.70): {message[:50]}...")
            # Return empty/transparent frames
            return [np.zeros((height, width, 4), dtype=np.uint8) for _ in range(duration_frames)]

        for frame_idx in range(duration_frames):
            # Calculate alpha based on fade in/out
            alpha = self._calculate_alpha(frame_idx, duration_frames, fade_in_frames, fade_out_frames)

            # Render frame
            frame = self._render_frame(
                message, width, height, alpha, is_bold
            )
            frames.append(frame)

        logger.info(f"Generated {len(frames)} instruction frames (conf={confidence:.2f}): {message[:50]}...")
        return frames

    def _calculate_alpha(
        self,
        frame_idx: int,
        total_frames: int,
        fade_in_frames: int,
        fade_out_frames: int
    ) -> float:
        """Calculate alpha value for fade in/out animation with adaptive timing.

        Args:
            frame_idx: Current frame index
            total_frames: Total frames in sequence
            fade_in_frames: Number of frames for fade-in
            fade_out_frames: Number of frames for fade-out

        Returns:
            Alpha value (0.0 to 1.0)
        """
        # ADAPTIVE FADE: Ensure minimum time at full opacity
        min_full_opacity_frames = 12  # Minimum 0.5 seconds at 24fps
        required_fade_frames = fade_in_frames + fade_out_frames + min_full_opacity_frames

        if total_frames < required_fade_frames:
            # Scale down fades proportionally to avoid overlap
            fade_ratio = max(0.2, (total_frames - min_full_opacity_frames) / (fade_in_frames + fade_out_frames))
            fade_in_frames = max(1, int(fade_in_frames * fade_ratio))
            fade_out_frames = max(1, int(fade_out_frames * fade_ratio))

        # Fade in at start
        if frame_idx < fade_in_frames:
            return frame_idx / fade_in_frames

        # Fade out at end
        if frame_idx >= total_frames - fade_out_frames:
            frames_remaining = total_frames - frame_idx
            return frames_remaining / fade_out_frames

        # Full opacity in middle
        return 1.0

    def _render_frame(
        self,
        message: str,
        width: int,
        height: int,
        alpha: float,
        is_bold: bool = False
    ) -> np.ndarray:
        """Render single frame of instruction overlay.

        Args:
            message: Instruction text
            width: Frame width
            height: Frame height
            alpha: Opacity (0.0 to 1.0)
            is_bold: Use bold font

        Returns:
            RGBA numpy array
        """
        # Create transparent image
        image = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)

        # Select font
        font = self.font_bold if is_bold else self.font_regular

        # Calculate max text width
        max_text_width = int(width * self.max_width_ratio)

        # Wrap text
        wrapped_text = TextRenderer.wrap_text(message, font, max_text_width, draw)

        # Measure wrapped text
        bbox = draw.multiline_textbbox((0, 0), wrapped_text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        # Background padding
        bg_padding = 20

        # Calculate position based on self.position
        if self.position == "bottom-center":
            x = (width - text_width) // 2
            y = height - text_height - self.padding - bg_padding
        elif self.position == "bottom-left":
            x = self.padding
            y = height - text_height - self.padding - bg_padding
        elif self.position == "bottom-right":
            x = width - text_width - self.padding
            y = height - text_height - self.padding - bg_padding
        else:
            # Default to bottom-center
            x = (width - text_width) // 2
            y = height - text_height - self.padding - bg_padding

        # Background rectangle (with alpha applied)
        bg_color = self.colors['instruction_bg']
        bg_color_alpha = (*bg_color[:3], int(bg_color[3] * alpha))

        bg_rect = [
            x - bg_padding,
            y - bg_padding,
            x + text_width + bg_padding,
            y + text_height + bg_padding
        ]

        draw.rounded_rectangle(bg_rect, radius=12, fill=bg_color_alpha)

        # Draw instruction text (with alpha applied)
        text_color = ProfessionalColorPalette.hex_to_rgba(self.hex_colors['text'], int(255 * alpha))
        draw.multiline_text((x, y), wrapped_text, font=font, fill=text_color, align='center')

        # Convert to numpy array
        return np.array(image)


if __name__ == "__main__":
    """Validation test for professional instruction generator."""
    import sys

    all_validation_failures = []
    total_tests = 0

    # Test 1: Generator initialization
    total_tests += 1
    try:
        generator = ProfessionalInstructionGenerator(
            style="modern",
            font_size=32,
            position="bottom-center"
        )
        if generator is None:
            all_validation_failures.append("Generator initialization returned None")
    except Exception as e:
        all_validation_failures.append(f"Generator initialization failed: {e}")

    # Test 2: Alpha calculation for fade-in
    total_tests += 1
    try:
        generator = ProfessionalInstructionGenerator()
        alpha_start = generator._calculate_alpha(0, 100, 25, 25)
        alpha_mid = generator._calculate_alpha(50, 100, 25, 25)
        alpha_end = generator._calculate_alpha(99, 100, 25, 25)

        if alpha_start > 0.1:
            all_validation_failures.append(f"Fade-in start alpha too high: {alpha_start} (expected ~0.0)")
        if alpha_mid < 0.99:
            all_validation_failures.append(f"Mid-sequence alpha too low: {alpha_mid} (expected ~1.0)")
        if alpha_end > 0.1:
            all_validation_failures.append(f"Fade-out end alpha too high: {alpha_end} (expected ~0.0)")
    except Exception as e:
        all_validation_failures.append(f"Alpha calculation failed: {e}")

    # Test 3: Single frame rendering
    total_tests += 1
    try:
        generator = ProfessionalInstructionGenerator(position="bottom-center")
        frame = generator._render_frame(
            message="Aim for uniform cuts for even cooking!",
            width=1920,
            height=1080,
            alpha=1.0,
            is_bold=False
        )

        if frame.shape != (1080, 1920, 4):
            all_validation_failures.append(f"Frame shape incorrect: expected (1080, 1920, 4), got {frame.shape}")
        if frame.dtype != np.uint8:
            all_validation_failures.append(f"Frame dtype incorrect: expected uint8, got {frame.dtype}")
        if np.all(frame[:, :, 3] == 0):
            all_validation_failures.append("Frame is completely transparent (no content rendered)")
    except Exception as e:
        all_validation_failures.append(f"Single frame rendering failed: {e}")

    # Test 4: Full sequence generation
    total_tests += 1
    try:
        generator = ProfessionalInstructionGenerator(position="bottom-center")
        frames = generator.generate_instruction_sequence(
            message="Keep stirring to prevent burning! This is a longer instruction that should wrap.",
            duration_frames=48,  # 2 seconds at 24fps
            image_size=(1920, 1080),
            confidence=0.85,
            fade_in_frames=25,
            fade_out_frames=25
        )

        if len(frames) != 48:
            all_validation_failures.append(f"Frame count incorrect: expected 48, got {len(frames)}")
        if not all(isinstance(f, np.ndarray) for f in frames):
            all_validation_failures.append("Not all generated frames are numpy arrays")
        if not all(f.shape == (1080, 1920, 4) for f in frames):
            all_validation_failures.append("Not all frames have correct shape")
    except Exception as e:
        all_validation_failures.append(f"Full sequence generation failed: {e}")

    # Test 5: Confidence filtering
    total_tests += 1
    try:
        generator = ProfessionalInstructionGenerator()
        # Low confidence should return transparent frames
        frames_low = generator.generate_instruction_sequence(
            message="Low confidence message",
            duration_frames=12,
            image_size=(1920, 1080),
            confidence=0.50,  # Below 0.70 threshold
            fade_in_frames=6,
            fade_out_frames=6
        )

        # High confidence should return rendered frames
        frames_high = generator.generate_instruction_sequence(
            message="High confidence message",
            duration_frames=12,
            image_size=(1920, 1080),
            confidence=0.90,
            fade_in_frames=6,
            fade_out_frames=6
        )

        # Low confidence should be transparent
        if not all(np.all(f[:, :, 3] == 0) for f in frames_low):
            all_validation_failures.append("Low confidence frames should be transparent")

        # High confidence should have content
        if all(np.all(f[:, :, 3] == 0) for f in frames_high):
            all_validation_failures.append("High confidence frames should have content")
    except Exception as e:
        all_validation_failures.append(f"Confidence filtering test failed: {e}")

    # Test 6: Text wrapping with long message
    total_tests += 1
    try:
        generator = ProfessionalInstructionGenerator(max_width_ratio=0.6)  # Narrow width to force wrapping
        long_message = "This is a very long instruction message that should definitely wrap to multiple lines when rendered at the bottom of the screen for better readability and user experience."

        frame = generator._render_frame(
            message=long_message,
            width=1920,
            height=1080,
            alpha=1.0,
            is_bold=False
        )

        if frame.shape != (1080, 1920, 4):
            all_validation_failures.append(f"Wrapped text frame shape incorrect")
    except Exception as e:
        all_validation_failures.append(f"Text wrapping test failed: {e}")

    # Test 7: Save sample outputs for visual inspection
    total_tests += 1
    try:
        generator = ProfessionalInstructionGenerator(position="bottom-center", font_size=36)

        test_messages = [
            ("Use a firm claw grip for safety", 0.92, False),
            ("WARNING: Keep stirring to prevent burning!", 0.88, True),
            ("Aim for uniform cuts for even cooking", 0.75, False),
        ]

        output_dir = Path("work/professional_test_outputs")
        output_dir.mkdir(parents=True, exist_ok=True)

        for idx, (msg, conf, bold) in enumerate(test_messages):
            frames = generator.generate_instruction_sequence(
                message=msg,
                duration_frames=12,
                image_size=(880, 720),  # Smaller test size
                confidence=conf,
                fade_in_frames=6,
                fade_out_frames=6,
                is_bold=bold
            )

            # Save middle frame
            img = Image.fromarray(frames[len(frames)//2])
            output_path = output_dir / f"instruction_sample_{idx+1}.png"
            img.save(output_path)

        logger.info(f"Sample instruction frames saved to: {output_dir}")
    except Exception as e:
        all_validation_failures.append(f"Sample output save failed: {e}")

    # Final validation result
    if all_validation_failures:
        print(f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:")
        for failure in all_validation_failures:
            print(f"  - {failure}")
        sys.exit(1)
    else:
        print(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        print("Professional instruction generator is validated and ready for use")
        print(f"Sample outputs saved to: work/professional_test_outputs/")
        sys.exit(0)
