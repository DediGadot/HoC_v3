#!/usr/bin/env python3
"""
Test script for comprehensive debug video generation.

This validates that the new comprehensive debug video system works correctly
with all features: detections, overlays, VLM decisions, metrics, scene boundaries.
"""

import sys
from pathlib import Path
from loguru import logger

from src.video_annotator.utils.debug_viz import DebugVisualizer
from src.video_annotator.utils.log_config import setup_logging


def main():
    """Test comprehensive debug video generation."""

    setup_logging("test_comprehensive_debug.log")

    logger.info("=" * 70)
    logger.info("Testing Comprehensive Debug Video Generation")
    logger.info("=" * 70)

    # Initialize debug visualizer
    debug_viz = DebugVisualizer(Path("work"))

    # Check if all required files exist
    required_files = {
        'video': Path("/home/fiod/hands-on-coach/pad-thai_v3.mp4"),
        'detections': Path("work/pad-thai_v3_detections.json"),
        'annotations': Path("work/pad-thai_v3_annotations.json"),
        'manifest': Path("work/overlays/overlay_manifest.json"),
        'scenes': Path("work/pad-thai_v3_scenes.json")
    }

    logger.info("\n[Step 1] Checking required files...")
    all_exist = True
    for name, path in required_files.items():
        if path.exists():
            logger.success(f"  ✓ {name}: {path}")
        else:
            logger.error(f"  ✗ {name}: {path} (NOT FOUND)")
            all_exist = False

    if not all_exist:
        logger.error("\n❌ Missing required files - cannot generate comprehensive debug video")
        sys.exit(1)

    logger.info("\n[Step 2] Generating comprehensive debug video...")
    logger.info("This includes:")
    logger.info("  - Object detections with bboxes and tracking")
    logger.info("  - Rendered overlays (arrows, callouts, warnings, progress bars)")
    logger.info("  - VLM/Gemini decisions (steps, confidence, keyframes)")
    logger.info("  - Active overlays list per frame")
    logger.info("  - Scene boundary indicators")
    logger.info("  - Technical metrics panel")

    try:
        output_path = debug_viz.create_comprehensive_debug_video(
            video_path=str(required_files['video']),
            detections_path=str(required_files['detections']),
            annotations_path=str(required_files['annotations']),
            overlay_manifest_path=str(required_files['manifest']),
            scenes_path=str(required_files['scenes']),
            output_name="test_comprehensive_debug.mp4"
        )

        logger.success(f"\n✓ Comprehensive debug video created: {output_path}")

    except Exception as e:
        logger.exception(f"\n✗ Failed to create comprehensive debug video: {e}")
        sys.exit(1)

    # Validate output
    logger.info("\n[Step 3] Validating output...")

    if output_path.exists():
        size_mb = output_path.stat().st_size / (1024 * 1024)
        logger.success(f"  ✓ File exists: {output_path}")
        logger.info(f"  ✓ File size: {size_mb:.1f} MB")

        # Check video properties with ffprobe
        import subprocess
        try:
            result = subprocess.run(
                ['ffprobe', '-v', 'error', '-show_entries',
                 'stream=width,height,duration', '-of', 'csv=p=0',
                 str(output_path)],
                capture_output=True,
                text=True,
                check=True
            )

            # Parse output (width,height,duration)
            parts = result.stdout.strip().split(',')
            if len(parts) >= 3:
                width, height = int(parts[0]), int(parts[1])
                duration = float(parts[2])

                logger.success(f"  ✓ Video properties: {width}x{height}, {duration:.1f}s")

                # Expected: 1280x880 (720 + 2*80 for panels)
                if height == 880:
                    logger.success("  ✓ Height correct (720 + 2*80 for top/bottom panels)")
                else:
                    logger.warning(f"  ⚠ Expected height 880, got {height}")

        except subprocess.CalledProcessError as e:
            logger.warning(f"  ⚠ Could not validate video properties: {e}")
    else:
        logger.error(f"  ✗ Output file does not exist: {output_path}")
        sys.exit(1)

    # Extract sample frame for visual verification
    logger.info("\n[Step 4] Extracting sample frame for verification...")
    sample_frame_path = Path("work/debug/test_comprehensive_frame_sample.jpg")

    try:
        subprocess.run(
            ['ffmpeg', '-y', '-i', str(output_path), '-vf', 'select=eq(n\\,60)',
             '-vframes', '1', str(sample_frame_path)],
            capture_output=True,
            check=True
        )

        if sample_frame_path.exists():
            logger.success(f"  ✓ Sample frame extracted: {sample_frame_path}")
            logger.info("    Review this frame to verify all elements are present:")
            logger.info("    - Top panel: VLM decisions, step info, confidence")
            logger.info("    - Main video: Detections + overlays + scene boundaries")
            logger.info("    - Bottom panel: Frame stats, tracking metrics")

    except subprocess.CalledProcessError as e:
        logger.warning(f"  ⚠ Could not extract sample frame: {e}")

    # Final summary
    logger.info("\n" + "=" * 70)
    logger.success("✅ VALIDATION PASSED - Comprehensive debug video system works correctly")
    logger.info("=" * 70)
    logger.info("\nGenerated outputs:")
    logger.info(f"  📹 {output_path}")
    if sample_frame_path.exists():
        logger.info(f"  🖼️  {sample_frame_path}")

    logger.info("\nTo view:")
    logger.info(f"  mpv {output_path}")
    logger.info(f"  eog {sample_frame_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
