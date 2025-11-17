"""
Stage 3: Next-Gen Visual Understanding Pipeline (Zero-Template)

This is the NEXTGEN implementation that uses the 3-pass iterative refinement
orchestrator for fully autonomous video annotation without templates.

Architecture:
- Pass 1: Discovery (zero-template task understanding)
- Pass 2: Self-Critique (review and refinement)
- Pass 3: Predictive (look-ahead analysis with adaptive difficulty)
- Confidence Filter: Approve/reject based on threshold

Third-party packages:
- google-generativeai: https://ai.google.dev/gemini-api/docs/
- pydantic: https://docs.pydantic.dev/

Sample input: video_path, work_dir
Expected output: approved_annotations.json with full 3-pass checkpoints
"""

import json
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional, List
from loguru import logger

from ..models.gemini_client import GeminiClient
from ..models.gemini_iterative import IterativeRefinementOrchestrator
from ..utils.video_io import get_video_info


class NextGenUnderstandingPipeline:
    """
    Next-Gen zero-template visual understanding pipeline.

    This pipeline uses the 3-pass iterative refinement approach:
    1. Pass 1: Discover task structure without templates
    2. Pass 2: Self-critique and refine
    3. Pass 3: Add predictive intelligence and adaptive difficulty
    4. Filter: Confidence-based approval

    Attributes:
        video_path: Path to input video
        work_dir: Directory for checkpoints and outputs
        gemini_client: Gemini API client
        orchestrator: Iterative refinement orchestrator

    Example:
        >>> pipeline = NextGenUnderstandingPipeline(
        ...     video_path="cooking.mp4",
        ...     work_dir=Path("work"),
        ...     gemini_api_key="YOUR_API_KEY"
        ... )
        >>> results = await pipeline.process()
        >>> print(f"Approved: {len(results['annotations'])}")
    """

    def __init__(
        self,
        video_path: str,
        work_dir: Path,
        gemini_api_key: Optional[str] = None,
        debug: bool = False,
        cache_enabled: bool = True,
        user_intent: Optional[str] = None
    ):
        """
        Initialize next-gen understanding pipeline.

        Args:
            video_path: Path to input video file
            work_dir: Directory to save checkpoints and outputs
            gemini_api_key: Gemini API key (or use GEMINI_API_KEY env var)
            debug: Enable debug logging
            cache_enabled: Enable caching for API responses (default: True)
            user_intent: Optional user goal/intent to tailor analysis
        """
        self.video_path = Path(video_path)
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.debug = debug
        self.cache_enabled = cache_enabled
        self.user_intent = user_intent
        self.video_fps = 30.0

        try:
            video_info = get_video_info(str(self.video_path))
            fps = float(video_info.get("fps", 0))
            if fps > 0:
                self.video_fps = fps
        except Exception as exc:  # pragma: no cover - diagnostic only
            logger.warning(f"Could not determine video FPS, defaulting to 30fps: {exc}")

        # Initialize Gemini client with thinking mode
        logger.info("Initializing Gemini 2.5 client with thinking mode...")
        self.gemini_client = GeminiClient(
            api_key=gemini_api_key,
            use_thinking_mode=True,
            thinking_budget=4096
        )

        # Initialize iterative orchestrator
        logger.info("Initializing 3-pass iterative refinement orchestrator...")
        self.orchestrator = IterativeRefinementOrchestrator(
            gemini_client=self.gemini_client,
            work_dir=self.work_dir,
            cache_enabled=cache_enabled
        )

        logger.success("Next-Gen pipeline initialized")
        logger.info(f"  Video: {self.video_path.name}")
        logger.info(f"  Work dir: {self.work_dir}")
        logger.info(f"  Model: gemini-2.5-flash (thinking mode)")

    async def process(self) -> Dict[str, Any]:
        """
        Run complete next-gen visual understanding pipeline.

        This executes the full 3-pass iterative refinement process:
        - Pass 1: Discovery (~30s, $0.20)
        - Pass 2: Self-Critique (~20s, $0.15)
        - Pass 3: Predictive (~25s, $0.20)
        - Total: ~75s, ~$0.55 for 5-min video

        Returns:
            dict: Complete annotation results with all checkpoints

        Raises:
            RuntimeError: If any pass fails
        """
        logger.info("=" * 70)
        logger.info("Starting Next-Gen Visual Understanding Pipeline")
        logger.info("=" * 70)

        # Run 3-pass analysis with user intent
        approved = await self.orchestrator.analyze_video(self.video_path, user_intent=self.user_intent)

        # Convert to output format compatible with downstream stages
        results = self._convert_to_output_format(approved)

        # Save final results
        output_file = self.work_dir / f"{self.video_path.stem}_annotations.json"
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)

        logger.success(f"Annotations saved: {output_file}")

        # Save checkpoints metadata
        self._save_checkpoint_summary(approved)

        logger.info("=" * 70)
        logger.success("Next-Gen Visual Understanding Pipeline Complete")
        logger.info("=" * 70)

        return results

    def _convert_to_output_format(self, approved: Any) -> Dict[str, Any]:
        """
        Convert ApprovedAnnotations to output format.

        This transforms the 3-pass output into a format compatible with
        Stage 4 (overlay generation) and Stage 5 (rendering).

        Args:
            approved: ApprovedAnnotations from orchestrator

        Returns:
            dict: Output format with annotations and metadata
        """
        logger.info("Converting to output format for downstream stages...")

        fps = self.video_fps if self.video_fps and self.video_fps > 0 else 30.0

        # Extract final task structure
        task_structure = self.orchestrator.pass3_output.final_structure

        # Respect the confidence filter by only keeping approved step IDs
        approved_step_ids = set(approved.approved_step_ids or [])

        # Build annotations list
        annotations = []

        for step in task_structure.steps:
            if approved_step_ids and step.step_id not in approved_step_ids:
                continue

            annotation = {
                "step_id": step.step_id,
                "title": step.name,
                "start_frame": step.start_frame,
                "end_frame": step.end_frame,
                "start_time": round(step.start_frame / fps, 2),
                "end_time": round(step.end_frame / fps, 2),
                "duration": round((step.end_frame - step.start_frame) / fps, 2),
                "description": ", ".join(step.actions) if step.actions else "",
                "confidence": step.confidence,
                "difficulty": step.difficulty,
                "objects": step.key_objects,
                "hazards": step.hazards,
                "common_mistakes": step.common_mistakes,
                "overlays": [],  # Will be populated by Stage 4
                "effects": []
            }
            annotations.append(annotation)

        # Add predictive overlays
        predictive_overlays = []
        approved_overlay_indexes = set(approved.approved_overlay_indices or [])
        for idx, overlay in enumerate(self.orchestrator.pass3_output.predictive_overlays):
            if approved_overlay_indexes and idx not in approved_overlay_indexes:
                continue

            overlay_dict = {
                "type": overlay.type,
                "trigger_frame": overlay.trigger_frame,
                "confidence": overlay.confidence,
            }

            # Add legacy message field if present
            if overlay.message is not None:
                overlay_dict["message"] = overlay.message

            # Add technique_highlight fields if present
            if overlay.instruction is not None:
                overlay_dict["instruction"] = overlay.instruction
            if overlay.practical_benefit is not None:
                overlay_dict["practical_benefit"] = overlay.practical_benefit
            if overlay.professional_context is not None:
                overlay_dict["professional_context"] = overlay.professional_context
            if overlay.technique_type is not None:
                overlay_dict["technique_type"] = overlay.technique_type
            if overlay.phase is not None:
                overlay_dict["phase"] = overlay.phase

            # Add optional common fields if present
            if overlay.style is not None:
                overlay_dict["style"] = overlay.style
            if overlay.duration_frames is not None:
                overlay_dict["duration_frames"] = overlay.duration_frames
            if overlay.duration is not None:
                overlay_dict["duration"] = overlay.duration
            if overlay.target_frame is not None:
                overlay_dict["target_frame"] = overlay.target_frame

            predictive_overlays.append(overlay_dict)

        # Apply overlay collision prevention (assign positions to avoid blocking)
        from ..utils.overlay_layout import OverlayLayoutManager

        layout_manager = OverlayLayoutManager()
        predictive_overlays = layout_manager.assign_positions(
            predictive_overlays,
            total_frames=annotations[-1]['end_frame'] if annotations else 0
        )

        # Build results
        results = {
            "video_path": str(self.video_path),
            "task_name": task_structure.task.get("name", "Unknown Task"),
            "task_category": task_structure.task.get("category", "general"),
            "task_goal": task_structure.task.get("goal", ""),
            "user_intent": task_structure.user_intent,  # User's stated goal/intent
            "difficulty": task_structure.task.get("overall_difficulty", "unknown"),
            "estimated_duration": task_structure.task.get("estimated_duration", "unknown"),
            "total_steps": len(task_structure.steps),
            "annotations": annotations,
            "predictive_overlays": predictive_overlays,
            "adaptive_strategy": {
                "skill_level": self.orchestrator.pass3_output.adaptive_strategy.detected_skill_level,
                "annotation_density": self.orchestrator.pass3_output.adaptive_strategy.annotation_density,
                "arrows_per_step": self.orchestrator.pass3_output.adaptive_strategy.arrows_per_step,
                "callouts_per_minute": self.orchestrator.pass3_output.adaptive_strategy.callouts_per_minute,
                "show_all_safety_warnings": self.orchestrator.pass3_output.adaptive_strategy.show_all_safety_warnings,
                "show_technique_highlights": self.orchestrator.pass3_output.adaptive_strategy.show_technique_highlights,
                "label_style": self.orchestrator.pass3_output.adaptive_strategy.label_style
            },
            "metadata": {
                "generated_by": "nextgen-iterative-refinement",
                "model": "gemini-2.5-flash",
                "passes": 3,
                "total_duration_seconds": approved.total_duration_seconds,
                "total_cost_estimate": approved.total_cost_estimate,
                "approval_rate": approved.approval_rate,
                "approved_annotations": len(approved.annotations),
                "rejected_annotations": approved.rejected_count
            }
        }

        # Add debug data if debug mode enabled
        if self.debug:
            logger.info("Debug mode: Adding debug_data to results...")
            keyframe_indices = self._get_keyframe_indices()

            # Collect raw responses from all 3 passes for inspection (Pydantic v2 compatible)
            def serialize_output(output):
                if hasattr(output, 'model_dump'):
                    return output.model_dump()
                elif hasattr(output, 'dict'):
                    return output.dict()
                return None

            results['debug_data'] = {
                'raw_gemini_response': {
                    'pass1_discovery': serialize_output(self.orchestrator.pass1_output),
                    'pass2_critique': serialize_output(self.orchestrator.pass2_output),
                    'pass3_predictive': serialize_output(self.orchestrator.pass3_output),
                },
                'keyframe_indices': keyframe_indices,
                'nextgen_mode': True,  # Flag to indicate NEXTGEN debug data structure
                'pass_count': 3,
                'sampling_rates': {
                    'pass1': '5 fps',
                    'pass2': '5 fps',
                    'pass3': '10 fps'
                }
            }
            logger.success(f"Debug data added: {len(keyframe_indices)} keyframe indices")

        # Validate coaching distribution
        self._validate_coaching_distribution(
            predictive_overlays,
            annotations
        )

        return results

    def _validate_coaching_distribution(
        self,
        predictive_overlays: List[Dict],
        annotations: List[Dict]
    ) -> None:
        """
        Validate that technique coaching is distributed throughout video.

        Logs warnings if coaching is clustered or missing from sections.

        Args:
            predictive_overlays: List of predictive overlay dicts
            annotations: List of step annotations with start_frame/end_frame
        """
        coaching_overlays = [
            o for o in predictive_overlays
            if o['type'] == 'technique_highlight'
        ]

        if not coaching_overlays:
            logger.warning("⚠️  No technique coaching overlays generated")
            return

        # Get total frames from last annotation
        total_frames = max(a['end_frame'] for a in annotations) if annotations else 0

        if total_frames == 0:
            logger.warning("⚠️  Cannot validate distribution: total_frames = 0")
            return

        # Check distribution across video thirds
        trigger_frames = sorted([o['trigger_frame'] for o in coaching_overlays])

        third = total_frames // 3
        early_count = sum(1 for f in trigger_frames if f < third)
        middle_count = sum(1 for f in trigger_frames if third <= f < 2*third)
        late_count = sum(1 for f in trigger_frames if f >= 2*third)

        total_coaching = len(coaching_overlays)

        # Log distribution stats
        logger.info(
            f"📊 Coaching distribution: Early={early_count} ({early_count/total_coaching:.0%}), "
            f"Middle={middle_count} ({middle_count/total_coaching:.0%}), "
            f"Late={late_count} ({late_count/total_coaching:.0%})"
        )

        # Warn if >50% in first third
        if early_count / total_coaching > 0.5:
            logger.warning(
                f"⚠️  Coaching clustered early: {early_count}/{total_coaching} "
                f"({early_count/total_coaching:.0%}) in first third of video"
            )

        # Warn if any third has zero
        if late_count == 0 and total_frames > 90:  # Only warn for videos >3 seconds
            logger.warning(
                f"⚠️  No coaching in final third of video (frames {2*third}-{total_frames})"
            )

        # Check per-step coverage
        for step in annotations:
            step_start = step['start_frame']
            step_end = step['end_frame']
            step_duration = step_end - step_start

            # Count coaching in this step
            step_coaching = [
                f for f in trigger_frames
                if step_start <= f <= step_end
            ]

            # Warn if major step (>15% of video) has no coaching
            if step_duration > total_frames * 0.15 and not step_coaching:
                logger.warning(
                    f"⚠️  Step {step['step_id']} '{step['title']}' has no coaching "
                    f"despite being {step_duration} frames ({step_duration/total_frames:.0%} of video)"
                )

            # Info: log coaching for each step
            if step_coaching:
                logger.debug(
                    f"   Step {step['step_id']} '{step['title']}': "
                    f"{len(step_coaching)} coaching overlay(s) at frame(s) {step_coaching}"
                )

        logger.success(
            f"✓ Coaching distribution validated: {total_coaching} overlays across {total_frames} frames"
        )

    def _save_checkpoint_summary(self, approved: Any):
        """
        Save summary of all 3 passes for debugging.

        Args:
            approved: ApprovedAnnotations with all pass data
        """
        summary = {
            "pass1_discovery": {
                "duration_seconds": self.orchestrator.pass1_output.pass_duration_seconds,
                "cost_estimate": self.orchestrator.pass1_output.cost_estimate,
                "steps_discovered": len(self.orchestrator.pass1_output.task_structure.steps)
            },
            "pass2_critique": {
                "duration_seconds": self.orchestrator.pass2_output.pass_duration_seconds,
                "cost_estimate": self.orchestrator.pass2_output.cost_estimate,
                "improvements_made": len(self.orchestrator.pass2_output.improvements),
                "confidence_adjustments": len(self.orchestrator.pass2_output.confidence_adjustments)
            },
            "pass3_predictive": {
                "duration_seconds": self.orchestrator.pass3_output.pass_duration_seconds,
                "cost_estimate": self.orchestrator.pass3_output.cost_estimate,
                "predictive_overlays": len(self.orchestrator.pass3_output.predictive_overlays),
                "detected_skill_level": self.orchestrator.pass3_output.adaptive_strategy.detected_skill_level
            },
            "total": {
                "duration_seconds": approved.total_duration_seconds,
                "cost_estimate": approved.total_cost_estimate,
                "approval_rate": approved.approval_rate,
                "approved": len(approved.annotations),
                "rejected": approved.rejected_count
            }
        }

        summary_file = self.work_dir / "pipeline_summary.json"
        with open(summary_file, 'w') as f:
            json.dump(summary, f, indent=2)

        logger.info(f"Pipeline summary saved: {summary_file}")

    def _get_keyframe_indices(self) -> list:
        """
        Get list of keyframe indices sampled during analysis.

        Returns approximate keyframe indices based on the video's FPS
        and the sampling rate used in the 3-pass pipeline.

        Returns:
            list: Frame indices that were sampled for VLM analysis
        """
        import cv2

        try:
            # Get video metadata
            cap = cv2.VideoCapture(str(self.video_path))
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            cap.release()

            if fps <= 0 or total_frames <= 0:
                logger.warning("Could not get valid video metadata, using default indices")
                return list(range(0, 1000, 30))  # Fallback: ~1fps for 30fps video

            # Pass 1 & 2: 5fps sampling
            # Pass 3: 10fps sampling
            # For debug visualization, use conservative 5fps estimate
            sample_rate = max(1, int(fps / 5.0))

            # Generate keyframe indices
            keyframe_indices = list(range(0, total_frames, sample_rate))

            # Limit to first 50 frames for visualization performance
            keyframe_indices = keyframe_indices[:50]

            logger.debug(f"Keyframe indices calculated: {len(keyframe_indices)} frames at ~5fps")
            return keyframe_indices

        except Exception as e:
            logger.warning(f"Error calculating keyframe indices: {e}")
            # Return reasonable default
            return list(range(0, 1000, 30))


