"""
Stage 3: Visual Understanding Pipeline

This stage combines video analysis outputs (scenes, detections) with task templates
and uses Gemini 2.0 AI to generate a complete annotation timeline with overlays.

Third-party packages:
- google-generativeai: https://ai.google.dev/tutorials/python_quickstart
- pydantic: https://docs.pydantic.dev/

Sample input: scenes.json, detections.json, template name
Expected output: annotations.json with overlay timeline
"""

import json
from pathlib import Path
from typing import Dict, List, Any, Optional
import numpy as np

from loguru import logger

from ..utils.video_io import VideoReader
from ..utils.log_config import progress_bar
from ..models.gemini_client import GeminiClient
from ..templates.loader import TemplateRegistry
from ..templates.base import TaskTemplate


class VisualUnderstandingPipeline:
    """
    Pipeline for AI-powered visual understanding and annotation generation.

    This class orchestrates the visual understanding process:
    1. Loads scenes and detections from previous stages
    2. Loads task template
    3. Samples keyframes from video
    4. Sends keyframes + template to Gemini for analysis
    5. Generates structured annotation timeline

    Attributes:
        video_path: Path to input video
        scenes: Scene analysis data from Stage 1
        detections: Object detection data from Stage 2
        template: Task template
        output_dir: Directory for output files
        gemini: Gemini API client

    Example:
        >>> pipeline = VisualUnderstandingPipeline(
        ...     video_path="cooking.mp4",
        ...     scenes_path="work/cooking_scenes.json",
        ...     detections_path="work/cooking_detections.json",
        ...     template_name="pad_thai",
        ...     output_dir=Path("work"),
        ...     gemini_api_key="YOUR_API_KEY"
        ... )
        >>> results = pipeline.process()
        >>> print(f"Generated {len(results['annotations'])} step annotations")
    """

    def __init__(
        self,
        video_path: str,
        scenes_path: str,
        detections_path: str,
        template_name: str,
        output_dir: Path,
        gemini_api_key: Optional[str] = None,
        templates_dir: Optional[Path] = None,
        debug: bool = False
    ):
        """
        Initialize visual understanding pipeline.

        Args:
            video_path: Path to input video file
            scenes_path: Path to Stage 1 scenes JSON
            detections_path: Path to Stage 2 detections JSON
            template_name: Name of task template to use
            output_dir: Directory to save output files
            gemini_api_key: Gemini API key (or use GEMINI_API_KEY env var)
            templates_dir: Optional custom templates directory
            debug: Enable debug mode to capture raw Gemini responses
        """
        self.video_path = str(video_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.debug = debug

        # Load scenes data
        logger.info(f"Loading scenes from {scenes_path}")
        with open(scenes_path, 'r') as f:
            scenes_data = json.load(f)
        self.scenes = scenes_data['scenes']
        self.video_fps = scenes_data['fps']
        self.video_duration = scenes_data['duration_seconds']

        # Load detections data
        logger.info(f"Loading detections from {detections_path}")
        with open(detections_path, 'r') as f:
            detections_data = json.load(f)
        self.detections = detections_data['detections']

        # Load template
        logger.info(f"Loading template '{template_name}'")
        if templates_dir:
            registry = TemplateRegistry(templates_dir)
        else:
            # Use default templates directory
            templates_dir = Path(__file__).parent.parent.parent.parent / "templates"
            registry = TemplateRegistry(templates_dir)

        self.template = registry.load(template_name)

        logger.info(
            f"Template loaded: {self.template.name} "
            f"({len(self.template.steps)} steps, {self.template.difficulty})"
        )

        # Initialize Gemini client
        logger.info("Initializing Gemini client...")
        self.gemini = GeminiClient(api_key=gemini_api_key)

    def process(self, sample_fps: float = 1.0) -> Dict[str, Any]:
        """
        Run complete visual understanding pipeline.

        Args:
            sample_fps: Frames per second to sample for Gemini analysis

        Returns:
            dict: Complete annotation timeline with metadata

        Example:
            >>> results = pipeline.process(sample_fps=1.0)  # 1 frame per second
            >>> print(f"Annotations: {len(results['annotations'])} steps")
        """
        logger.info("=" * 70)
        logger.info("Starting Visual Understanding Pipeline")
        logger.info("=" * 70)

        # Step 1: Sample keyframes
        logger.info(f"\n[Step 1] Sampling keyframes at {sample_fps} fps...")
        keyframes, frame_indices = self._sample_keyframes(sample_fps)

        logger.success(f"Sampled {len(keyframes)} keyframes")

        # Step 2: Analyze with Gemini
        logger.info(f"\n[Step 2] Analyzing video with Gemini AI...")
        logger.info(f"Sending {len(keyframes)} frames + template context")

        analysis = self.gemini.analyze_video_frames(
            keyframes,
            self.template,
            frame_indices,
            return_raw_response=self.debug
        )

        logger.success(
            f"Analysis complete (confidence: {analysis.get('confidence', 0):.2f})"
        )

        # Step 3: Generate annotation timeline
        logger.info(f"\n[Step 3] Generating annotation timeline...")

        annotations = self._generate_annotations(analysis)

        logger.success(f"Generated {len(annotations)} step annotations")

        # Step 4: Compile results
        results = {
            "video_path": self.video_path,
            "template_name": self.template.name,
            "total_steps": len(self.template.steps),
            "annotations": annotations,
            "metadata": {
                "generated_by": "gemini-2.0-flash-exp",
                "template_matched_accuracy": analysis.get('confidence', 0.0),
                "sample_fps": sample_fps,
                "keyframes_analyzed": len(keyframes)
            }
        }

        # Add raw response and keyframes if debug mode
        if self.debug and 'raw_response' in analysis:
            results['debug_data'] = {
                'raw_gemini_response': analysis['raw_response'],
                'keyframe_indices': frame_indices
            }

        # Step 5: Save results
        output_file = self.output_dir / f"{Path(self.video_path).stem}_annotations.json"

        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)

        logger.success(f"Annotations saved: {output_file}")

        logger.info("=" * 70)
        logger.success("Visual Understanding Pipeline Complete")
        logger.info("=" * 70)

        return results

    def _sample_keyframes(self, sample_fps: float) -> tuple:
        """
        Sample keyframes from video at specified fps.

        Args:
            sample_fps: Frames per second to sample

        Returns:
            tuple: (list of frames, list of frame indices)
        """
        logger.debug(f"Opening video: {self.video_path}")

        reader = VideoReader(self.video_path)

        # Calculate sampling interval
        sample_interval = int(reader.fps / sample_fps)

        if sample_interval < 1:
            sample_interval = 1
            logger.warning(
                f"Sample FPS ({sample_fps}) > video FPS ({reader.fps}), "
                f"using every frame"
            )

        logger.info(
            f"Sampling every {sample_interval} frames "
            f"({reader.fps:.1f} fps → {sample_fps} fps)"
        )

        # Sample frames
        keyframes = []
        frame_indices = []

        for i, frame in enumerate(progress_bar(
            reader,
            desc="Sampling frames",
            total=reader.frame_count
        )):
            if i % sample_interval == 0:
                keyframes.append(frame)
                frame_indices.append(i)

        reader.close()

        logger.debug(f"Sampled {len(keyframes)} keyframes from {reader.frame_count} total frames")

        return keyframes, frame_indices

    def _generate_annotations(self, analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Convert Gemini analysis to annotation timeline.

        Takes the raw analysis from Gemini and converts it into a structured
        annotation timeline with overlays, effects, and timing information.

        Args:
            analysis: Analysis dict from Gemini with step_mappings and object_mappings

        Returns:
            list: Annotation timeline with overlay specifications
        """
        logger.debug("Converting Gemini analysis to annotation timeline...")

        annotations = []

        # Process each step mapping from Gemini
        step_mappings = analysis.get('step_mappings', [])

        if not step_mappings:
            logger.warning("No step mappings in Gemini analysis - video may not match template")

        for step_mapping in step_mappings:
            step_id = step_mapping['step_id']

            # Get corresponding template step
            template_step = self.template.get_step(step_id)

            if not template_step:
                logger.warning(f"Step {step_id} not found in template - skipping")
                continue

            # Get frame range
            start_frame = step_mapping['start_frame']
            end_frame = step_mapping['end_frame']
            start_time = start_frame / self.video_fps
            end_time = end_frame / self.video_fps

            # Build overlays for this step
            overlays = self._build_overlays(
                step_mapping,
                template_step,
                analysis.get('object_mappings', [])
            )

            # Build effects
            effects = self._build_effects(template_step, start_frame, end_frame)

            # Create annotation
            annotation = {
                "step_id": step_id,
                "title": template_step.title,
                "start_frame": start_frame,
                "end_frame": end_frame,
                "start_time": round(start_time, 2),
                "end_time": round(end_time, 2),
                "duration": round(end_time - start_time, 2),
                "overlays": overlays,
                "effects": effects,
                "confidence": step_mapping.get('confidence', 0.5),
                "description": step_mapping.get('description', template_step.description)
            }

            annotations.append(annotation)

            logger.debug(
                f"Step {step_id} ({template_step.title}): "
                f"frames {start_frame}-{end_frame} "
                f"({len(overlays)} overlays, {len(effects)} effects)"
            )

        return annotations

    def _build_overlays(
        self,
        step_mapping: Dict[str, Any],
        template_step,
        object_mappings: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Build overlay specifications for a step.

        Args:
            step_mapping: Step mapping from Gemini
            template_step: Template step definition
            object_mappings: Object mappings from Gemini

        Returns:
            list: Overlay specifications
        """
        overlays = []

        # Get relevant object mappings for this step (allow partial overlaps)
        start_frame = step_mapping['start_frame']
        end_frame = step_mapping['end_frame']

        step_objects = [
            om for om in object_mappings
            if self._object_mapping_overlaps_step(
                start_frame,
                end_frame,
                om.get('frame_range', [0, 0])
            )
        ]

        # Create overlays for each object
        for obj_mapping in step_objects:
            template_obj_name = obj_mapping.get('template_object')
            action = obj_mapping.get('action', 'point')
            label = obj_mapping.get('label', '')

            # Create overlay based on action type
            if action == 'point':
                overlay = {
                    "overlay_id": f"arrow_{step_mapping['step_id']}_{template_obj_name}",
                    "type": "arrow",
                    "target_object": template_obj_name,
                    "target_class": obj_mapping.get('detected_class'),
                    "start_frame": obj_mapping['frame_range'][0],
                    "end_frame": obj_mapping['frame_range'][1],
                    "label": label,
                    "label_position": obj_mapping.get('suggested_position', 'above'),
                    "arrow_color": self.template.visual_style.arrow_color,
                    "animation": "bezier_ease_in_out"
                }
                overlays.append(overlay)

            elif action == 'highlight':
                overlay = {
                    "overlay_id": f"callout_{step_mapping['step_id']}_{template_obj_name}",
                    "type": "callout",
                    "target_object": template_obj_name,
                    "start_frame": obj_mapping['frame_range'][0],
                    "end_frame": obj_mapping['frame_range'][1],
                    "text": label,
                    "style": self.template.visual_style.callout_style,
                    "bg_color": self.template.visual_style.callout_bg_color,
                    "text_color": self.template.visual_style.text_color
                }
                overlays.append(overlay)

        # Add step counter if enabled
        if self.template.visual_style.use_step_counter:
            overlays.append({
                "overlay_id": f"step_counter_{step_mapping['step_id']}",
                "type": "step_counter",
                "start_frame": start_frame,
                "end_frame": end_frame,
                "position": self.template.visual_style.progress_bar_position,
                "text": f"Step {step_mapping['step_id']}/{len(self.template.steps)}",
                "progress": step_mapping['step_id'] / len(self.template.steps)
            })

        return overlays

    @staticmethod
    def _object_mapping_overlaps_step(
        step_start: int,
        step_end: int,
        frame_range: List[int]
    ) -> bool:
        """
        Determine whether an object mapping overlaps a step range.

        Args:
            step_start: Step start frame
            step_end: Step end frame
            frame_range: [start_frame, end_frame] for object mapping

        Returns:
            bool: True if there is any overlap
        """
        if len(frame_range) != 2:
            return False

        obj_start, obj_end = frame_range
        return obj_end >= step_start and obj_start <= step_end

    def _build_effects(
        self,
        template_step,
        start_frame: int,
        end_frame: int
    ) -> List[Dict[str, Any]]:
        """
        Build effect specifications for a step.

        Args:
            template_step: Template step with effects
            start_frame: Start frame for effects
            end_frame: End frame for effects

        Returns:
            list: Effect specifications
        """
        effects = []

        for template_effect in template_step.effects:
            effect = {
                "effect_id": f"effect_{template_step.id}_{template_effect.type}",
                "type": template_effect.type,
                "start_frame": start_frame,
                "end_frame": end_frame,
                "intensity": template_effect.intensity or 0.5
            }

            # Add type-specific parameters
            if template_effect.object:
                effect["target_object"] = template_effect.object

            if template_effect.trail_length:
                effect["trail_length"] = template_effect.trail_length

            if template_effect.exclude_object:
                effect["exclude_object"] = template_effect.exclude_object

            effects.append(effect)

        return effects


if __name__ == "__main__":
    """
    Validation: Test visual understanding pipeline with synthetic data.
    """
    import sys
    import subprocess
    import shutil
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Stage 3: Visual Understanding Pipeline Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    # Create test directory
    test_dir = Path("test_stage3_output")
    test_dir.mkdir(exist_ok=True)

    try:
        # Test 1: Check GEMINI_API_KEY
        total_tests += 1
        logger.info("\n[Test 1] Checking for GEMINI_API_KEY...")

        import os
        gemini_key = os.getenv("GEMINI_API_KEY")

        if not gemini_key:
            all_validation_failures.append(
                "Test 1: GEMINI_API_KEY not set - cannot test full pipeline"
            )
            logger.warning("⚠ GEMINI_API_KEY not set - skipping live API tests")
        else:
            logger.success("✓ GEMINI_API_KEY is set")

        # Test 2: Create mock data
        total_tests += 1
        logger.info("\n[Test 2] Creating mock scenes and detections...")

        # Create mock scenes JSON
        mock_scenes = {
            "video_path": "test.mp4",
            "total_frames": 90,
            "fps": 30.0,
            "duration_seconds": 3.0,
            "scenes": [
                {
                    "scene_id": 0,
                    "start_frame": 0,
                    "end_frame": 90,
                    "start_time": 0.0,
                    "end_time": 3.0
                }
            ]
        }

        scenes_path = test_dir / "test_scenes.json"
        with open(scenes_path, 'w') as f:
            json.dump(mock_scenes, f)

        # Create mock detections JSON
        mock_detections = {
            "video_path": "test.mp4",
            "total_frames": 90,
            "detections": []
        }

        detections_path = test_dir / "test_detections.json"
        with open(detections_path, 'w') as f:
            json.dump(mock_detections, f)

        logger.success("✓ Created mock scenes and detections")

        # Test 3: Create test video
        total_tests += 1
        logger.info("\n[Test 3] Creating test video...")

        test_video = test_dir / "test.mp4"

        cmd = [
            'ffmpeg', '-y', '-f', 'lavfi',
            '-i', 'testsrc=duration=3:size=640x480:rate=30',
            '-c:v', 'libx264', '-preset', 'ultrafast',
            str(test_video)
        ]

        result = subprocess.run(cmd, capture_output=True)

        if result.returncode != 0:
            all_validation_failures.append("Test 3: Failed to create test video")
        else:
            logger.success(f"✓ Created test video: {test_video}")

        # Test 4: Initialize pipeline (without running)
        total_tests += 1
        logger.info("\n[Test 4] Initializing pipeline...")

        templates_dir = Path(__file__).parent.parent.parent.parent / "templates"

        if not (templates_dir / "cooking" / "pad_thai.yaml").exists():
            logger.warning("⚠ pad_thai template not found - skipping initialization test")
        else:
            try:
                pipeline = VisualUnderstandingPipeline(
                    video_path=str(test_video),
                    scenes_path=str(scenes_path),
                    detections_path=str(detections_path),
                    template_name="pad_thai",
                    output_dir=test_dir,
                    gemini_api_key=gemini_key or "fake_key_for_test",
                    templates_dir=templates_dir
                )

                logger.success("✓ Pipeline initialized")
                logger.info(f"  Template: {pipeline.template.name}")
                logger.info(f"  Steps: {len(pipeline.template.steps)}")
                logger.info(f"  Video FPS: {pipeline.video_fps}")

            except Exception as e:
                all_validation_failures.append(f"Test 4: Pipeline init failed: {e}")

        # Test 5: Sample keyframes
        if not all_validation_failures:
            total_tests += 1
            logger.info("\n[Test 5] Testing keyframe sampling...")

            try:
                keyframes, indices = pipeline._sample_keyframes(sample_fps=1.0)

                if len(keyframes) != 3:  # 3 seconds @ 1 fps = 3 frames
                    all_validation_failures.append(
                        f"Test 5: Expected 3 keyframes, got {len(keyframes)}"
                    )
                elif len(indices) != len(keyframes):
                    all_validation_failures.append(
                        f"Test 5: Indices length mismatch"
                    )
                else:
                    logger.success(f"✓ Sampled {len(keyframes)} keyframes")
                    logger.info(f"  Frame indices: {indices}")

            except Exception as e:
                all_validation_failures.append(f"Test 5: Keyframe sampling failed: {e}")

        # Note: Skip actual Gemini API test to avoid costs
        logger.info("\n" + "=" * 70)
        logger.info("NOTE: Live Gemini API test skipped to avoid costs")
        logger.info("To test full pipeline, run:")
        logger.info("  export GEMINI_API_KEY='your_key'")
        logger.info("  python -m video_annotator.cli annotate video.mp4 --template pad_thai")
        logger.info("=" * 70)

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
        logger.success("Visual understanding pipeline is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
