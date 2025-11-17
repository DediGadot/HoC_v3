"""
Test script to generate professional mode overlays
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
    logger.info("Testing Professional Mode Overlay Generation")
    logger.info("=" * 70)

    # Paths
    video_path = "pad-thai_v3.mp4"
    annotations_path = "work/pad-thai_v3_annotations.json"
    detections_path = "work/pad-thai_v3_detections.json"
    overlays_dir = Path("work/overlays_professional")
    output_video = "output_professional.mp4"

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

    # Stage 5: Render video with professional overlays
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
    logger.info("COMPARISON:")
    logger.info("  - Standard/NEXTGEN: output.mp4 (warnings, pro tips, busy)")
    logger.info("  - Professional: output_professional.mp4 (clean, minimal)")
    logger.info("=" * 70)