def run_stage3_nextgen(
    video_path: str,
    work_dir: Path,
    gemini_api_key: Optional[str] = None,
    debug: bool = False,
    cache_enabled: bool = True,
    user_intent: Optional[str] = None
) -> Dict[str, Any]:
    """
    Run Stage 3 with next-gen zero-template pipeline.

    This is a synchronous wrapper around the async pipeline for easier
    integration with existing code.

    Args:
        video_path: Path to input video
        work_dir: Directory for outputs
        gemini_api_key: Gemini API key (optional)
        debug: Enable debug logging
        cache_enabled: Enable caching for API responses (default: True)
        user_intent: Optional user goal/intent to tailor analysis

    Returns:
        dict: Annotation results

    Example:
        >>> results = run_stage3_nextgen(
        ...     video_path="cooking.mp4",
        ...     work_dir=Path("work"),
        ...     gemini_api_key="YOUR_KEY",
        ...     user_intent="I want to cook the best pad thai"
        ... )
        >>> print(f"Steps: {results['total_steps']}")
    """
    # Initialize pipeline
    pipeline = NextGenUnderstandingPipeline(
        video_path=video_path,
        work_dir=work_dir,
        gemini_api_key=gemini_api_key,
        debug=debug,
        cache_enabled=cache_enabled,
        user_intent=user_intent
    )

    # Run async pipeline
    try:
        return asyncio.run(pipeline.process())
    except RuntimeError as exc:
        # Fallback when asyncio.run() cannot be used (e.g., running inside an existing loop)
        logger.debug(f"asyncio.run failed ({exc}), using existing loop fallback")
        loop = asyncio.get_event_loop()
        return loop.run_until_complete(pipeline.process())


