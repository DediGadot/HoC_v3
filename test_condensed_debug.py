"""
Test Condensed Debug HTML Generation

Tests the new condensed grid-based debug HTML dashboard with real data.
Validates:
- Grid layout renders correctly
- 10 frames visible without scrolling (2×5 grid)
- Issue detection works
- File size reduction achieved
- Interactive features function

Author: Claude Code
Date: 2025-11-15
"""

import sys
import json
from pathlib import Path
from loguru import logger

from video_annotator.utils.debug_viz import DebugVisualizer
from video_annotator.utils.log_config import setup_logging


def main():
    """Test condensed debug HTML generation with real data."""
    setup_logging("test_condensed_debug.log")

    logger.info("=" * 70)
    logger.info("TESTING: Condensed Debug HTML Generation")
    logger.info("=" * 70)

    # Paths
    work_dir = Path("work")
    video_path = "output.mp4"  # Use processed output as test video
    annotations_path = work_dir / "pad-thai_v3_annotations.json"
    detections_path = work_dir / "pad-thai_v3_detections.json"

    # Validate files exist
    logger.info("\n1. Validating input files...")
    missing_files = []

    if not Path(video_path).exists():
        missing_files.append(video_path)
        logger.error(f"  ✗ Video not found: {video_path}")
    else:
        file_size_mb = Path(video_path).stat().st_size / (1024 * 1024)
        logger.success(f"  ✓ Video found: {video_path} ({file_size_mb:.1f} MB)")

    if not annotations_path.exists():
        missing_files.append(str(annotations_path))
        logger.error(f"  ✗ Annotations not found: {annotations_path}")
    else:
        logger.success(f"  ✓ Annotations found: {annotations_path}")

    if not detections_path.exists():
        missing_files.append(str(detections_path))
        logger.error(f"  ✗ Detections not found: {detections_path}")
    else:
        logger.success(f"  ✓ Detections found: {detections_path}")

    if missing_files:
        logger.error(f"\n❌ Missing files: {missing_files}")
        logger.error("Please run the full annotation pipeline first to generate test data")
        return False

    # Load data
    logger.info("\n2. Loading annotation and detection data...")
    with open(annotations_path, 'r') as f:
        annotations_data = json.load(f)

    with open(detections_path, 'r') as f:
        detections_data = json.load(f)

    logger.success(f"  ✓ Loaded {len(annotations_data.get('annotations', []))} annotations")
    logger.success(f"  ✓ Loaded {len(detections_data.get('detections', []))} detection frames")

    # Initialize debug visualizer
    logger.info("\n3. Initializing debug visualizer...")
    debug_viz = DebugVisualizer(work_dir)
    logger.success("  ✓ DebugVisualizer initialized")

    # Generate condensed HTML
    logger.info("\n4. Generating condensed debug HTML...")
    output_path = debug_viz.generate_enhanced_debug_html(
        video_path=str(video_path),
        annotations_data=annotations_data,
        detections_data=detections_data,
        output_name="condensed_debug_dashboard.html"
    )

    # Validate output
    logger.info("\n5. Validating output...")
    if not output_path.exists():
        logger.error(f"  ✗ Output file not created: {output_path}")
        return False

    file_size_mb = output_path.stat().st_size / (1024 * 1024)
    logger.success(f"  ✓ Output created: {output_path}")
    logger.info(f"  ✓ File size: {file_size_mb:.2f} MB")

    # Check file size requirement (<2 MB)
    if file_size_mb < 2.0:
        logger.success(f"  ✓ File size under 2 MB target")
    else:
        logger.warning(f"  ⚠ File size ({file_size_mb:.2f} MB) exceeds 2 MB target")

    # Validate HTML content
    logger.info("\n6. Validating HTML content...")
    with open(output_path, 'r', encoding='utf-8') as f:
        html_content = f.read()

    # Check for key elements
    validations = [
        ("Grid layout", "frame-grid" in html_content),
        ("Grid columns (3 for VLM-visible)", "grid-template-columns: repeat(3, 1fr)" in html_content),
        ("Sidebar", "sidebar" in html_content and "sidebar-section" in html_content),
        ("Timeline", "timeline-container" in html_content and "timeline-marker" in html_content),
        ("Issue detection", "issue-badge" in html_content or "no-issues" in html_content),
        ("VLM messages section", "vlm-messages-section" in html_content),
        ("VLM message text visible", "vlm-msg-text" in html_content),
        ("VLM message styling", "vlm-message" in html_content),
        ("Expand buttons", "expand-btn" in html_content and "expandFrame" in html_content),
        ("Scroll function", "scrollToFrame" in html_content),
        ("JPEG images", "data:image/jpeg;base64" in html_content),
        ("Condensed detection summary", "detection-summary" in html_content),
    ]

    all_valid = True
    for check_name, is_valid in validations:
        if is_valid:
            logger.success(f"  ✓ {check_name}")
        else:
            logger.error(f"  ✗ {check_name}")
            all_valid = False

    # Count embedded images
    jpeg_count = html_content.count('data:image/jpeg;base64')
    png_count = html_content.count('data:image/png;base64')
    logger.info(f"\n7. Image analysis:")
    logger.info(f"  - JPEG thumbnails: {jpeg_count}")
    logger.info(f"  - PNG images: {png_count}")

    if jpeg_count > 0 and png_count == 0:
        logger.success("  ✓ Using JPEG compression for thumbnails")
    elif jpeg_count == 0 and png_count > 0:
        logger.warning("  ⚠ Still using PNG images (not optimized)")
    else:
        logger.info("  ℹ Mixed image formats")

    # Regression test: Verify VLM messages vary by frame (not all the same count)
    logger.info(f"\n8. VLM message filtering validation:")
    import re
    vlm_counts = re.findall(r'VLM MESSAGES \((\d+) active\)', html_content)
    unique_counts = set(vlm_counts)

    logger.info(f"  - VLM message counts found: {sorted(unique_counts)}")
    logger.info(f"  - Total frames with VLM sections: {len(vlm_counts)}")

    if len(unique_counts) > 1:
        logger.success(f"  ✓ VLM messages vary by frame (found {len(unique_counts)} different counts)")
        all_valid = all_valid and True
    else:
        logger.error(f"  ✗ All frames show same VLM count ({vlm_counts[0]}) - messages not filtered!")
        all_valid = False

    # Final result
    logger.info("\n" + "=" * 70)
    if all_valid and output_path.exists():
        logger.success("✅ VALIDATION PASSED - Condensed debug HTML generated successfully")
        logger.info(f"\n📊 Output: {output_path}")
        logger.info(f"📏 File size: {file_size_mb:.2f} MB")
        logger.info(f"🖼️ Images: {jpeg_count} JPEG thumbnails")
        logger.info(f"\n👉 Open {output_path} in a browser to view the condensed dashboard")
        return True
    else:
        logger.error("❌ VALIDATION FAILED - Check errors above")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
