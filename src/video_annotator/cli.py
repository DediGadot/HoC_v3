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
from .pipeline.stage3_understanding_nextgen import run_stage3_nextgen
from .pipeline.stage4_overlay_gen import OverlayGenerationPipeline
from .pipeline.stage5_enhanced_rendering import EnhancedVideoRenderer
from .templates.loader import TemplateRegistry, get_default_registry
from .utils.log_config import setup_logging
from .utils.debug_viz import DebugVisualizer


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
    ),
    debug: bool = typer.Option(
        False,
        "--debug",
        help="Enable comprehensive debug output (debug video, HTML report, detailed logs)"
    ),
    use_nextgen: bool = typer.Option(
        False,
        "--use-nextgen",
        help="Use NEXTGEN 3-pass iterative refinement (zero-template mode with Gemini 2.5)"
    ),
    cache: bool = typer.Option(
        True,
        "--cache/--no-cache",
        help="Enable/disable caching for Gemini API responses (default: enabled)"
    ),
    clear_cache: bool = typer.Option(
        False,
        "--clear-cache",
        help="Clear all cache before running (forces fresh API calls)"
    ),
    cache_stats: bool = typer.Option(
        False,
        "--cache-stats",
        help="Show detailed cache statistics after completion"
    )
):
    """
    Annotate video with tutorial overlays.

    This command processes a video through the complete annotation pipeline:
    1. Scene Analysis - Detect scene boundaries and keyframes
    2. Object Detection - Track tools/ingredients with YOLO
    3. AI Understanding - Map video to template with Gemini 2.0 (or NEXTGEN mode)
    4. Overlay Generation - Create professional arrows, callouts, and effects
    5. Enhanced Rendering - Burn in overlays with GPU acceleration

    Examples:
        # Basic usage (template-based)
        video-annotator annotate cooking_demo.mp4 --template pad_thai

        # NEXTGEN mode (zero-template, 3-pass refinement with Gemini 2.5)
        video-annotator annotate cooking_demo.mp4 --use-nextgen

        # With debug output for inspection
        video-annotator annotate cooking_demo.mp4 --template pad_thai --debug

    NEXTGEN Mode (--use-nextgen):
        Advanced AI-powered annotation with:
        - Zero-template mode: Works without predefined templates
        - 3-pass refinement: Discovery → Self-Critique → Predictive
        - Predictive overlays: Next-step hints, pre-emptive warnings
        - Adaptive difficulty: Auto-adjusts for beginner/intermediate/advanced
        - Gemini 2.5: Latest model with native video understanding
        Cost: ~$0.50 per 5-min video (3.3x standard mode, higher quality)

    Debug Mode:
        When --debug is enabled, the system generates comprehensive debug outputs:
        - Debug video: All detections with bboxes, IDs, and confidence scores
        - Gemini visualization: AI decisions and step mappings on keyframes
        - Raw Gemini response: Full JSON response from AI for inspection
        - HTML report: Interactive report with statistics and timelines

        Debug outputs are saved to: work/debug/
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
    logger.info(f"Template: {template if not use_nextgen else 'NEXTGEN (zero-template)'}")
    logger.info(f"Output: {output}")
    logger.info(f"Work directory: {work_dir}")
    logger.info(f"NEXTGEN mode: {'ENABLED ✓ (3-pass refinement, Gemini 2.5)' if use_nextgen else 'disabled'}")
    logger.info(f"Debug mode: {'ENABLED ✓' if debug else 'disabled'}")
    logger.info(f"Cache: {'ENABLED ✓ (API responses cached)' if cache else 'DISABLED (fresh API calls)'}")

    # Check for Gemini API key
    if not gemini_api_key:
        logger.warning("⚠️  GEMINI_API_KEY not set - Stage 3 will fail")
        logger.info("Set GEMINI_API_KEY environment variable or use --gemini-api-key option")

    # NEXTGEN requires API key
    if use_nextgen and not gemini_api_key:
        logger.error("❌ NEXTGEN mode requires GEMINI_API_KEY")
        logger.info("Set GEMINI_API_KEY environment variable or use --gemini-api-key option")
        sys.exit(1)

    try:
        # Create work directory
        work_dir.mkdir(parents=True, exist_ok=True)

        # Handle cache clearing if requested
        if clear_cache:
            logger.info("🗑️  Clearing all cache...")
            from .utils.gemini_cache import GeminiCache

            # Clear all cache types
            for cache_type in ["temporal", "pass1_discovery", "pass2_critique"]:
                cache_instance = GeminiCache(cache_dir="work/cache", cache_type=cache_type, enabled=True)
                count = cache_instance.clear()
                logger.success(f"  Cleared {count} {cache_type} cache entries")

            logger.success("✅ Cache cleared successfully")

        # Initialize debug visualizer if debug mode enabled
        debug_viz = None
        gemini_raw_response = None
        if debug:
            logger.info("🔍 Debug mode: Creating detailed visualizations and reports")
            debug_viz = DebugVisualizer(work_dir)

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

        # Debug: Keep simple detection video for reference
        if debug and debug_viz:
            logger.info("🔍 Creating simple detection video...")
            debug_viz.create_debug_video(
                video_path=str(input_video),
                detections_path=str(detections_file),
                output_name="stage2_detections_simple.mp4"
            )

        # Stage 3: Visual Understanding
        logger.info("\n" + "=" * 70)
        if use_nextgen:
            logger.info("STAGE 3: Visual Understanding (NEXTGEN - Gemini 2.5, 3-pass refinement)")
        else:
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
                if use_nextgen:
                    # NEXTGEN mode: 3-pass iterative refinement (zero-template)
                    logger.info("🚀 Running NEXTGEN 3-pass analysis (Pass 1: Discovery, Pass 2: Critique, Pass 3: Predictive)")
                    understanding_result = run_stage3_nextgen(
                        video_path=input_video,
                        work_dir=work_dir,
                        gemini_api_key=gemini_api_key,
                        debug=debug,
                        cache_enabled=cache
                    )
                else:
                    # Standard mode: Template-based single pass
                    understanding_pipeline = VisualUnderstandingPipeline(
                        video_path=str(input_video),
                        scenes_path=str(scenes_file),
                        detections_path=str(detections_file),
                        template_name=template,
                        output_dir=work_dir,
                        gemini_api_key=gemini_api_key,
                        debug=debug
                    )
                    understanding_result = understanding_pipeline.process()

            logger.success(f"✅ Stage 3 complete: {len(understanding_result['annotations'])} annotations generated")
            if use_nextgen:
                logger.info("📊 NEXTGEN checkpoints saved:")
                logger.info(f"  - pass1_draft.json (initial discovery)")
                logger.info(f"  - pass2_refined.json (self-critique)")
                logger.info(f"  - pass3_final.json (predictive + adaptive)")
                logger.info(f"  - approved_annotations.json (confidence filtered ≥0.7)")
                if (work_dir / "rejected_annotations.json").exists():
                    logger.info(f"  - rejected_annotations.json (low confidence annotations)")

            # Debug: Create Gemini analysis visualization
            if debug and debug_viz and 'debug_data' in understanding_result:
                logger.info("🔍 Creating Gemini analysis visualization...")

                # Handle NEXTGEN debug data structure (3 passes) vs standard (single pass)
                is_nextgen = understanding_result.get('debug_data', {}).get('nextgen_mode', False)

                if is_nextgen:
                    logger.info("   Using NEXTGEN debug data (3-pass structure)")
                    # For visualization, use Pass 3 (Predictive) as it has the most complete data
                    raw_response = understanding_result['debug_data']['raw_gemini_response'].get('pass3_predictive')
                    logger.info("   Visualizing Pass 3 (Predictive) output with adaptive difficulty")
                else:
                    logger.info("   Using standard debug data (single-pass structure)")
                    raw_response = understanding_result['debug_data']['raw_gemini_response']

                # Need to load keyframes again for visualization
                from .utils.video_io import VideoReader
                reader = VideoReader(str(input_video))
                keyframe_indices = understanding_result['debug_data']['keyframe_indices']
                keyframes_for_viz = []
                for i, frame in enumerate(reader):
                    if i in keyframe_indices:
                        keyframes_for_viz.append(frame)
                    if len(keyframes_for_viz) >= 12:  # Limit for viz
                        break

                debug_viz.visualize_gemini_analysis(
                    keyframes=keyframes_for_viz,
                    frame_indices=keyframe_indices[:len(keyframes_for_viz)],
                    analysis=understanding_result,
                    output_name="stage3_gemini_analysis.jpg"
                )

                # Save raw Gemini response (all passes for NEXTGEN, single for standard)
                gemini_raw_response = understanding_result['debug_data']['raw_gemini_response']
                debug_json = {
                    'raw_gemini_response': gemini_raw_response,
                    'mode': 'nextgen' if is_nextgen else 'standard'
                }
                if is_nextgen:
                    debug_json['pass_count'] = understanding_result['debug_data'].get('pass_count', 3)
                    debug_json['sampling_rates'] = understanding_result['debug_data'].get('sampling_rates', {})

                debug_viz.save_debug_json(
                    debug_json,
                    "stage3_gemini_raw_response.json"
                )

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
                output_dir=work_dir / "overlays",
                detections_path=str(detections_file)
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

        # Debug: Generate comprehensive debug outputs
        if debug and debug_viz:
            logger.info("\n" + "=" * 70)
            logger.info("GENERATING COMPREHENSIVE DEBUG OUTPUTS")
            logger.info("=" * 70)

            # Load all data for report and comprehensive video
            import json
            with open(scenes_file, 'r') as f:
                scenes_data = json.load(f)
            with open(detections_file, 'r') as f:
                detections_data = json.load(f)
            with open(annotations_file, 'r') as f:
                annotations_data = json.load(f)

            # Create comprehensive debug video with ALL features
            logger.info("🎬 Creating comprehensive debug video (detections + overlays + VLM + metrics)...")
            debug_viz.create_comprehensive_debug_video(
                video_path=str(input_video),
                detections_path=str(detections_file),
                annotations_path=str(annotations_file),
                overlay_manifest_path=str(manifest_file),
                scenes_path=str(scenes_file),
                output_name="comprehensive_debug.mp4"
            )

            # Generate HTML report
            logger.info("📊 Generating HTML debug report...")
            gemini_raw = None
            if 'debug_data' in understanding_result:
                gemini_raw = understanding_result['debug_data'].get('raw_gemini_response')

            debug_viz.generate_html_report(
                video_path=str(input_video),
                scenes_data=scenes_data,
                detections_data=detections_data,
                annotations_data=annotations_data,
                gemini_raw_response=gemini_raw,
                output_name="pipeline_debug_report.html"
            )

            logger.success(f"🔍 Debug outputs saved to: {work_dir / 'debug'}")
            logger.info("Debug contents:")
            logger.info("  🎬 comprehensive_debug.mp4 (ALL: detections+overlays+VLM+metrics+scenes)")
            logger.info("  📹 stage2_detections_simple.mp4 (detections only)")
            logger.info("  🖼️  stage3_gemini_analysis.jpg (AI decision visualization)")
            logger.info("  📝 stage3_gemini_raw_response.json (full AI response)")
            logger.info("  📊 pipeline_debug_report.html (interactive report)")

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
        if use_nextgen:
            logger.info("  ✅ Stage 3: Visual Understanding (NEXTGEN - Gemini 2.5, 3-pass)")
            logger.info("      └─ Predictive overlays: next-step hints, warnings, skill indicators")
        else:
            logger.info("  ✅ Stage 3: Visual Understanding (Gemini 2.0)")
        logger.info("  ✅ Stage 4: Overlay Generation (Arrows, Callouts, NEXTGEN overlays)")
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
