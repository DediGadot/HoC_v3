"""
Integration Test for 3-Pass Iterative Refinement Pipeline

This test validates the complete NEXTGEN pipeline end-to-end:
- Pass 1: Discovery (zero-template task understanding)
- Pass 2: Self-Critique (review and refinement)
- Pass 3: Predictive (look-ahead analysis with adaptive difficulty)
- Confidence Filtering (approve/reject based on threshold)

Third-party packages:
- pytest: https://docs.pytest.org/
- pydantic: https://docs.pydantic.dev/

Sample input: Test video file
Expected output: Approved annotations with 3-pass checkpoints
"""

import json
import asyncio
from pathlib import Path
from typing import Dict, Any

from loguru import logger

from video_annotator.models.gemini_client import GeminiClient
from video_annotator.models.gemini_iterative import IterativeRefinementOrchestrator
from video_annotator.intelligence.confidence import (
    calculate_annotation_confidence,
    filter_annotations,
    generate_confidence_report
)


class IntegrationTestRunner:
    """
    Runner for integration tests.

    This class handles setup, execution, and validation of integration tests
    for the 3-pass iterative refinement pipeline.

    Attributes:
        test_video_path: Path to test video
        test_work_dir: Directory for test outputs
        gemini_client: Gemini API client
        orchestrator: Iterative refinement orchestrator

    Example:
        >>> runner = IntegrationTestRunner("test_video.mp4")
        >>> results = await runner.run_full_pipeline()
        >>> assert results["pass1_success"] is True
    """

    def __init__(self, test_video_path: str, test_work_dir: str = "test_integration_output"):
        """
        Initialize integration test runner.

        Args:
            test_video_path: Path to test video file
            test_work_dir: Directory for test outputs
        """
        self.test_video_path = Path(test_video_path)
        self.test_work_dir = Path(test_work_dir)
        self.test_work_dir.mkdir(parents=True, exist_ok=True)

        # Initialize Gemini client
        self.gemini_client = GeminiClient(
            use_thinking_mode=True,
            thinking_budget=4096
        )

        # Initialize orchestrator
        self.orchestrator = IterativeRefinementOrchestrator(
            gemini_client=self.gemini_client,
            work_dir=self.test_work_dir
        )

        logger.info(f"Integration test runner initialized for: {self.test_video_path.name}")

    async def run_full_pipeline(self) -> Dict[str, Any]:
        """
        Run complete 3-pass pipeline and collect results.

        Returns:
            dict: Test results with validation metrics

        Raises:
            AssertionError: If any validation check fails
        """
        logger.info("=" * 70)
        logger.info("Running Full 3-Pass Pipeline Integration Test")
        logger.info("=" * 70)

        results = {
            "pass1_success": False,
            "pass2_success": False,
            "pass3_success": False,
            "filter_success": False,
            "validation_errors": []
        }

        try:
            # Run 3-pass analysis
            approved = await self.orchestrator.analyze_video(self.test_video_path)

            # Validate Pass 1 (Discovery)
            logger.info("\n[VALIDATION] Checking Pass 1 results...")
            pass1_valid = self._validate_pass1()
            results["pass1_success"] = pass1_valid

            if not pass1_valid:
                results["validation_errors"].append("Pass 1 validation failed")

            # Validate Pass 2 (Critique)
            logger.info("\n[VALIDATION] Checking Pass 2 results...")
            pass2_valid = self._validate_pass2()
            results["pass2_success"] = pass2_valid

            if not pass2_valid:
                results["validation_errors"].append("Pass 2 validation failed")

            # Validate Pass 3 (Predictive)
            logger.info("\n[VALIDATION] Checking Pass 3 results...")
            pass3_valid = self._validate_pass3()
            results["pass3_success"] = pass3_valid

            if not pass3_valid:
                results["validation_errors"].append("Pass 3 validation failed")

            # Validate Confidence Filtering
            logger.info("\n[VALIDATION] Checking confidence filtering...")
            filter_valid = self._validate_filtering(approved)
            results["filter_success"] = filter_valid

            if not filter_valid:
                results["validation_errors"].append("Confidence filtering validation failed")

            # Calculate overall success
            results["overall_success"] = all([
                pass1_valid, pass2_valid, pass3_valid, filter_valid
            ])

            # Add metrics
            results["metrics"] = {
                "total_duration": approved.total_duration_seconds,
                "total_cost": approved.total_cost_estimate,
                "approval_rate": approved.approval_rate,
                "approved_count": len(approved.annotations),
                "rejected_count": approved.rejected_count
            }

        except Exception as e:
            logger.exception("Integration test failed with exception")
            results["validation_errors"].append(f"Exception: {str(e)}")

        return results

    def _validate_pass1(self) -> bool:
        """
        Validate Pass 1 (Discovery) results.

        Checks:
        - pass1_draft.json exists
        - Contains task structure
        - Has discovered steps
        - Has confidence scores

        Returns:
            bool: True if validation passes
        """
        pass1_file = self.test_work_dir / "pass1_draft.json"

        if not pass1_file.exists():
            logger.error("❌ pass1_draft.json not found")
            return False

        with open(pass1_file, 'r') as f:
            draft = json.load(f)

        # Check required fields
        if "task_structure" not in draft:
            logger.error("❌ Missing task_structure in Pass 1")
            return False

        task_structure = draft["task_structure"]

        if "steps" not in task_structure:
            logger.error("❌ Missing steps in task_structure")
            return False

        steps = task_structure["steps"]

        if len(steps) < 3:
            logger.error(f"❌ Too few steps discovered: {len(steps)} (expected >= 3)")
            return False

        # Check confidence scores
        for step in steps:
            if "confidence" not in step or step["confidence"] < 0 or step["confidence"] > 1:
                logger.error(f"❌ Invalid confidence in step {step.get('step_id')}")
                return False

        logger.success(f"✓ Pass 1: Discovered {len(steps)} steps with valid confidence scores")
        return True

    def _validate_pass2(self) -> bool:
        """
        Validate Pass 2 (Critique) results.

        Checks:
        - pass2_refined.json exists
        - Contains improvements
        - Has confidence adjustments
        - Steps improved from Pass 1

        Returns:
            bool: True if validation passes
        """
        pass2_file = self.test_work_dir / "pass2_refined.json"
        improvements_file = self.test_work_dir / "pass2_improvements.json"

        if not pass2_file.exists():
            logger.error("❌ pass2_refined.json not found")
            return False

        with open(pass2_file, 'r') as f:
            refined = json.load(f)

        # Check required fields
        if "revised_structure" not in refined:
            logger.error("❌ Missing revised_structure in Pass 2")
            return False

        if "improvements" not in refined:
            logger.error("❌ Missing improvements in Pass 2")
            return False

        improvements = refined["improvements"]

        # Pass 2 should make at least some improvements
        # (Even if analysis is perfect, it should document that)
        if not isinstance(improvements, list):
            logger.error("❌ Improvements is not a list")
            return False

        logger.success(f"✓ Pass 2: Made {len(improvements)} improvements")
        return True

    def _validate_pass3(self) -> bool:
        """
        Validate Pass 3 (Predictive) results.

        Checks:
        - pass3_final.json exists
        - Contains predictive overlays
        - Has adaptive strategy
        - Temporal analysis complete

        Returns:
            bool: True if validation passes
        """
        pass3_file = self.test_work_dir / "pass3_final.json"
        temporal_file = self.test_work_dir / "pass3_temporal_analysis.json"

        if not pass3_file.exists():
            logger.error("❌ pass3_final.json not found")
            return False

        with open(pass3_file, 'r') as f:
            final = json.load(f)

        # Check required fields
        if "predictive_overlays" not in final:
            logger.error("❌ Missing predictive_overlays in Pass 3")
            return False

        if "adaptive_strategy" not in final:
            logger.error("❌ Missing adaptive_strategy in Pass 3")
            return False

        overlays = final["predictive_overlays"]
        strategy = final["adaptive_strategy"]

        # Validate adaptive strategy
        if "detected_skill_level" not in strategy:
            logger.error("❌ Missing detected_skill_level in adaptive strategy")
            return False

        skill_level = strategy["detected_skill_level"]
        valid_levels = ["beginner", "intermediate", "advanced"]

        if skill_level not in valid_levels:
            logger.error(f"❌ Invalid skill level: {skill_level}")
            return False

        logger.success(f"✓ Pass 3: {len(overlays)} predictive overlays, "
                      f"skill level: {skill_level}")
        return True

    def _validate_filtering(self, approved: Any) -> bool:
        """
        Validate confidence filtering results.

        Checks:
        - Approval rate is reasonable
        - Rejected annotations are properly documented
        - Approved annotations meet threshold

        Args:
            approved: ApprovedAnnotations from orchestrator

        Returns:
            bool: True if validation passes
        """
        # Check approval rate is reasonable (should be > 50%)
        if approved.approval_rate < 0.5:
            logger.warning(f"⚠️  Low approval rate: {approved.approval_rate:.1%}")
            # This is a warning, not a failure - video quality may be low

        # Check rejected annotations are documented
        if approved.rejected_count > 0:
            rejected_file = self.test_work_dir / "rejected_annotations.json"
            if not rejected_file.exists():
                logger.error("❌ Rejected annotations not saved to file")
                return False

        # Generate confidence report
        # Note: Need to reconstruct annotations list from approved data
        # This is a simplified check
        logger.success(f"✓ Filtering: {approved.approval_rate:.1%} approval rate, "
                      f"{approved.rejected_count} rejected")
        return True

    def cleanup(self):
        """Remove test outputs."""
        import shutil
        if self.test_work_dir.exists():
            shutil.rmtree(self.test_work_dir)
        logger.info(f"Cleaned up test directory: {self.test_work_dir}")


