"""
Simple test to verify professional mode works end-to-end
"""
import sys
from pathlib import Path

# Add project to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from video_annotator.pipeline.stage4_overlay_gen import OverlayGenerationPipeline
from video_annotator.pipeline.stage5_enhanced_rendering import EnhancedVideoRenderer
from loguru import logger

if __name__ == "__main__":
    logger.info("=" * 70)
    logger.info("Professional Mode End-to-End Test")
    logger.info("=" * 70)

    # Use absolute paths
    video_path = "/home/fiod/hands-on-coach/pad-thai_v3.mp4"
    annotations_path = "/home/fiod/hoc_v3/work/pad-thai_v3_annotations.json"
    detections_path = "/home/fiod/hoc_v3/work/pad-thai_v3_detections.json"
    overlays_dir = Path("/home/fiod/hoc_v3/work/overlays_professional")
    output_video = "/home/fiod/hoc_v3/output_professional.mp4"

    # Verify files exist
    for path in [video_path, annotations_path, detections_path]:
        if not Path(path).exists():
            logger.error(f"File not found: {path}")
            sys.exit(1)

    logger.success("✅ All input files found")

    # Clean overlay directory
    import shutil
    if overlays_dir.exists():
        shutil.rmtree(overlays_dir)
    overlays_dir.mkdir(parents=True, exist_ok=True)

    try:
        # Stage 4: Generate professional overlays
        logger.info("\n📊 STAGE 4: Generating Professional Overlays")
        overlay_pipeline = OverlayGenerationPipeline(
            video_path=video_path,
            annotations_path=annotations_path,
            output_dir=overlays_dir,
            detections_path=detections_path,
            professional_mode=True,
            professional_style="modern"
        )
        manifest = overlay_pipeline.process()

        logger.success(f"✅ Generated {len(manifest['overlay_tracks'])} professional overlay tracks")

        # Stage 5: Render video
        logger.info("\n🎬 STAGE 5: Rendering Video with Professional Overlays")
        renderer = EnhancedVideoRenderer(
            video_path=video_path,
            overlay_manifest_path=str(overlays_dir / "overlay_manifest.json"),
            output_path=output_video,
            detections_path=detections_path,
            annotations_path=annotations_path,
            professional_mode=True
        )
        renderer.render()

        logger.success(f"✅ Professional mode video saved: {output_video}")
        logger.info("\n" + "=" * 70)
        logger.info("SUCCESS! Professional mode video generated")
        logger.info(f"Output: {output_video}")
        logger.info("=" * 70)

    except Exception as e:
        logger.exception(f"Test failed: {e}")
        sys.exit(1)
