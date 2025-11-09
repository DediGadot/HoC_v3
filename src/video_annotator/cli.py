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

import typer
from loguru import logger

from .pipeline.stage1_scene_analysis import SceneAnalyzer
from .pipeline.stage5_rendering import VideoRenderer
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
    )
):
    """
    Annotate video with tutorial overlays.

    This command processes a video through the annotation pipeline:
    1. Scene Analysis - Detect task steps
    2. Object Detection - Track tools/ingredients (TODO: Phase 2)
    3. AI Understanding - Map to template (TODO: Phase 3)
    4. Overlay Generation - Create annotations (TODO: Phase 4)
    5. Rendering - Burn in overlays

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
    logger.info("Video Tutorial Annotator")
    logger.info("=" * 70)

    logger.info(f"Input video: {input_video}")
    logger.info(f"Template: {template}")
    logger.info(f"Output: {output}")
    logger.info(f"Work directory: {work_dir}")

    try:
        # Create work directory
        work_dir.mkdir(parents=True, exist_ok=True)

        # Stage 1: Scene Analysis
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 1: Scene Analysis")
        logger.info("=" * 70)

        analyzer = SceneAnalyzer(str(input_video), work_dir)
        scenes_result = analyzer.analyze()

        logger.success(f"✅ Stage 1 complete: {scenes_result['total_scenes']} scenes detected")

        # TODO: Stage 2 - Object Detection (Phase 2)
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 2: Object Detection - TODO (Phase 2)")
        logger.info("=" * 70)
        logger.warning("⚠️  Stage 2 not implemented yet - will be added in Phase 2")

        # TODO: Stage 3 - Visual Understanding (Phase 3)
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 3: Visual Understanding - TODO (Phase 3)")
        logger.info("=" * 70)
        logger.warning("⚠️  Stage 3 not implemented yet - will be added in Phase 3")
        logger.info(f"Selected template: {template} (not used yet)")

        # TODO: Stage 4 - Overlay Generation (Phase 4)
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 4: Overlay Generation - TODO (Phase 4)")
        logger.info("=" * 70)
        logger.warning("⚠️  Stage 4 not implemented yet - will be added in Phase 4")

        # Stage 5: Rendering
        logger.info("\n" + "=" * 70)
        logger.info("STAGE 5: Video Rendering")
        logger.info("=" * 70)

        # For now, use dummy annotations
        annotations_file = work_dir / f"{input_video.stem}_annotations.json"

        # Create dummy annotations file
        import json
        with open(annotations_file, 'w') as f:
            json.dump({
                "video_path": str(input_video),
                "template_name": template,
                "annotations": []  # Empty for now
            }, f, indent=2)

        renderer = VideoRenderer(
            str(input_video),
            str(annotations_file),
            str(output)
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
        logger.info("Phase 1 Implementation Status:")
        logger.info("  ✅ Stage 1: Scene Analysis")
        logger.info("  ⏳ Stage 2: Object Detection (Phase 2)")
        logger.info("  ⏳ Stage 3: Visual Understanding (Phase 3)")
        logger.info("  ⏳ Stage 4: Overlay Generation (Phase 4)")
        logger.info("  ✅ Stage 5: Video Rendering (basic)")
        logger.info("=" * 70)

    except Exception as e:
        logger.exception(f"Pipeline failed: {e}")
        sys.exit(1)


@app.command()
def version():
    """Show version information."""
    typer.echo("Video Tutorial Annotator v0.1.0")
    typer.echo("Phase 1: Core Pipeline - Scene Analysis & Basic Rendering")


@app.command()
def list_templates():
    """List available task templates."""
    typer.echo("Available templates:")
    typer.echo("\nCooking:")
    typer.echo("  - pad_thai (TODO: Phase 3)")
    typer.echo("  - scrambled_eggs (TODO: Phase 3)")
    typer.echo("  - stir_fry (TODO: Phase 3)")
    typer.echo("\nRepair:")
    typer.echo("  - coffee_machine (TODO: Phase 3)")
    typer.echo("  - bicycle_tire (TODO: Phase 3)")
    typer.echo("\nNote: Template system will be implemented in Phase 3")


if __name__ == "__main__":
    app()
