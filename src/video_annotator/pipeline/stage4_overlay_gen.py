"""
Stage 4: Overlay Generation Pipeline

This stage loads the annotation timeline from Stage 3 and generates all
visual overlays (arrows, callouts, effects) as PNG sequences ready for
video compositing in Stage 5.

Third-party packages:
- PIL (Pillow): https://pillow.readthedocs.io/
- numpy: https://numpy.org/doc/

Sample input: annotations.json
Expected output: PNG sequences + overlay_manifest.json
"""

import json
from pathlib import Path
from typing import Dict, List, Any, Tuple
import numpy as np
from PIL import Image

from loguru import logger

from ..utils.video_io import get_video_info
from ..utils.log_config import progress_bar
from ..overlays.arrows import ArrowGenerator
from ..overlays.callouts import CalloutGenerator


class OverlayGenerationPipeline:
    """
    Pipeline for generating all video overlays from annotation timeline.

    This class orchestrates the overlay generation process:
    1. Loads annotation timeline from Stage 3
    2. For each overlay specification, generates PNG sequence
    3. Creates overlay manifest for Stage 5 compositing

    Attributes:
        video_path: Path to input video
        annotations: Annotation timeline from Stage 3
        output_dir: Directory for overlay PNG sequences
        video_width: Video width in pixels
        video_height: Video height in pixels

    Example:
        >>> pipeline = OverlayGenerationPipeline(
        ...     video_path="cooking.mp4",
        ...     annotations_path="work/cooking_annotations.json",
        ...     output_dir=Path("work/overlays")
        ... )
        >>> manifest = pipeline.process()
        >>> print(f"Generated {len(manifest)} overlay tracks")
    """

    def __init__(
        self,
        video_path: str,
        annotations_path: str,
        output_dir: Path
    ):
        """
        Initialize overlay generation pipeline.

        Args:
            video_path: Path to input video file
            annotations_path: Path to Stage 3 annotations JSON
            output_dir: Directory to save overlay PNG sequences
        """
        self.video_path = str(video_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Load annotations
        logger.info(f"Loading annotations from {annotations_path}")
        with open(annotations_path, 'r') as f:
            annotations_data = json.load(f)

        self.annotations = annotations_data['annotations']
        self.template_name = annotations_data['template_name']
        self.metadata = annotations_data.get('metadata', {})

        logger.info(
            f"Loaded annotations: {len(self.annotations)} steps, "
            f"template='{self.template_name}'"
        )

        # Get video info for dimensions
        video_info = get_video_info(self.video_path)
        self.video_width = video_info['width']
        self.video_height = video_info['height']
        self.video_fps = video_info['fps']
        self.video_frame_count = video_info['frame_count']

        logger.info(
            f"Video: {self.video_width}x{self.video_height} @ {self.video_fps} fps, "
            f"{self.video_frame_count} frames"
        )

        # Initialize generators
        self.arrow_gen = ArrowGenerator(color="#FF6B6B", width=5)
        self.callout_gen = CalloutGenerator(
            text_color="#FFFFFF",
            bg_color="#000000AA",
            font_size=36
        )

    def process(self) -> Dict[str, Any]:
        """
        Run complete overlay generation pipeline.

        Returns:
            dict: Overlay manifest with frame-to-file mappings

        Example:
            >>> manifest = pipeline.process()
            >>> print(manifest.keys())
            dict_keys(['overlays', 'total_frames', 'video_size'])
        """
        logger.info("=" * 70)
        logger.info("Starting Overlay Generation Pipeline")
        logger.info("=" * 70)

        # Collect all overlays from all steps
        all_overlays = []
        for annotation in self.annotations:
            all_overlays.extend(annotation.get('overlays', []))

        logger.info(f"Total overlays to generate: {len(all_overlays)}")

        # Generate each overlay
        overlay_tracks = {}

        for i, overlay_spec in enumerate(progress_bar(
            all_overlays,
            desc="Generating overlays"
        )):
            logger.debug(f"Processing overlay {i+1}/{len(all_overlays)}: {overlay_spec.get('overlay_id')}")

            overlay_type = overlay_spec.get('type')

            if overlay_type == 'arrow':
                track = self._generate_arrow_overlay(overlay_spec)
            elif overlay_type == 'callout':
                track = self._generate_callout_overlay(overlay_spec)
            elif overlay_type == 'step_counter':
                track = self._generate_step_counter(overlay_spec)
            else:
                logger.warning(f"Unknown overlay type: {overlay_type}")
                continue

            if track:
                overlay_tracks[overlay_spec['overlay_id']] = track

        logger.success(f"Generated {len(overlay_tracks)} overlay tracks")

        # Create manifest
        manifest = {
            "video_path": self.video_path,
            "template_name": self.template_name,
            "video_size": (self.video_width, self.video_height),
            "total_frames": self.video_frame_count,
            "fps": self.video_fps,
            "overlay_tracks": overlay_tracks
        }

        # Save manifest
        manifest_path = self.output_dir / "overlay_manifest.json"
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2)

        logger.success(f"Overlay manifest saved: {manifest_path}")

        logger.info("=" * 70)
        logger.success("Overlay Generation Pipeline Complete")
        logger.info("=" * 70)

        return manifest

    def _generate_arrow_overlay(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate arrow overlay PNG sequence.

        Args:
            spec: Arrow overlay specification

        Returns:
            dict: Overlay track info with file paths
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        duration = end_frame - start_frame

        # Get positions (for now, use fixed positions - in full implementation
        # these would come from object tracking)
        start_pos = (self.video_width // 4, self.video_height // 4)
        end_pos = (self.video_width // 2, self.video_height // 2)

        logger.debug(f"Generating arrow: {start_pos} → {end_pos}, {duration} frames")

        # Generate arrow sequence
        arrow_frames = self.arrow_gen.generate_arrow_sequence(
            start_pos=start_pos,
            end_pos=end_pos,
            duration_frames=duration,
            image_size=(self.video_width, self.video_height),
            animation=spec.get('animation', 'bezier_ease_in_out')
        )

        # Save frames
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for i, frame in enumerate(arrow_frames):
            frame_num = start_frame + i
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            # Save as PNG
            img = Image.fromarray(frame)
            img.save(filepath)

            frame_files.append(str(filepath))

        return {
            "type": "arrow",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir)
        }

    def _generate_callout_overlay(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate callout overlay (static or sequence).

        Args:
            spec: Callout overlay specification

        Returns:
            dict: Overlay track info
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        text = spec.get('text', 'Label')

        # Position (for now, centered - in full implementation from tracking)
        position = (self.video_width // 2, self.video_height // 3)

        logger.debug(f"Generating callout: '{text}' at {position}")

        # Generate callout image
        callout_img = self.callout_gen.generate_callout(
            text=text,
            position=position,
            image_size=(self.video_width, self.video_height),
            style=spec.get('style', 'rounded_rectangle')
        )

        # Save callout (same image for all frames)
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for frame_num in range(start_frame, end_frame + 1):
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            # Save as PNG
            img = Image.fromarray(callout_img)
            img.save(filepath)

            frame_files.append(str(filepath))

        return {
            "type": "callout",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir)
        }

    def _generate_step_counter(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate step counter overlay.

        Args:
            spec: Step counter specification

        Returns:
            dict: Overlay track info
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        text = spec.get('text', 'Step 1/4')
        position_str = spec.get('position', 'top_right')

        # Map position string to coordinates
        position_map = {
            'top_left': (100, 50),
            'top_right': (self.video_width - 200, 50),
            'bottom_left': (100, self.video_height - 100),
            'bottom_right': (self.video_width - 200, self.video_height - 100)
        }

        position = position_map.get(position_str, (self.video_width - 200, 50))

        logger.debug(f"Generating step counter: '{text}' at {position_str}")

        # Generate step counter using callout generator
        counter_img = self.callout_gen.generate_callout(
            text=text,
            position=position,
            image_size=(self.video_width, self.video_height),
            style='rounded_rectangle'
        )

        # Save counter (same image for all frames)
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for frame_num in range(start_frame, end_frame + 1):
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            # Save as PNG
            img = Image.fromarray(counter_img)
            img.save(filepath)

            frame_files.append(str(filepath))

        return {
            "type": "step_counter",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir)
        }


if __name__ == "__main__":
    """
    Validation: Test overlay generation pipeline with mock data.
    """
    import sys
    import subprocess
    import shutil
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Stage 4: Overlay Generation Pipeline Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    # Create test directory
    test_dir = Path("test_stage4_output")
    test_dir.mkdir(exist_ok=True)

    try:
        # Test 1: Create test video
        total_tests += 1
        logger.info("\n[Test 1] Creating test video...")

        test_video = test_dir / "test.mp4"

        cmd = [
            'ffmpeg', '-y', '-f', 'lavfi',
            '-i', 'testsrc=duration=1:size=640x480:rate=30',
            '-c:v', 'libx264', '-preset', 'ultrafast',
            str(test_video)
        ]

        result = subprocess.run(cmd, capture_output=True)

        if result.returncode != 0:
            all_validation_failures.append("Test 1: Failed to create test video")
        else:
            logger.success(f"✓ Created test video: {test_video}")

        # Test 2: Create mock annotations
        total_tests += 1
        logger.info("\n[Test 2] Creating mock annotations...")

        mock_annotations = {
            "video_path": str(test_video),
            "template_name": "test_template",
            "annotations": [
                {
                    "step_id": 1,
                    "title": "Test Step",
                    "start_frame": 0,
                    "end_frame": 30,
                    "overlays": [
                        {
                            "overlay_id": "arrow_001",
                            "type": "arrow",
                            "start_frame": 5,
                            "end_frame": 20,
                            "animation": "bezier_ease_in_out"
                        },
                        {
                            "overlay_id": "callout_001",
                            "type": "callout",
                            "start_frame": 10,
                            "end_frame": 25,
                            "text": "Test callout",
                            "style": "rounded_rectangle"
                        },
                        {
                            "overlay_id": "counter_001",
                            "type": "step_counter",
                            "start_frame": 0,
                            "end_frame": 30,
                            "text": "Step 1/1",
                            "position": "top_right"
                        }
                    ]
                }
            ]
        }

        annotations_path = test_dir / "test_annotations.json"
        with open(annotations_path, 'w') as f:
            json.dump(mock_annotations, f)

        logger.success("✓ Created mock annotations")

        # Test 3: Initialize pipeline
        total_tests += 1
        logger.info("\n[Test 3] Initializing overlay generation pipeline...")

        try:
            pipeline = OverlayGenerationPipeline(
                video_path=str(test_video),
                annotations_path=str(annotations_path),
                output_dir=test_dir / "overlays"
            )

            logger.success("✓ Pipeline initialized")
            logger.info(f"  Video: {pipeline.video_width}x{pipeline.video_height}")
            logger.info(f"  Steps: {len(pipeline.annotations)}")

        except Exception as e:
            all_validation_failures.append(f"Test 3: Pipeline init failed: {e}")

        # Test 4: Generate overlays
        if not all_validation_failures:
            total_tests += 1
            logger.info("\n[Test 4] Generating overlays...")

            try:
                manifest = pipeline.process()

                if 'overlay_tracks' not in manifest:
                    all_validation_failures.append(
                        "Test 4: Manifest missing 'overlay_tracks'"
                    )
                elif len(manifest['overlay_tracks']) != 3:  # arrow + callout + counter
                    all_validation_failures.append(
                        f"Test 4: Expected 3 overlay tracks, got {len(manifest['overlay_tracks'])}"
                    )
                else:
                    logger.success(f"✓ Generated {len(manifest['overlay_tracks'])} overlay tracks")

                    # Check manifest file
                    manifest_file = test_dir / "overlays" / "overlay_manifest.json"
                    if not manifest_file.exists():
                        all_validation_failures.append(
                            "Test 4: Manifest file not created"
                        )
                    else:
                        logger.info(f"  Manifest saved: {manifest_file}")

            except Exception as e:
                all_validation_failures.append(f"Test 4: Overlay generation failed: {e}")

        # Test 5: Verify overlay files exist
        if not all_validation_failures:
            total_tests += 1
            logger.info("\n[Test 5] Verifying overlay files...")

            overlays_dir = test_dir / "overlays"

            # Check arrow directory
            arrow_dir = overlays_dir / "arrow_001"
            if not arrow_dir.exists():
                all_validation_failures.append("Test 5: Arrow directory not created")
            else:
                arrow_files = list(arrow_dir.glob("*.png"))
                expected_arrow_files = 20 - 5  # frames 5-20
                if len(arrow_files) != expected_arrow_files:
                    all_validation_failures.append(
                        f"Test 5: Expected {expected_arrow_files} arrow files, got {len(arrow_files)}"
                    )
                else:
                    logger.success(f"✓ Arrow overlay: {len(arrow_files)} PNG files")

            # Check callout directory
            callout_dir = overlays_dir / "callout_001"
            if not callout_dir.exists():
                all_validation_failures.append("Test 5: Callout directory not created")
            else:
                callout_files = list(callout_dir.glob("*.png"))
                expected_callout_files = 25 - 10 + 1  # frames 10-25 inclusive
                if len(callout_files) != expected_callout_files:
                    all_validation_failures.append(
                        f"Test 5: Expected {expected_callout_files} callout files, got {len(callout_files)}"
                    )
                else:
                    logger.success(f"✓ Callout overlay: {len(callout_files)} PNG files")

            # Check counter directory
            counter_dir = overlays_dir / "counter_001"
            if not counter_dir.exists():
                all_validation_failures.append("Test 5: Counter directory not created")
            else:
                counter_files = list(counter_dir.glob("*.png"))
                expected_counter_files = 30 - 0 + 1  # frames 0-30 inclusive
                if len(counter_files) != expected_counter_files:
                    all_validation_failures.append(
                        f"Test 5: Expected {expected_counter_files} counter files, got {len(counter_files)}"
                    )
                else:
                    logger.success(f"✓ Step counter: {len(counter_files)} PNG files")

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
        logger.success("Overlay generation pipeline is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