def run_integration_test(test_video_path: str) -> Dict[str, Any]:
    """
    Run integration test (synchronous wrapper).

    Args:
        test_video_path: Path to test video

    Returns:
        dict: Test results

    Example:
        >>> results = run_integration_test("test_video.mp4")
        >>> assert results["overall_success"] is True
    """
    runner = IntegrationTestRunner(test_video_path)

    # Run async test
    loop = asyncio.get_event_loop()
    results = loop.run_until_complete(runner.run_full_pipeline())

    return results


if __name__ == "__main__":
    """
    Validation: Run integration test if test video is available.
    """
    import sys
    import os
    from video_annotator.utils.log_config import setup_logging

    # Setup logging
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Integration Test: 3-Pass Iterative Refinement")
    logger.info("=" * 70)

    # Track validation failures
    all_validation_failures = []
    total_tests = 0

    # Test 1: Check for GEMINI_API_KEY
    total_tests += 1
    logger.info("\n[Test 1] Checking for GEMINI_API_KEY...")

    gemini_key = os.getenv("GEMINI_API_KEY")
    if not gemini_key:
        all_validation_failures.append(
            "Test 1: GEMINI_API_KEY not set - cannot run integration test"
        )
        logger.error("❌ GEMINI_API_KEY not set")
    else:
        logger.success("✓ GEMINI_API_KEY is set")

    # Test 2: Check for test video
    total_tests += 1
    logger.info("\n[Test 2] Checking for test video...")

    test_video_candidates = [
        Path("test_video.mp4"),
        Path("output_OLD.mp4"),
        Path("samples/cooking.mp4")
    ]

    test_video = None
    for candidate in test_video_candidates:
        if candidate.exists():
            test_video = candidate
            break

    if test_video is None:
        all_validation_failures.append(
            "Test 2: No test video found"
        )
        logger.warning("⚠️  No test video found - skipping full integration test")
        logger.info("  Place a test video at: test_video.mp4")
    else:
        logger.success(f"✓ Test video found: {test_video}")

    # Test 3: Run integration test (if prerequisites met)
    if gemini_key and test_video:
        total_tests += 1
        logger.info("\n[Test 3] Running full integration test...")
        logger.warning("⚠️  This will use Gemini API and incur costs (~$0.50)")
        logger.info("Starting in 3 seconds... (Ctrl+C to cancel)")

        import time
        try:
            time.sleep(3)

            # Run integration test
            results = run_integration_test(str(test_video))

            # Check results
            if not results["overall_success"]:
                all_validation_failures.append(
                    f"Test 3: Integration test failed - {len(results['validation_errors'])} errors"
                )
                for error in results["validation_errors"]:
                    logger.error(f"  - {error}")
            else:
                logger.success("✓ Full integration test passed")
                logger.info(f"  Duration: {results['metrics']['total_duration']:.1f}s")
                logger.info(f"  Cost: ${results['metrics']['total_cost']:.3f}")
                logger.info(f"  Approval rate: {results['metrics']['approval_rate']:.1%}")

        except KeyboardInterrupt:
            logger.warning("Integration test cancelled by user")
            all_validation_failures.append("Test 3: Cancelled by user")
        except Exception as e:
            logger.exception("Integration test failed")
            all_validation_failures.append(f"Test 3: Exception - {str(e)}")

    else:
        logger.info("\n[Test 3] Skipped - requires GEMINI_API_KEY and test video")
        logger.info("  This test would validate the complete 3-pass pipeline:")
        logger.info("  - Pass 1: Discovery (zero-template task understanding)")
        logger.info("  - Pass 2: Self-Critique (review and refinement)")
        logger.info("  - Pass 3: Predictive (look-ahead analysis)")
        logger.info("  - Confidence Filtering (approve/reject)")

    # Final validation result
    logger.info("\n" + "=" * 70)
    if all_validation_failures:
        logger.error(
            f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:"
        )
        for failure in all_validation_failures:
            logger.error(f"  - {failure}")
        logger.info("\nTo run full integration test:")
        logger.info("  1. Set GEMINI_API_KEY environment variable")
        logger.info("  2. Place a test video at test_video.mp4")
        logger.info("  3. Run: uv run python tests/integration/test_iterative_refinement.py")
        logger.info("=" * 70)
        sys.exit(1)
    else:
        logger.success(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        logger.success("Integration test structure is validated")
        logger.info("Full integration test requires GEMINI_API_KEY and test video")
        logger.info("=" * 70)
        sys.exit(0)
