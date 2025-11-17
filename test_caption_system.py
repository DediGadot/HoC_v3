"""
Test script to regenerate comprehensive debug video with new caption system.

This uses existing pipeline outputs from work/ directory to test the
caption rendering without running the entire annotation pipeline.
"""

from pathlib import Path
from video_annotator.utils.debug_viz import DebugVisualizer
from loguru import logger

def main():
    """Regenerate comprehensive debug video with caption system."""

    logger.info("=" * 80)
    logger.info("Testing VLM Caption System")
    logger.info("=" * 80)

    # Paths to existing pipeline outputs
    work_dir = Path("work")

    # Input files (using original pad-thai video)
    video_path = "/home/fiod/hands-on-coach/pad-thai_v3.mp4"
    detections_path = work_dir / "pad-thai_v3_detections.json"
    annotations_path = work_dir / "pad-thai_v3_annotations.json"
    overlay_manifest_path = work_dir / "overlays" / "overlay_manifest.json"
    scenes_path = work_dir / "pad-thai_v3_scenes.json"

    # Verify files exist
    missing_files = []
    for file_path in [video_path, detections_path, annotations_path, overlay_manifest_path, scenes_path]:
        if not Path(file_path).exists():
            missing_files.append(str(file_path))

    if missing_files:
        logger.error(f"Missing required files:")
        for file_path in missing_files:
            logger.error(f"  - {file_path}")
        logger.error("Please ensure pipeline has been run at least once.")
        return 1

    logger.info("All required files found. Generating debug video with captions...")

    # Create debug visualizer
    debug_viz = DebugVisualizer(output_dir=work_dir)

    # Generate comprehensive debug video with new caption system
    output_path = debug_viz.create_comprehensive_debug_video(
        video_path=video_path,
        detections_path=str(detections_path),
        annotations_path=str(annotations_path),
        overlay_manifest_path=str(overlay_manifest_path),
        scenes_path=str(scenes_path),
        output_name="comprehensive_debug_with_captions.mp4"
    )

    logger.success("=" * 80)
    logger.success(f"Caption test complete! Output: {output_path}")
    logger.success("=" * 80)

    # Show caption statistics
    file_size = output_path.stat().st_size / (1024 * 1024)  # MB
    logger.info(f"File size: {file_size:.1f} MB")
    logger.info("")
    logger.info("Next steps:")
    logger.info("  1. Play the video to verify caption display")
    logger.info("  2. Check caption stacking (multiple simultaneous messages)")
    logger.info("  3. Verify color coding by message type")
    logger.info("  4. Confirm 82% opacity and readability")
    logger.info("")
    logger.info(f"Video location: {output_path}")

    return 0

if __name__ == "__main__":
    import sys
    sys.exit(main())
