"""
Stage 5: Enhanced Video Rendering with Multi-Layer Compositing

This module renders the final annotated video by compositing all overlay
PNG sequences from Stage 4 onto the original video using FFmpeg's complex
filter chains.

Third-party packages:
- FFmpeg: https://ffmpeg.org/

Sample input: video.mp4 + overlay_manifest.json
Expected output: Fully annotated video with all overlays composited
"""

import subprocess
import json
from pathlib import Path
from typing import Dict, List, Any, Optional

from loguru import logger

from ..utils.video_io import check_gpu_available, get_video_info
from ..utils.log_config import setup_logging


class EnhancedVideoRenderer:
    """
    Render video with professional multi-layer overlay compositing.

    This class takes the original video and overlay manifest from Stage 4,
    then uses FFmpeg to composite all overlay layers into a professional
    tutorial video with annotations burned in.

    Attributes:
        video_path: Path to input video
        overlay_manifest_path: Path to overlay manifest JSON
        output_path: Path to output video
        has_gpu: Whether GPU encoding is available

    Example:
        >>> renderer = EnhancedVideoRenderer(
        ...     video_path="cooking.mp4",
        ...     overlay_manifest_path="work/overlays/overlay_manifest.json",
        ...     output_path="cooking_annotated.mp4"
        ... )
        >>> renderer.render()
    """

    def __init__(
        self,
        video_path: str,
        overlay_manifest_path: str,
        output_path: str,
        bitrate: str = "12M",
        detections_path: Optional[str] = None,
        annotations_path: Optional[str] = None,
        professional_mode: bool = False
    ):
        """
        Initialize enhanced video renderer.

        Args:
            video_path: Path to input video file
            overlay_manifest_path: Path to overlay manifest JSON from Stage 4
            output_path: Path to output video file
            bitrate: Target bitrate (e.g., "12M" for 12 Mbps)
            detections_path: Optional path to detections for professional bbox rendering
            annotations_path: Optional path to annotations for professional mode context
            professional_mode: Enable professional mode features (default: False)
        """
        self.professional_mode = professional_mode
        self.detections_path = detections_path
        self.annotations_path = annotations_path
        self.video_path = str(video_path)
        self.overlay_manifest_path = str(overlay_manifest_path)
        self.output_path = str(output_path)
        self.bitrate = bitrate

        # Check GPU availability
        self.has_gpu = check_gpu_available()

        logger.info(f"GPU encoding available: {self.has_gpu}")

        # Load overlay manifest
        self.manifest = self._load_manifest()

        # Get video info
        self.video_info = get_video_info(self.video_path)

        logger.info(
            f"Video: {self.video_info['width']}x{self.video_info['height']} "
            f"@ {self.video_info['fps']:.2f} fps, {self.video_info['duration']:.1f}s"
        )

    def _load_manifest(self) -> Dict[str, Any]:
        """
        Load overlay manifest from JSON file.

        Returns:
            dict: Overlay manifest data

        Raises:
            FileNotFoundError: If manifest file doesn't exist
        """
        manifest_path = Path(self.overlay_manifest_path)

        if not manifest_path.exists():
            raise FileNotFoundError(f"Overlay manifest not found: {manifest_path}")

        with open(manifest_path, 'r') as f:
            manifest = json.load(f)

        logger.info(
            f"Loaded manifest: {len(manifest.get('overlay_tracks', {}))} overlay tracks"
        )

        return manifest

    def render(self):
        """
        Render video with all overlay layers composited.

        Uses FFmpeg's complex filter chains to composite multiple overlay
        PNG sequences onto the original video.

        Raises:
            RuntimeError: If FFmpeg rendering fails
        """
        logger.info("=" * 70)
        logger.info("Starting Enhanced Video Rendering")
        logger.info("=" * 70)

        overlay_tracks = self.manifest.get('overlay_tracks', {})

        if not overlay_tracks:
            logger.warning("No overlay tracks found, copying original video")
            self._simple_copy()
            return

        logger.info(f"Compositing {len(overlay_tracks)} overlay tracks")

        # Build FFmpeg command with complex filter
        cmd = self._build_ffmpeg_command(overlay_tracks)

        # Log command (truncated for readability)
        logger.debug(f"FFmpeg command: {' '.join(cmd[:10])}... ({len(cmd)} args total)")

        # Execute FFmpeg
        logger.info("Running FFmpeg (this may take a few minutes)...")

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            logger.error(f"FFmpeg failed with return code {result.returncode}")
            logger.error(f"FFmpeg stderr:\n{result.stderr}")
            raise RuntimeError(f"FFmpeg rendering failed: {result.stderr}")

        # Verify output
        output_path = Path(self.output_path)

        if not output_path.exists():
            raise RuntimeError(f"Output file not created: {output_path}")

        output_size = output_path.stat().st_size
        output_info = get_video_info(str(output_path))

        logger.success(f"Rendering complete!")
        logger.info(f"Output: {output_path}")
        logger.info(f"Size: {output_size / 1024 / 1024:.1f} MB")
        logger.info(
            f"Video: {output_info['width']}x{output_info['height']} "
            f"@ {output_info['fps']:.2f} fps, {output_info['bitrate'] / 1_000_000:.1f} Mbps"
        )

        logger.info("=" * 70)
        logger.success("Enhanced Video Rendering Complete")
        logger.info("=" * 70)

    def _build_ffmpeg_command(self, overlay_tracks: Dict[str, Any]) -> List[str]:
        """
        Build FFmpeg command for multi-layer compositing.

        This builds a complete FFmpeg filter chain that:
        1. Loads each overlay PNG sequence as a separate input
        2. Overlays them onto the base video in sequence
        3. Uses frame-based enabling to show overlays only during their time range

        Args:
            overlay_tracks: Dictionary of overlay track specifications

        Returns:
            list: FFmpeg command arguments
        """
        cmd = ['ffmpeg', '-y']  # -y to overwrite output file

        # Input 0: original video
        cmd.extend(['-i', self.video_path])

        if not overlay_tracks:
            logger.warning("No overlay tracks found, performing simple re-encode")
            # No overlays, just re-encode
            if self.has_gpu:
                cmd.extend([
                    '-c:v', 'h264_nvenc',
                    '-preset', 'p4',
                    '-b:v', self.bitrate,
                    '-c:a', 'copy'
                ])
            else:
                cmd.extend([
                    '-c:v', 'libx264',
                    '-preset', 'medium',
                    '-b:v', self.bitrate,
                    '-c:a', 'copy'
                ])
            cmd.append(self.output_path)
            return cmd

        logger.info(f"Building FFmpeg filter chain for {len(overlay_tracks)} overlay tracks")

        # Get the directory where we should look for overlay files
        # The manifest file paths are relative to the current working directory
        # So we don't need to resolve them - just use them as-is

        # Add each overlay track as a separate input
        input_index = 1
        track_inputs = {}  # track_id -> (input_index, start_frame, end_frame)

        for track_id, track_info in overlay_tracks.items():
            files = track_info.get('files', [])
            start_frame = track_info.get('start_frame', 0)
            end_frame = track_info.get('end_frame', 0)

            if not files:
                logger.warning(f"Track {track_id} has no files, skipping")
                continue

            # Get the first file to determine the pattern
            # Paths in manifest are relative to the overlay manifest directory
            manifest_dir = Path(self.overlay_manifest_path).parent
            first_file = manifest_dir / files[0]  # Make absolute
            overlay_dir = first_file.parent

            # Extract base name (everything before "_frame_")
            base_name = first_file.stem.rsplit('_frame_', 1)[0]

            # Build the pattern for FFmpeg image2 demuxer (use absolute path)
            pattern = str(overlay_dir / f"{base_name}_frame_%06d.png")

            # IMPORTANT: FFmpeg's image2 demuxer needs to know what frame number to start from
            # Our PNG files are numbered starting from the video frame number (e.g., 000144)
            # So we need to tell FFmpeg to start_number from start_frame
            logger.debug(f"Track {track_id}: pattern={pattern}, frames {start_frame}-{end_frame}")

            # Add as FFmpeg input using image2 demuxer
            # start_number tells FFmpeg what frame number the files start at
            cmd.extend([
                '-framerate', str(self.manifest['fps']),
                '-start_number', str(start_frame),
                '-i', pattern
            ])

            track_inputs[track_id] = (input_index, start_frame, end_frame)
            input_index += 1

        # Check if we actually have any valid overlay tracks
        if not track_inputs:
            logger.warning("No valid overlay tracks with files found, performing simple re-encode")
            # Reset command and do simple re-encode
            cmd = ['ffmpeg', '-y', '-i', self.video_path]
            if self.has_gpu:
                cmd.extend([
                    '-c:v', 'h264_nvenc',
                    '-preset', 'p4',
                    '-b:v', self.bitrate,
                    '-c:a', 'copy'
                ])
            else:
                cmd.extend([
                    '-c:v', 'libx264',
                    '-preset', 'medium',
                    '-b:v', self.bitrate,
                    '-c:a', 'copy'
                ])
            cmd.append(self.output_path)
            return cmd

        # Build the filter_complex chain
        filter_parts = []
        current_label = '[0:v]'

        for i, (track_id, (input_idx, start_frame, end_frame)) in enumerate(track_inputs.items()):
            # Prepare the overlay input stream
            # Convert to yuva420p for proper alpha channel handling
            ov_label = f'[ov{i}]'
            filter_parts.append(f'[{input_idx}:v]format=yuva420p{ov_label}')

            # Apply overlay to current stream
            # Last overlay outputs to [out], others to temporary labels
            is_last = (i == len(track_inputs) - 1)
            output_label = '[out]' if is_last else f'[tmp{i}]'

            # Enable expression: show overlay from start_frame to end_frame-1
            # Note: end_frame is exclusive (Python convention), so we use end_frame-1
            enable_expr = f'between(n,{start_frame},{end_frame-1})'

            # Overlay filter: position at 0,0 (top-left), enable based on frame number
            overlay_filter = f'{current_label}{ov_label}overlay=0:0:format=auto:shortest=0:enable=\'{enable_expr}\'{output_label}'
            filter_parts.append(overlay_filter)

            # Update current stream for next iteration
            current_label = f'[tmp{i}]'

            logger.debug(f"Overlay {i}: input[{input_idx}] -> frames {start_frame}-{end_frame-1}")

        # Join all filter parts with semicolons
        filter_complex = ';'.join(filter_parts)

        logger.debug(f"Filter complex: {filter_complex[:200]}...")

        # Apply the filter complex
        cmd.extend(['-filter_complex', filter_complex])

        # Map the output stream and audio
        cmd.extend(['-map', '[out]'])
        cmd.extend(['-map', '0:a?'])  # Copy audio if present (? makes it optional)

        # Encoding settings
        if self.has_gpu:
            # GPU encoding with NVENC
            cmd.extend([
                '-c:v', 'h264_nvenc',
                '-preset', 'p4',  # P4 = medium quality/speed
                '-b:v', self.bitrate,
                '-c:a', 'copy'
            ])
            logger.info("Using GPU encoding (h264_nvenc)")
        else:
            # CPU encoding with x264
            cmd.extend([
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-b:v', self.bitrate,
                '-crf', '23',  # Constant rate factor for quality
                '-c:a', 'copy'
            ])
            logger.info("Using CPU encoding (libx264)")

        # Output file
        cmd.append(self.output_path)

        return cmd

    def _simple_copy(self):
        """
        Simple copy of original video when no overlays are present.
        """
        logger.info("Copying original video to output")

        cmd = [
            'ffmpeg', '-y',
            '-i', self.video_path,
            '-c', 'copy',  # Stream copy (fast, no re-encoding)
            self.output_path
        ]

        result = subprocess.run(cmd, capture_output=True)

        if result.returncode != 0:
            raise RuntimeError("Video copy failed")

        logger.success(f"Video copied to {self.output_path}")


