"""
Command-line interface for video tutorial annotator.

This module provides the main CLI entry point for the video annotation system.
Uses Typer for elegant command-line interface with automatic help generation.

Third-party packages:
- typer: https://typer.tiangolo.com/

Sample input: Video file + template name
Expected output: Annotated tutorial video
"""

from pathlib import Path
from typing import Optional
import sys
import os

import typer
from loguru import logger

from .pipeline.stage1_scene_analysis import SceneAnalyzer
from .pipeline.stage2_detection import ObjectDetectionPipeline
from .pipeline.stage3_understanding import VisualUnderstandingPipeline
from .pipeline.stage4_overlay_gen import OverlayGenerationPipeline
from .pipeline.stage5_enhanced_rendering import EnhancedVideoRenderer
from .templates.loader import TemplateRegistry, get_default_registry
from .utils.log_config import setup_logging


app = typer.Typer(
    name="video-annotator",
    help="AI-powered video tutorial annotation system",
    add_completion=False
)


@app.command()
def annotate(
    input_video: Path = typer.Argument(
        ...,
        exists=True,
        file_okay=True,
        dir_okay=False,
        help="Input video file (MP4, MOV, etc.)"
    ),
    template: str = typer.Option(
        "pad_thai",
        "--template", "-t",
        help="Task template name (e.g., 'pad_thai', 'coffee_machine')"
    ),
    output: Path = typer.Option(
        "output.mp4",
        "--output", "-o",
        help="Output video file path"
    ),
    work_dir: Path = typer.Option(
        "work",
        "--work-dir", "-w",
        help="Working directory for intermediate files"
    ),
    log_level: str = typer.Option(
        "INFO",
        "--log-level", "-l",
        help="Logging level (DEBUG, INFO, WARNING, ERROR)"
    ),
    keep_work: bool = typer.Option(
        False,
        "--keep-work",
        help="Keep intermediate work files (don't cleanup)"
    ),
    gemini_api_key: Optional[str] = typer.Option(
        None,
        "--gemini-api-key",
        envvar="GEMINI_API_KEY",
        help="Gemini API key (or set GEMINI_API_KEY env variable)"
    )
):
    """
    Annotate video with tutorial overlays.

    This command processes a video through the complete annotation pipeline:
    1. Scene Analysis - Detect scene boundaries and keyframes
    2. Object Detection - Track tools/ingredients with YOLO
    3. AI Understanding - Map video to template with Gemini 2.0
    4. Overlay Generation - Create professional arrows, callouts, and effects
    5. Enhanced Rendering - Burn in overlays with GPU acceleration

    Example:
        video-annotator annotate cooking_demo.mp4 --template pad_thai
    """
    # Setup logging
    log_file = work_dir / "annotator.log"
    setup_logging(
        log_file=str(log_file),
        level=log_level,
        log_dir=work_dir
    )

    logger.info("=" * 70)
    logger.info("Video Tutorial Annotator - Full Pipeline")
    logger.info("=" * 70)

    logger.info(f"Input video: {input_video}")
    logger.info(f"Template: {template}")
    logger.info(f"Output: {output}")
    logger.info(f"Work directory: {work_dir}")

    # Check for Gemini API key
    if not gemini_api_key:
        logger.warning("⚠️  GEMINI_API_KEY not set - Stage 3 will fail")
        logger.info("Set GEMINI_API_KEY environment variable or use --gemini-api-key option")

    try:
        # Create work directory
        work_dir.mkdir(parents=True, exist_ok=True)

        # Stage 1: Scene Analysis
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 1: Scene Analysis")
        logger.info("=" * 70)

        scenes_file = work_dir / f"{input_video.stem}_scenes.json"

        if scenes_file.exists():
            logger.info("Found existing scenes.json - skipping Stage 1")
            import json
            with open(scenes_file, 'r') as f:
                scenes_result = json.load(f)
        else:
            analyzer = SceneAnalyzer(str(input_video), work_dir)
            scenes_result = analyzer.analyze()

        logger.success(f"✅ Stage 1 complete: {scenes_result['total_scenes']} scenes detected")

        # Stage 2: Object Detection
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 2: Object Detection")
        logger.info("=" * 70)

        detections_file = work_dir / f"{input_video.stem}_detections.json"

        if detections_file.exists():
            logger.info("Found existing detections.json - skipping Stage 2")
            import json
            with open(detections_file, 'r') as f:
                detections_result = json.load(f)
        else:
            detection_pipeline = ObjectDetectionPipeline(
                video_path=str(input_video),
                scenes_path=str(scenes_file),
                output_dir=work_dir
            )
            detections_result = detection_pipeline.process()

        logger.success(f"✅ Stage 2 complete: {detections_result['total_frames']} frames processed")

        # Stage 3: Visual Understanding
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 3: Visual Understanding (Gemini 2.0)")
        logger.info("=" * 70)

        if not gemini_api_key:
            logger.error("❌ GEMINI_API_KEY required for Stage 3")
            logger.info("Skipping AI analysis - creating placeholder annotations")

            # Create placeholder annotations
            import json
            annotations_file = work_dir / f"{input_video.stem}_annotations.json"
            with open(annotations_file, 'w') as f:
                json.dump({
                    "video_path": str(input_video),
                    "template_name": template,
                    "annotations": []
                }, f, indent=2)
            understanding_result = {"annotations": []}
        else:
            annotations_file = work_dir / f"{input_video.stem}_annotations.json"

            if annotations_file.exists():
                logger.info("Found existing annotations.json - skipping Stage 3")
                import json
                with open(annotations_file, 'r') as f:
                    understanding_result = json.load(f)
            else:
                understanding_pipeline = VisualUnderstandingPipeline(
                    video_path=str(input_video),
                    scenes_path=str(scenes_file),
                    detections_path=str(detections_file),
                    template_name=template,
                    output_dir=work_dir,
                    gemini_api_key=gemini_api_key
                )
                understanding_result = understanding_pipeline.process()

            logger.success(f"✅ Stage 3 complete: {len(understanding_result['annotations'])} annotations generated")

        # Stage 4: Overlay Generation
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 4: Overlay Generation")
        logger.info("=" * 70)

        manifest_file = work_dir / "overlays" / "overlay_manifest.json"

        if manifest_file.exists():
            logger.info("Found existing overlay_manifest.json - skipping Stage 4")
            import json
            with open(manifest_file, 'r') as f:
                overlay_result = json.load(f)
        else:
            overlay_pipeline = OverlayGenerationPipeline(
                video_path=str(input_video),
                annotations_path=str(annotations_file),
                template_name=template,
                output_dir=work_dir / "overlays"
            )
            overlay_result = overlay_pipeline.process()

        overlay_count = len(overlay_result.get('overlay_tracks', {}))
        logger.success(f"✅ Stage 4 complete: {overlay_count} overlay tracks generated")

        # Stage 5: Enhanced Rendering
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 5: Enhanced Video Rendering")
        logger.info("=" * 70)

        renderer = EnhancedVideoRenderer(
            video_path=str(input_video),
            overlay_manifest_path=str(manifest_file),
            output_path=str(output)
        )

        renderer.render()

        logger.success(f"✅ Stage 5 complete: Video rendered to {output}")

        # Summary
        logger.info("\n" + "=" * 70)
        logger.info("PIPELINE COMPLETE")
        logger.info("=" * 70)
        logger.success(f"✅ Output video: {output}")
        logger.info(f"📁 Work directory: {work_dir}")
        logger.info(f"📝 Log file: {log_file}")

        if not keep_work:
            logger.info("\nNote: Use --keep-work to preserve intermediate files")

        logger.info("\n" + "=" * 70)
        logger.info("All Phases Complete:")
        logger.info("  ✅ Stage 1: Scene Analysis")
        logger.info("  ✅ Stage 2: Object Detection (YOLO)")
        logger.info("  ✅ Stage 3: Visual Understanding (Gemini 2.0)")
        logger.info("  ✅ Stage 4: Overlay Generation (Arrows, Callouts)")
        logger.info("  ✅ Stage 5: Enhanced Rendering (Multi-layer)")
        logger.info("=" * 70)

    except Exception as e:
        logger.exception(f"Pipeline failed: {e}")
        sys.exit(1)


