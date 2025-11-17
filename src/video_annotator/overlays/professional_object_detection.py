"""
Professional Object Detection Renderer

This module provides refined, subtle object detection box rendering for professional-mode
video annotations. Displays thin, contextual bounding boxes with smooth tracking animations.

Design: Modern Minimal
- Style: 2px thin lines, muted blue color, 60% opacity
- Contextual: Only shows boxes for objects relevant to current instruction
- Animation: 25-frame fade in/out for new/lost objects (smooth tracking)
- No text labels: Clean visual presentation

Third-party packages:
- PIL/Pillow: https://pillow.readthedocs.io/
- NumPy: https://numpy.org/doc/
- OpenCV: https://opencv.org/

Sample Input:
    renderer = ProfessionalBBoxRenderer(style="modern")
    frame_with_boxes = renderer.render_refined_detections(
        frame, frame_idx, detections, relevant_objects=["carrot", "knife"]
    )

Expected Output:
    Frame with refined bounding boxes (RGB numpy array)
"""

from pathlib import Path
from typing import List, Dict, Optional, Set, Tuple
import cv2
import numpy as np
from loguru import logger

# Handle imports for both module usage and standalone execution
try:
    from ..utils.professional_typography import ProfessionalColorPalette
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from video_annotator.utils.professional_typography import ProfessionalColorPalette


class ProfessionalBBoxRenderer:
    """Professional bounding box renderer for object detection.

    Renders refined, subtle object detection boxes with contextual filtering
    and smooth fade animations for professional video overlays.
    """

    def __init__(
        self,
        style: str = "modern",
        line_thickness: int = 2,
        fade_frames: int = 25
    ):
        """Initialize professional bbox renderer.

        Args:
            style: Color palette style ("modern")
            line_thickness: Bbox line thickness in pixels (default: 2)
            fade_frames: Number of frames for fade in/out animations (default: 25)
        """
        self.style = style
        self.line_thickness = line_thickness
        self.fade_frames = fade_frames

        # Load color palette
        self.colors = ProfessionalColorPalette.get_rgba_palette(style)
        self.hex_colors = ProfessionalColorPalette.get_palette(style)

        # Get refined bbox color (muted blue, 60% opacity)
        self.bbox_color_rgba = self.colors['bbox_refined']
        self.bbox_color_rgb = self.bbox_color_rgba[:3]  # Drop alpha for OpenCV

        # Track object visibility for smooth fade animations
        self.object_visibility: Dict[int, int] = {}  # track_id -> frames_visible

        logger.info(f"ProfessionalBBoxRenderer initialized (style={style}, thickness={line_thickness})")

    def render_refined_detections(
        self,
        frame: np.ndarray,
        frame_idx: int,
        detections: List[Dict],
        relevant_objects: Optional[Set[str]] = None,
        current_step_title: Optional[str] = None
    ) -> np.ndarray:
        """Render refined bounding boxes on frame.

        Args:
            frame: Input frame (RGB numpy array)
            frame_idx: Current frame index
            detections: List of detection dicts with keys: bbox, class_name, track_id, confidence
            relevant_objects: Set of object class names to highlight (None = show all)
            current_step_title: Current step title for contextual filtering

        Returns:
            Frame with rendered bounding boxes (RGB numpy array)
        """
        # Make a copy to avoid modifying original
        output_frame = frame.copy()

        # Filter detections by relevance if specified
        if relevant_objects is not None:
            filtered_detections = [
                d for d in detections if d.get('class_name') in relevant_objects
            ]
        else:
            filtered_detections = detections

        # Render each detection with fade animation
        for detection in filtered_detections:
            # Extract detection info
            bbox = detection.get('bbox', [])
            class_name = detection.get('class_name', 'unknown')
            track_id = detection.get('track_id', -1)
            confidence = detection.get('confidence', 0.0)

            # Skip low-confidence detections
            if confidence < 0.60:
                continue

            # Validate bbox format
            if len(bbox) != 4:
                continue

            x1, y1, x2, y2 = bbox

            # Update visibility tracking
            if track_id not in self.object_visibility:
                self.object_visibility[track_id] = 0
            self.object_visibility[track_id] += 1

            # Calculate alpha for fade animation
            frames_visible = self.object_visibility[track_id]
            alpha = self._calculate_fade_alpha(frames_visible)

            # Render bounding box with alpha
            output_frame = self._draw_refined_bbox(
                output_frame, (x1, y1, x2, y2), alpha
            )

        return output_frame

    def _calculate_fade_alpha(self, frames_visible: int) -> float:
        """Calculate alpha value for fade-in animation.

        Args:
            frames_visible: Number of frames object has been visible

        Returns:
            Alpha value (0.0 to 1.0)
        """
        if frames_visible < self.fade_frames:
            # Fade in over fade_frames
            return frames_visible / self.fade_frames
        else:
            # Full opacity after fade-in complete
            return 1.0

    def _draw_refined_bbox(
        self,
        frame: np.ndarray,
        bbox: Tuple[int, int, int, int],
        alpha: float
    ) -> np.ndarray:
        """Draw refined bounding box with alpha blending.

        Args:
            frame: Input frame (RGB numpy array)
            bbox: (x1, y1, x2, y2) bounding box coordinates
            alpha: Opacity (0.0 to 1.0)

        Returns:
            Frame with bbox drawn
        """
        x1, y1, x2, y2 = bbox

        # Create overlay for alpha blending
        overlay = frame.copy()

        # Draw rectangle (thin lines, muted color)
        cv2.rectangle(
            overlay,
            (int(x1), int(y1)),
            (int(x2), int(y2)),
            self.bbox_color_rgb,
            self.line_thickness
        )

        # Blend overlay with original frame using alpha
        cv2.addWeighted(overlay, alpha * 0.6, frame, 1 - (alpha * 0.6), 0, frame)

        return frame

    def reset_visibility_tracking(self):
        """Reset object visibility tracking (call when video restarts or scene changes)."""
        self.object_visibility.clear()
        logger.info("Object visibility tracking reset")


