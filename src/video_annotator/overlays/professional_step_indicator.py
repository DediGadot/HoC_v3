"""
Professional Step Indicator Generator

This module generates clean, minimalist step counter overlays for professional-mode
video annotations. Displays "X / Y" style step numbers with smooth fade animations.

Design: Modern Minimal
- Position: Top-left corner
- Typography: Inter Medium 24px, white text
- Background: Subtle dark rounded rectangle
- Animation: 25-frame fade in/out (prominent transitions)

Third-party packages:
- PIL/Pillow: https://pillow.readthedocs.io/
- NumPy: https://numpy.org/doc/

Sample Input:
    generator = ProfessionalStepIndicatorGenerator(style="modern", position="top-left")
    frames = generator.generate_step_indicator_sequence(
        step_number=1, total_steps=12, step_title="Prepare ingredients",
        duration_frames=144, image_size=(1920, 1080)
    )

Expected Output:
    List of PNG frames (RGBA numpy arrays) with step indicator overlay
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


class ProfessionalStepIndicatorGenerator:
    """Professional step counter overlay generator.

    Generates clean, minimalist step indicators for video overlays with
    smooth fade in/out animations and modern typography.
    """

    def __init__(
        self,
        style: str = "modern",
        font_size: int = 24,
        position: str = "top-left",
        padding: Tuple[int, int] = (30, 30)
    ):
        """Initialize professional step indicator generator.

        Args:
            style: Color palette style ("modern")
            font_size: Font size in pixels (default: 24)
            position: Position on screen ("top-left", "top-center", "top-right")
            padding: (x, y) padding from edge in pixels
        """
        self.style = style
        self.font_size = font_size
        self.position = position
        self.padding = padding

        # Load color palette
        self.colors = ProfessionalColorPalette.get_rgba_palette(style)
        self.hex_colors = ProfessionalColorPalette.get_palette(style)

        # Load fonts
        self.font_medium = ProfessionalFontLoader.load("Inter", font_size, "medium")
        self.font_bold = ProfessionalFontLoader.load("Inter", font_size, "bold")

        logger.info(f"ProfessionalStepIndicatorGenerator initialized (style={style}, size={font_size})")

    def generate_step_indicator_sequence(
        self,
        step_number: int,
        total_steps: int,
        step_title: str,
        duration_frames: int,
        image_size: Tuple[int, int],
        fade_in_frames: int = 25,
        fade_out_frames: int = 25
    ) -> List[np.ndarray]:
        """Generate PNG sequence for step indicator with fade animations.

        Args:
            step_number: Current step number (1-indexed)
            total_steps: Total number of steps
            step_title: Title of the current step
            duration_frames: Total duration in frames
            image_size: (width, height) of output frames
            fade_in_frames: Number of frames for fade-in animation (default: 25)
            fade_out_frames: Number of frames for fade-out animation (default: 25)

        Returns:
            List of RGBA numpy arrays (PNG frames)
        """
        frames = []
        width, height = image_size

        for frame_idx in range(duration_frames):
            # Calculate alpha based on fade in/out
            alpha = self._calculate_alpha(frame_idx, duration_frames, fade_in_frames, fade_out_frames)

            # Render frame
            frame = self._render_frame(
                step_number, total_steps, step_title,
                width, height, alpha
            )
            frames.append(frame)

        logger.info(f"Generated {len(frames)} step indicator frames (Step {step_number}/{total_steps})")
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
        step_number: int,
        total_steps: int,
        step_title: str,
        width: int,
        height: int,
        alpha: float
    ) -> np.ndarray:
        """Render single frame of step indicator.

        Args:
            step_number: Current step number
            total_steps: Total number of steps
            step_title: Title of current step
            width: Frame width
            height: Frame height
            alpha: Opacity (0.0 to 1.0)

        Returns:
            RGBA numpy array
        """
        # Create transparent image
        image = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)

        # Step counter text (e.g., "1 / 12")
        counter_text = f"{step_number} / {total_steps}"

        # Measure counter text
        bbox = draw.textbbox((0, 0), counter_text, font=self.font_bold)
        counter_width = bbox[2] - bbox[0]
        counter_height = bbox[3] - bbox[1]

        # Calculate position based on self.position
        if self.position == "top-left":
            x = self.padding[0]
            y = self.padding[1]
        elif self.position == "top-center":
            x = (width - counter_width) // 2
            y = self.padding[1]
        elif self.position == "top-right":
            x = width - counter_width - self.padding[0]
            y = self.padding[1]
        else:
            # Default to top-left
            x = self.padding[0]
            y = self.padding[1]

        # Background padding
        bg_padding = 12

        # Background rectangle (with alpha applied)
        bg_color = self.colors['step_indicator_bg']
        bg_color_alpha = (*bg_color[:3], int(bg_color[3] * alpha))

        bg_rect = [
            x - bg_padding,
            y - bg_padding,
            x + counter_width + bg_padding,
            y + counter_height + bg_padding
        ]

        draw.rounded_rectangle(bg_rect, radius=8, fill=bg_color_alpha)

        # Draw counter text (with alpha applied)
        text_color = ProfessionalColorPalette.hex_to_rgba(self.hex_colors['text'], int(255 * alpha))
        draw.text((x, y), counter_text, font=self.font_bold, fill=text_color)

        # Convert to numpy array
        return np.array(image)


if __name__ == "__main__":
    """Validation test for professional step indicator generator."""
    import sys

    all_validation_failures = []
    total_tests = 0

    # Test 1: Generator initialization
    total_tests += 1
    try:
        generator = ProfessionalStepIndicatorGenerator(
            style="modern",
            font_size=24,
            position="top-left"
        )
        if generator is None:
            all_validation_failures.append("Generator initialization returned None")
    except Exception as e:
        all_validation_failures.append(f"Generator initialization failed: {e}")

    # Test 2: Alpha calculation for fade-in
    total_tests += 1
    try:
        generator = ProfessionalStepIndicatorGenerator()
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
        generator = ProfessionalStepIndicatorGenerator(position="top-left")
        frame = generator._render_frame(
            step_number=1,
            total_steps=12,
            step_title="Prepare ingredients",
            width=1920,
            height=1080,
            alpha=1.0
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
        generator = ProfessionalStepIndicatorGenerator(position="top-left")
        frames = generator.generate_step_indicator_sequence(
            step_number=1,
            total_steps=12,
            step_title="Prepare ingredients",
            duration_frames=48,  # 2 seconds at 24fps
            image_size=(1920, 1080),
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

    # Test 5: Position variants
    total_tests += 1
    try:
        positions = ["top-left", "top-center", "top-right"]
        for pos in positions:
            gen = ProfessionalStepIndicatorGenerator(position=pos)
            frame = gen._render_frame(1, 12, "Test", 1920, 1080, 1.0)
            if frame.shape != (1080, 1920, 4):
                all_validation_failures.append(f"Position '{pos}' generated incorrect frame shape")
    except Exception as e:
        all_validation_failures.append(f"Position variants test failed: {e}")

    # Test 6: Save sample output for visual inspection
    total_tests += 1
    try:
        generator = ProfessionalStepIndicatorGenerator(position="top-left", font_size=28)
        frames = generator.generate_step_indicator_sequence(
            step_number=3,
            total_steps=8,
            step_title="Sauté vegetables",
            duration_frames=12,
            image_size=(880, 720),  # Smaller test size
            fade_in_frames=6,
            fade_out_frames=6
        )

        # Save first, middle, and last frame for inspection
        output_dir = Path("work/professional_test_outputs")
        output_dir.mkdir(parents=True, exist_ok=True)

        for idx in [0, len(frames)//2, len(frames)-1]:
            img = Image.fromarray(frames[idx])
            output_path = output_dir / f"step_indicator_frame_{idx:03d}.png"
            img.save(output_path)

        logger.info(f"Sample frames saved to: {output_dir}")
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
        print("Professional step indicator generator is validated and ready for use")
        print(f"Sample outputs saved to: work/professional_test_outputs/")
        sys.exit(0)