if __name__ == "__main__":
    """
    Validation: Test enhanced video rendering with mock data.
    """
    import sys
    import shutil

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Stage 5: Enhanced Video Rendering Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    # Create test directory
    test_dir = Path("test_stage5_output")
    test_dir.mkdir(exist_ok=True)

    try:
        # Test 1: Create test video
        total_tests += 1
        logger.info("\n[Test 1] Creating test video...")

        test_video = test_dir / "test.mp4"

        cmd = [
            'ffmpeg', '-y', '-f', 'lavfi',
            '-i', 'testsrc=duration=2:size=640x480:rate=30',
            '-c:v', 'libx264', '-preset', 'ultrafast',
            str(test_video)
        ]

        result = subprocess.run(cmd, capture_output=True)

        if result.returncode != 0:
            all_validation_failures.append("Test 1: Failed to create test video")
        else:
            logger.success(f"✓ Created test video: {test_video}")

        # Test 2: Create mock overlay manifest
        total_tests += 1
        logger.info("\n[Test 2] Creating mock overlay manifest...")

        mock_manifest = {
            "video_path": str(test_video),
            "template_name": "test_template",
            "video_size": (640, 480),
            "total_frames": 60,
            "fps": 30.0,
            "overlay_tracks": {}  # Empty for basic test
        }

        manifest_path = test_dir / "overlay_manifest.json"
        with open(manifest_path, 'w') as f:
            json.dump(mock_manifest, f)

        logger.success("✓ Created mock manifest")

        # Test 3: Initialize renderer
        total_tests += 1
        logger.info("\n[Test 3] Initializing enhanced renderer...")

        try:
            renderer = EnhancedVideoRenderer(
                video_path=str(test_video),
                overlay_manifest_path=str(manifest_path),
                output_path=str(test_dir / "output.mp4")
            )

            logger.success("✓ Renderer initialized")
            logger.info(f"  Video: {renderer.video_info['width']}x{renderer.video_info['height']}")
            logger.info(f"  GPU available: {renderer.has_gpu}")

        except Exception as e:
            all_validation_failures.append(f"Test 3: Renderer init failed: {e}")

        # Test 4: Render video
        if not all_validation_failures:
            total_tests += 1
            logger.info("\n[Test 4] Rendering video...")

            try:
                renderer.render()

                output_file = test_dir / "output.mp4"

                if not output_file.exists():
                    all_validation_failures.append("Test 4: Output file not created")
                elif output_file.stat().st_size == 0:
                    all_validation_failures.append("Test 4: Output file is empty")
                else:
                    logger.success(f"✓ Video rendered: {output_file.stat().st_size} bytes")

            except Exception as e:
                all_validation_failures.append(f"Test 4: Rendering failed: {e}")

        # Test 5: Verify output video properties
        if not all_validation_failures:
            total_tests += 1
            logger.info("\n[Test 5] Verifying output video...")

            try:
                output_info = get_video_info(str(test_dir / "output.mp4"))

                if output_info['width'] != 640:
                    all_validation_failures.append(
                        f"Test 5: Expected width 640, got {output_info['width']}"
                    )
                elif output_info['height'] != 480:
                    all_validation_failures.append(
                        f"Test 5: Expected height 480, got {output_info['height']}"
                    )
                else:
                    logger.success(f"✓ Output video verified: {output_info['width']}x{output_info['height']}")
                    logger.info(f"  Codec: {output_info['codec']}")
                    logger.info(f"  FPS: {output_info['fps']:.1f}")
                    logger.info(f"  Duration: {output_info['duration']:.1f}s")

            except Exception as e:
                all_validation_failures.append(f"Test 5: Verification failed: {e}")

    except Exception as e:
        all_validation_failures.append(f"Unexpected error: {e}")
        logger.exception("Validation encountered an exception")

    finally:
        # Cleanup
        logger.info("\n[Cleanup] Removing test files...")
        if test_dir.exists():
            shutil.rmtree(test_dir)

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
        logger.success("Enhanced video renderer is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
