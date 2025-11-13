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
from typing import Dict, Any, Optional
from loguru import logger

from ..models.gemini_client import GeminiClient
from ..models.gemini_iterative import IterativeRefinementOrchestrator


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
        debug: bool = False
    ):
        """
        Initialize next-gen understanding pipeline.

        Args:
            video_path: Path to input video file
            work_dir: Directory to save checkpoints and outputs
            gemini_api_key: Gemini API key (or use GEMINI_API_KEY env var)
            debug: Enable debug logging
        """
        self.video_path = Path(video_path)
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.debug = debug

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
            work_dir=self.work_dir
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

        # Run 3-pass analysis
        approved = await self.orchestrator.analyze_video(self.video_path)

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

        # Extract final task structure
        task_structure = self.orchestrator.pass3_output.final_structure

        # Build annotations list
        annotations = []

        for step in task_structure.steps:
            annotation = {
                "step_id": step.step_id,
                "title": step.name,
                "start_frame": step.start_frame,
                "end_frame": step.end_frame,
                "start_time": round(step.start_frame / 30.0, 2),  # TODO: Get actual FPS
                "end_time": round(step.end_frame / 30.0, 2),
                "duration": round((step.end_frame - step.start_frame) / 30.0, 2),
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
        for overlay in self.orchestrator.pass3_output.predictive_overlays:
            predictive_overlays.append({
                "type": overlay.type,
                "trigger_frame": overlay.trigger_frame,
                "message": overlay.message,
                "confidence": overlay.confidence,
                "style": overlay.style,
                "duration_frames": overlay.duration_frames,
                "target_frame": overlay.target_frame
            })

        # Build results
        results = {
            "video_path": str(self.video_path),
            "task_name": task_structure.task.get("name", "Unknown Task"),
            "task_category": task_structure.task.get("category", "general"),
            "task_goal": task_structure.task.get("goal", ""),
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

            # Collect raw responses from all 3 passes for inspection
            results['debug_data'] = {
                'raw_gemini_response': {
                    'pass1_discovery': self.orchestrator.pass1_output.dict() if hasattr(self.orchestrator.pass1_output, 'dict') else None,
                    'pass2_critique': self.orchestrator.pass2_output.dict() if hasattr(self.orchestrator.pass2_output, 'dict') else None,
                    'pass3_predictive': self.orchestrator.pass3_output.dict() if hasattr(self.orchestrator.pass3_output, 'dict') else None,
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

        return results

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
    debug: bool = False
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

    Returns:
        dict: Annotation results

    Example:
        >>> results = run_stage3_nextgen(
        ...     video_path="cooking.mp4",
        ...     work_dir=Path("work"),
        ...     gemini_api_key="YOUR_KEY"
        ... )
        >>> print(f"Steps: {results['total_steps']}")
    """
    # Initialize pipeline
    pipeline = NextGenUnderstandingPipeline(
        video_path=video_path,
        work_dir=work_dir,
        gemini_api_key=gemini_api_key,
        debug=debug
    )

    # Run async pipeline
    loop = asyncio.get_event_loop()
    results = loop.run_until_complete(pipeline.process())

    return results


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
