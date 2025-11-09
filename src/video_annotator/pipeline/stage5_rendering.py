"""
Stage 5: Video Rendering Pipeline

Renders final video with annotations burned in using FFmpeg.
This is a basic implementation that will be enhanced in Phase 4 with
professional overlays.

Third-party packages:
- FFmpeg: https://ffmpeg.org/

Sample input: Original video + annotations JSON
Expected output: Rendered MP4 with overlays burned in
"""

import subprocess
import json
from pathlib import Path
from typing import Dict, Any, Optional

from loguru import logger

from ..utils.video_io import check_gpu_available, get_video_info
from ..utils.log_config import setup_logging


class VideoRenderer:
    """
    Render video with annotation overlays using FFmpeg.

    This is a basic implementation that adds simple text overlays.
    Will be enhanced in Phase 4 with professional arrows, callouts,
    and effects.

    Attributes:
        video_path: Path to input video
        annotations_path: Path to annotations JSON (optional for now)
        output_path: Path to output video
        has_gpu: Whether GPU encoding is available

    Example:
        >>> renderer = VideoRenderer(
        ...     "input.mp4",
        ...     "annotations.json",
        ...     "output.mp4"
        ... )
        >>> renderer.render()
    """

    def __init__(
        self,
        video_path: str,
        annotations_path: Optional[str],
        output_path: str
    ):
        """
        Initialize video renderer.

        Args:
            video_path: Path to input video file
            annotations_path: Path to annotations JSON (optional for basic version)
            output_path: Path to output video file
        """
        self.video_path = str(video_path)
        self.annotations_path = str(annotations_path) if annotations_path else None
        self.output_path = str(output_path)

        # Check GPU availability
        self.has_gpu = check_gpu_available()

        # Load annotations if available
        self.annotations = self._load_annotations() if self.annotations_path else None

        # Get video info
        self.video_info = get_video_info(self.video_path)

    def _load_annotations(self) -> Optional[Dict[str, Any]]:
        """
        Load annotations from JSON file.

        Returns:
            dict: Annotations data or None if file doesn't exist
        """
        if not self.annotations_path or not Path(self.annotations_path).exists():
            logger.warning(f"Annotations file not found: {self.annotations_path}")
            return None

        try:
            with open(self.annotations_path, 'r') as f:
                data = json.load(f)
                logger.info(f"Loaded annotations from {self.annotations_path}")
                return data
        except Exception as e:
            logger.error(f"Failed to load annotations: {e}")
            return None

    def render(self):
        """
        Render video with overlays using FFmpeg.

        For this basic implementation, we add a simple watermark text.
        In Phase 4, this will be replaced with complex multi-layer compositing.
        """
        logger.info(f"Starting video rendering...")
        logger.info(f"Input: {self.video_path}")
        logger.info(f"Output: {self.output_path}")
        logger.info(f"GPU encoding: {'Yes' if self.has_gpu else 'No'}")

        # For now, just render with a simple watermark
        # Phase 4 will add professional overlays
        self._render_basic_watermark()

        logger.success(f"Rendering complete: {self.output_path}")

    def _render_basic_watermark(self):
        """
        Render video with basic text watermark.

        This is a placeholder for Phase 4 professional overlay system.
        """
        logger.info("Rendering with basic watermark...")

        # Determine encoder based on GPU availability
        if self.has_gpu:
            encoder = 'h264_nvenc'
            preset = 'p4'
            extra_args = []
        else:
            encoder = 'libx264'
            preset = 'medium'
            extra_args = ['-crf', '23']

        # Build FFmpeg command
        # Add simple text overlay: "Annotated Tutorial"
        cmd = [
            'ffmpeg',
            '-i', self.video_path,
            '-vf', (
                "drawtext="
                "text='Annotated Tutorial':"
                "x=10:y=10:"
                "fontsize=24:"
                "fontcolor=white:"
                "box=1:"
                "boxcolor=black@0.5:"
                "boxborderw=5"
            ),
            '-c:v', encoder,
            '-preset', preset,
            '-b:v', '12M',
            *extra_args,
            '-c:a', 'copy',  # Copy audio stream without re-encoding
            '-y',  # Overwrite output
            self.output_path
        ]

        logger.debug(f"FFmpeg command: {' '.join(cmd)}")

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True
            )

            logger.info("FFmpeg encoding completed successfully")

        except subprocess.CalledProcessError as e:
            logger.error(f"FFmpeg encoding failed!")
            logger.error(f"Return code: {e.returncode}")
            logger.error(f"Error output: {e.stderr[-1000:]}")  # Last 1000 chars
            raise RuntimeError(f"Video rendering failed: {e.stderr}")

    def _get_encoder_params(self) -> Dict[str, Any]:
        """
        Get encoder parameters based on GPU availability.

        Returns:
            dict: Encoder configuration
        """
        if self.has_gpu:
            return {
                'codec': 'h264_nvenc',
                'preset': 'p4',
                'bitrate': '12M',
                'extra_args': []
            }
        else:
            return {
                'codec': 'libx264',
                'preset': 'medium',
                'bitrate': '12M',
                'extra_args': ['-crf', '23']
            }


