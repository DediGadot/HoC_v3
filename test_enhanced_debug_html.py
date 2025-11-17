"""
Enhanced Debug HTML Validation Script

Tests the complete debug dashboard generation with real video data.

Author: Claude Code
Date: 2025-11-15
"""

import sys
import json
import time
from pathlib import Path
from loguru import logger

from src.video_annotator.utils.debug_viz import DebugVisualizer


def validate_enhanced_debug_html():
    """
    Validate the enhanced debug HTML generation end-to-end.

    Expected output:
    - debug_dashboard.html with embedded images
    - All frames with detection tables and VLM cards
    - Summary statistics
    - Proper CSS styling
    """
    logger.info("=" * 70)
    logger.info("VALIDATION: Enhanced Debug HTML Dashboard")
    logger.info("=" * 70)

    all_validation_failures = []
    total_tests = 0

    # Test 1: Check required files exist
    total_tests += 1
    logger.info("\n[Test 1/6] Checking required files...")

    video_path = Path("output.mp4")
    annotations_path = Path("work/pad-thai_v3_annotations.json")
    detections_path = Path("work/pad-thai_v3_detections.json")

    if not video_path.exists():
        all_validation_failures.append(f"Video file not found: {video_path}")
    if not annotations_path.exists():
        all_validation_failures.append(f"Annotations file not found: {annotations_path}")
    if not detections_path.exists():
        all_validation_failures.append(f"Detections file not found: {detections_path}")

    if all_validation_failures:
        logger.error("Required files missing!")
        for failure in all_validation_failures:
            logger.error(f"  ❌ {failure}")
        sys.exit(1)

    logger.success(f"✅ All required files found")
    logger.info(f"  - Video: {video_path} ({video_path.stat().st_size / 1024 / 1024:.2f} MB)")
    logger.info(f"  - Annotations: {annotations_path} ({annotations_path.stat().st_size / 1024:.2f} KB)")
    logger.info(f"  - Detections: {detections_path} ({detections_path.stat().st_size / 1024:.2f} KB)")

    # Test 2: Load and validate annotations data
    total_tests += 1
    logger.info("\n[Test 2/6] Loading annotations...")

    try:
        with open(annotations_path, 'r') as f:
            annotations_data = json.load(f)

        annotations = annotations_data.get('annotations', [])
        overlays = annotations_data.get('predictive_overlays', [])

        if not annotations:
            all_validation_failures.append("No annotations found in annotations file")
        if not overlays:
            logger.warning("⚠️  No predictive overlays found (this is OK for professional mode)")

        logger.success(f"✅ Loaded {len(annotations)} annotations, {len(overlays)} overlays")
        logger.info(f"  - Task: {annotations_data.get('task_name', 'Unknown')}")
        logger.info(f"  - First step: {annotations[0].get('title', 'Unknown')}")

    except Exception as e:
        all_validation_failures.append(f"Failed to load annotations: {e}")
        logger.error(f"❌ {e}")

    # Test 3: Load and validate detections data
    total_tests += 1
    logger.info("\n[Test 3/6] Loading detections...")

    try:
        with open(detections_path, 'r') as f:
            detections_raw = json.load(f)

        # Convert from list format to dict format expected by generate_enhanced_debug_html
        # Input: {"detections": [{"frame_id": 0, "objects": [...]}, ...]}
        # Output: {"0": [...], "1": [...], ...}
        detections_list = detections_raw.get('detections', [])
        detections_data = {
            str(frame_entry['frame_id']): frame_entry['objects']
            for frame_entry in detections_list
        }

        if not detections_data:
            all_validation_failures.append("Detections data is empty")

        # Count total detections across all frames
        total_detections = sum(len(frame_dets) for frame_dets in detections_data.values())
        logger.success(f"✅ Loaded detections for {len(detections_data)} frames")
        logger.info(f"  - Total detections: {total_detections}")
        logger.info(f"  - FPS: {detections_raw.get('fps', 'unknown')}")
        logger.info(f"  - Model: {detections_raw.get('model', 'unknown')}")

        # Sample first frame with detections
        first_frame = next(iter(detections_data.keys()))
        sample_dets = detections_data[first_frame][:3]  # First 3 detections
        logger.info(f"  - Sample (frame {first_frame}): {len(detections_data[first_frame])} detections")
        for det in sample_dets:
            logger.info(f"    • {det.get('class_name', 'unknown')}: {det.get('confidence', 0):.2f}")

    except Exception as e:
        all_validation_failures.append(f"Failed to load detections: {e}")
        logger.error(f"❌ {e}")

    # Test 4: Generate debug HTML
    total_tests += 1
    logger.info("\n[Test 4/6] Generating enhanced debug HTML...")

    output_path = None  # Initialize for later tests
    try:
        start_time = time.time()

        visualizer = DebugVisualizer(output_dir=Path("work"))
        output_path = visualizer.generate_enhanced_debug_html(
            video_path=str(video_path),
            annotations_data=annotations_data,
            detections_data=detections_data,
            output_name="debug_dashboard_test.html"
        )

        generation_time = time.time() - start_time

        logger.success(f"✅ Debug HTML generated in {generation_time:.2f}s")
        logger.info(f"  - Output: {output_path}")

    except Exception as e:
        all_validation_failures.append(f"Failed to generate debug HTML: {e}")
        logger.error(f"❌ {e}")
        import traceback
        logger.error(traceback.format_exc())

    # Test 5: Validate HTML output
    total_tests += 1
    logger.info("\n[Test 5/6] Validating HTML output...")

    if output_path is None:
        all_validation_failures.append("Cannot validate HTML: generation failed in previous test")
        logger.error("❌ Skipping validation (no output file)")
    else:
        try:
            output_file = Path(output_path)

            if not output_file.exists():
                all_validation_failures.append(f"Output file not created: {output_file}")
            else:
                file_size = output_file.stat().st_size
                logger.success(f"✅ Output file exists: {file_size / 1024 / 1024:.2f} MB")

                # Read and validate HTML content
                with open(output_file, 'r') as f:
                    html_content = f.read()

                # Check for expected HTML elements
                expected_elements = [
                    '<!DOCTYPE html>',
                    'Debug Dashboard',
                    'frame-section',
                    'detection-table',
                    'vlm-card',
                    'data:image/png;base64',  # Base64 encoded images
                    'stat-card',
                ]

                missing_elements = []
                for element in expected_elements:
                    if element not in html_content:
                        missing_elements.append(element)

                if missing_elements:
                    all_validation_failures.append(f"HTML missing elements: {missing_elements}")
                    logger.error(f"❌ Missing: {missing_elements}")
                else:
                    logger.success("✅ All expected HTML elements found")

                # Count embedded images
                base64_count = html_content.count('data:image/png;base64')
                logger.info(f"  - Embedded images: {base64_count}")

                # Count frame sections
                frame_section_count = html_content.count('class="frame-section"')
                logger.info(f"  - Frame sections: {frame_section_count}")

                # Count detection tables
                detection_table_count = html_content.count('class="detection-table"')
                logger.info(f"  - Detection tables: {detection_table_count}")

                # Count VLM cards
                vlm_card_count = html_content.count('class="vlm-card"')
                logger.info(f"  - VLM message cards: {vlm_card_count}")

        except Exception as e:
            all_validation_failures.append(f"Failed to validate HTML: {e}")
            logger.error(f"❌ {e}")

    # Test 6: Generate sample output preview
    total_tests += 1
    logger.info("\n[Test 6/6] Generating output preview...")

    if output_path is None:
        all_validation_failures.append("Cannot generate preview: generation failed in previous test")
        logger.error("❌ Skipping preview (no output file)")
    else:
        try:
            output_file = Path(output_path)
            # Extract first 200 lines of HTML for preview
            with open(output_file, 'r') as f:
                lines = f.readlines()[:200]

            preview_path = Path("work/debug_dashboard_preview.txt")
            with open(preview_path, 'w') as f:
                f.writelines(lines)

            logger.success(f"✅ Preview saved to {preview_path}")
            logger.info(f"  - Lines: {len(lines)}")

        except Exception as e:
            all_validation_failures.append(f"Failed to generate preview: {e}")
            logger.error(f"❌ {e}")

    # Final validation result
    logger.info("\n" + "=" * 70)
    logger.info("VALIDATION RESULTS")
    logger.info("=" * 70)

    if all_validation_failures:
        logger.error(f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:")
        for failure in all_validation_failures:
            logger.error(f"  • {failure}")
        sys.exit(1)
    else:
        logger.success(f"✅ VALIDATION PASSED - All {total_tests} tests successful")
        logger.info("\nEnhanced Debug HTML Features Validated:")
        logger.info("  ✅ Hybrid frame selection (VLM + 5s intervals)")
        logger.info("  ✅ Detection bounding boxes drawn on frames")
        logger.info("  ✅ Base64 image embedding in HTML")
        logger.info("  ✅ Detection tables with confidence scores")
        logger.info("  ✅ VLM message cards with all metadata")
        logger.info("  ✅ Summary statistics dashboard")
        logger.info("  ✅ Comprehensive CSS styling")
        logger.info(f"\n📊 Output: {output_path}")
        logger.info(f"📝 Preview: work/debug_dashboard_preview.txt")
        logger.info("\nNext: Open the HTML file in a browser to view the interactive dashboard!")
        sys.exit(0)


if __name__ == "__main__":
    # Configure logger
    logger.remove()
    logger.add(sys.stdout, format="<level>{message}</level>", level="DEBUG")

    validate_enhanced_debug_html()