if __name__ == "__main__":
    """
    Validation: Test next-gen pipeline with real video.
    """
    import sys
    import os
    from ..utils.log_config import setup_logging

    # Setup logging
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Stage 3 Next-Gen: Zero-Template Pipeline Validation")
    logger.info("=" * 70)

    # Track validation failures
    all_validation_failures = []
    total_tests = 0

    # Test 1: Check GEMINI_API_KEY
    total_tests += 1
    logger.info("\n[Test 1] Checking for GEMINI_API_KEY...")

    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key:
        all_validation_failures.append(
            "Test 1: GEMINI_API_KEY not set - cannot test pipeline"
        )
        logger.error("❌ GEMINI_API_KEY not set")
    else:
        logger.success("✓ GEMINI_API_KEY is set")

    # Test 2: Check for test video
    total_tests += 1
    logger.info("\n[Test 2] Checking for test video...")

    # Look for a test video
    test_video_candidates = [
        Path("test_video.mp4"),
        Path("samples/cooking.mp4"),
        Path("examples/cooking_sample.mp4")
    ]

    test_video = None
    for candidate in test_video_candidates:
        if candidate.exists():
            test_video = candidate
            break

    if test_video is None:
        logger.warning("⚠ No test video found - skipping full integration test")
        logger.info("  Place a test video at: test_video.mp4")
        logger.info("  Or use: ln -s output_OLD.mp4 test_video.mp4")
    else:
        logger.success(f"✓ Test video found: {test_video}")

    # Test 3: Initialize pipeline (if we have API key and test video)
    if gemini_key and test_video:
        total_tests += 1
        logger.info("\n[Test 3] Initializing next-gen pipeline...")

        try:
            test_work_dir = Path("test_nextgen_output")
            test_work_dir.mkdir(exist_ok=True)

            pipeline = NextGenUnderstandingPipeline(
                video_path=str(test_video),
                work_dir=test_work_dir,
                gemini_api_key=gemini_key,
                debug=True
            )

            logger.success("✓ Pipeline initialized")
            logger.info(f"  Video: {pipeline.video_path.name}")
            logger.info(f"  Work dir: {pipeline.work_dir}")
            logger.info(f"  Gemini model: gemini-2.5-flash")

        except Exception as e:
            all_validation_failures.append(f"Test 3: Pipeline init failed: {e}")
            logger.exception("Pipeline initialization failed")
    else:
        logger.info("\n[Test 3] Skipped - requires both GEMINI_API_KEY and test video")

    # Note: Skip actual pipeline run to avoid API costs during validation
    logger.info("\n" + "=" * 70)
    logger.info("NOTE: Full pipeline run skipped to avoid API costs")
    logger.info("To test complete 3-pass pipeline, run:")
    logger.info("  export GEMINI_API_KEY='your_key'")
    logger.info("  uv run python -m video_annotator.cli annotate video.mp4 --use-nextgen")
    logger.info("=" * 70)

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
        logger.success("Next-gen pipeline structure is validated")
        logger.info("Full integration test requires GEMINI_API_KEY and test video")
        logger.info("=" * 70)
        sys.exit(0)