if __name__ == "__main__":
    """
    Validation: Test basic video rendering.
    """
    import sys
    import shutil

    # Setup logging
    setup_logging(level="INFO")

    logger.info("=" * 60)
    logger.info("Stage 5: Video Rendering Validation")
    logger.info("=" * 60)

    # Create test directory
    test_dir = Path("test_stage5_output")
    test_dir.mkdir(exist_ok=True)

    try:
        # Create test video
        logger.info("\n[Setup] Creating test video...")

        test_video = test_dir / "test_input.mp4"

        cmd = [
            'ffmpeg', '-y',
            '-f', 'lavfi',
            '-i', 'testsrc=duration=2:size=640x480:rate=30',
            '-c:v', 'libx264', '-preset', 'ultrafast',
            str(test_video)
        ]

        result = subprocess.run(cmd, capture_output=True)
        if result.returncode != 0:
            logger.error("Failed to create test video")
            sys.exit(1)

        logger.success(f"Created test video: {test_video}")

        # Create dummy annotations file
        annotations_file = test_dir / "annotations.json"
        with open(annotations_file, 'w') as f:
            json.dump({
                "video_path": str(test_video),
                "annotations": []
            }, f)

        logger.info(f"Created dummy annotations: {annotations_file}")

        # Test: Render video
        logger.info("\n[Test] Rendering video with basic watermark...")

        output_video = test_dir / "test_output.mp4"

        renderer = VideoRenderer(
            str(test_video),
            str(annotations_file),
            str(output_video)
        )

        renderer.render()

        # Validate output
        logger.info("\n[Validation] Checking output...")

        assert output_video.exists(), "Output video should exist"
        logger.info("✓ Output file exists")

        # Check output video metadata
        output_info = get_video_info(str(output_video))
        logger.info(f"✓ Output video: {output_info['width']}x{output_info['height']} "
                   f"@ {output_info['fps']:.2f} fps")

        assert output_info['width'] == 640, "Width should match input"
        assert output_info['height'] == 480, "Height should match input"
        assert output_info['fps'] == 30.0, "FPS should match input"

        logger.info("✓ Output video metadata matches input")

        # Check file size (should be larger than 0)
        output_size = output_video.stat().st_size
        assert output_size > 0, "Output file should have content"
        logger.info(f"✓ Output file size: {output_size:,} bytes")

        logger.info("\n" + "=" * 60)
        logger.success("✅ ALL VALIDATIONS PASSED")
        logger.success(f"Basic rendering works with {'GPU' if renderer.has_gpu else 'CPU'} encoding")
        logger.info("=" * 60)

    except Exception as e:
        logger.exception(f"Validation failed: {e}")
        sys.exit(1)

    finally:
        # Cleanup
        logger.info("\n[Cleanup] Removing test files...")
        if test_dir.exists():
            shutil.rmtree(test_dir)
        logger.info("Cleanup complete")

    logger.info("\n✅ Stage 5: Basic Rendering - VALIDATED")