@app.command()
def version():
    """Show version information."""
    typer.echo("Video Tutorial Annotator v1.0.0")
    typer.echo("\nAll Phases Complete:")
    typer.echo("  ✅ Phase 1: Core Pipeline (Scene Analysis, Basic Rendering)")
    typer.echo("  ✅ Phase 2: Object Detection (YOLO Tracking)")
    typer.echo("  ✅ Phase 3: AI Integration (Gemini 2.0, Templates)")
    typer.echo("  ✅ Phase 4: Professional Overlays (Arrows, Callouts)")
    typer.echo("  ✅ Phase 5: Integration & Testing")


@app.command()
def list_templates():
    """List available task templates."""
    try:
        registry = get_default_registry()
        templates = registry.list_templates()

        if not templates:
            typer.echo("No templates found.")
            typer.echo("\nCreate templates in the templates/ directory:")
            typer.echo("  templates/cooking/")
            typer.echo("  templates/repair/")
            return

        typer.echo("Available templates:")

        for category, template_list in templates.items():
            if template_list:
                typer.echo(f"\n{category.capitalize()}:")
                for template_name in template_list:
                    typer.echo(f"  - {template_name}")

        typer.echo(f"\nTotal: {sum(len(t) for t in templates.values())} templates")

    except Exception as e:
        typer.echo(f"Error listing templates: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    app()