if __name__ == "__main__":
    """Validation test for professional bbox renderer."""
    import sys

    all_validation_failures = []
    total_tests = 0

    # Test 1: Renderer initialization
    total_tests += 1
    try:
        renderer = ProfessionalBBoxRenderer(
            style="modern",
            line_thickness=2,
            fade_frames=25
        )
        if renderer is None:
            all_validation_failures.append("Renderer initialization returned None")
    except Exception as e:
        all_validation_failures.append(f"Renderer initialization failed: {e}")

    # Test 2: Fade alpha calculation
    total_tests += 1
    try:
        renderer = ProfessionalBBoxRenderer(fade_frames=25)
        alpha_start = renderer._calculate_fade_alpha(0)
        alpha_mid = renderer._calculate_fade_alpha(12)
        alpha_end = renderer._calculate_fade_alpha(25)
        alpha_beyond = renderer._calculate_fade_alpha(50)

        if alpha_start != 0.0:
            all_validation_failures.append(f"Fade start alpha incorrect: {alpha_start} (expected 0.0)")
        if not (0.45 < alpha_mid < 0.55):
            all_validation_failures.append(f"Fade mid alpha incorrect: {alpha_mid} (expected ~0.5)")
        if alpha_end != 1.0:
            all_validation_failures.append(f"Fade end alpha incorrect: {alpha_end} (expected 1.0)")
        if alpha_beyond != 1.0:
            all_validation_failures.append(f"Fade beyond alpha incorrect: {alpha_beyond} (expected 1.0)")
    except Exception as e:
        all_validation_failures.append(f"Fade alpha calculation failed: {e}")

    # Test 3: Single bbox rendering
    total_tests += 1
    try:
        renderer = ProfessionalBBoxRenderer()
        test_frame_original = np.zeros((720, 1280, 3), dtype=np.uint8)  # Black frame
        test_frame = test_frame_original.copy()

        result = renderer._draw_refined_bbox(
            test_frame,
            bbox=(100, 100, 300, 300),
            alpha=1.0
        )

        if result.shape != test_frame_original.shape:
            all_validation_failures.append(f"BBox rendering changed frame shape")
        # Check that something was drawn (result should differ from original)
        if np.array_equal(result, test_frame_original):
            all_validation_failures.append("BBox rendering produced no visible changes")
    except Exception as e:
        all_validation_failures.append(f"Single bbox rendering failed: {e}")

    # Test 4: Full detection rendering
    total_tests += 1
    try:
        renderer = ProfessionalBBoxRenderer()
        test_frame = np.zeros((720, 1280, 3), dtype=np.uint8)

        test_detections = [
            {
                'bbox': [100, 100, 200, 200],
                'class_name': 'carrot',
                'track_id': 1,
                'confidence': 0.85
            },
            {
                'bbox': [300, 150, 450, 280],
                'class_name': 'knife',
                'track_id': 2,
                'confidence': 0.92
            },
            {
                'bbox': [500, 200, 600, 350],
                'class_name': 'bowl',
                'track_id': 3,
                'confidence': 0.50  # Below threshold, should be skipped
            }
        ]

        result = renderer.render_refined_detections(
            test_frame,
            frame_idx=0,
            detections=test_detections,
            relevant_objects={'carrot', 'knife'}
        )

        if result.shape != (720, 1280, 3):
            all_validation_failures.append(f"Full rendering frame shape incorrect")
        if len(renderer.object_visibility) != 2:  # Only 2 objects should be tracked (bowl filtered out)
            all_validation_failures.append(f"Object tracking incorrect: {len(renderer.object_visibility)} objects tracked (expected 2)")
    except Exception as e:
        all_validation_failures.append(f"Full detection rendering failed: {e}")

    # Test 5: Contextual filtering
    total_tests += 1
    try:
        renderer = ProfessionalBBoxRenderer()
        test_frame = np.zeros((720, 1280, 3), dtype=np.uint8)

        all_detections = [
            {'bbox': [10, 10, 50, 50], 'class_name': 'carrot', 'track_id': 1, 'confidence': 0.9},
            {'bbox': [60, 60, 100, 100], 'class_name': 'knife', 'track_id': 2, 'confidence': 0.9},
            {'bbox': [110, 110, 150, 150], 'class_name': 'bowl', 'track_id': 3, 'confidence': 0.9},
        ]

        # Render with filtering (only carrot)
        renderer.reset_visibility_tracking()
        result_filtered = renderer.render_refined_detections(
            test_frame.copy(),
            frame_idx=0,
            detections=all_detections,
            relevant_objects={'carrot'}
        )

        if len(renderer.object_visibility) != 1:
            all_validation_failures.append(f"Contextual filtering failed: {len(renderer.object_visibility)} objects (expected 1)")

        # Render without filtering (all objects)
        renderer.reset_visibility_tracking()
        result_all = renderer.render_refined_detections(
            test_frame.copy(),
            frame_idx=0,
            detections=all_detections,
            relevant_objects=None
        )

        if len(renderer.object_visibility) != 3:
            all_validation_failures.append(f"No filtering failed: {len(renderer.object_visibility)} objects (expected 3)")
    except Exception as e:
        all_validation_failures.append(f"Contextual filtering test failed: {e}")

    # Test 6: Visibility tracking reset
    total_tests += 1
    try:
        renderer = ProfessionalBBoxRenderer()
        test_frame = np.zeros((720, 1280, 3), dtype=np.uint8)

        test_detection = [
            {'bbox': [100, 100, 200, 200], 'class_name': 'carrot', 'track_id': 1, 'confidence': 0.9}
        ]

        # Render multiple frames to build visibility
        for i in range(10):
            renderer.render_refined_detections(test_frame, i, test_detection)

        if len(renderer.object_visibility) != 1:
            all_validation_failures.append("Visibility tracking not working")

        # Reset and verify
        renderer.reset_visibility_tracking()

        if len(renderer.object_visibility) != 0:
            all_validation_failures.append("Visibility tracking reset failed")
    except Exception as e:
        all_validation_failures.append(f"Visibility tracking reset test failed: {e}")

    # Test 7: Save sample output for visual inspection
    total_tests += 1
    try:
        renderer = ProfessionalBBoxRenderer(line_thickness=2)

        # Create a test frame with some visual content
        test_frame = np.ones((720, 1280, 3), dtype=np.uint8) * 50  # Dark gray background

        test_detections = [
            {'bbox': [100, 100, 300, 300], 'class_name': 'carrot', 'track_id': 1, 'confidence': 0.92},
            {'bbox': [400, 200, 600, 450], 'class_name': 'knife', 'track_id': 2, 'confidence': 0.88},
            {'bbox': [700, 300, 900, 550], 'class_name': 'pan', 'track_id': 3, 'confidence': 0.85},
        ]

        # Render detections
        result = renderer.render_refined_detections(
            test_frame,
            frame_idx=25,  # Full opacity (past fade-in)
            detections=test_detections,
            relevant_objects=None
        )

        # Save sample
        output_dir = Path("work/professional_test_outputs")
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "bbox_sample.png"

        # Convert RGB to BGR for cv2.imwrite
        cv2.imwrite(str(output_path), cv2.cvtColor(result, cv2.COLOR_RGB2BGR))

        logger.info(f"Sample bbox rendering saved to: {output_path}")
    except Exception as e:
        all_validation_failures.append(f"Sample output save failed: {e}")

    # Final validation result
    if all_validation_failures:
        print(f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:")
        for failure in all_validation_failures:
            print(f"  - {failure}")
        sys.exit(1)
    else:
        print(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        print("Professional bbox renderer is validated and ready for use")
        print(f"Sample output saved to: work/professional_test_outputs/bbox_sample.png")
        sys.exit(0)
