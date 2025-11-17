"""
Debug Visualization Module

Provides comprehensive visual debugging output for the annotation pipeline including:
- Annotated video with all detections, bboxes, confidence scores
- Gemini analysis visualization showing decisions and confidence
- HTML report with interactive timeline and statistics
- Frame-by-frame detection dumps

Usage:
    from video_annotator.utils.debug_viz import DebugVisualizer

    debug_viz = DebugVisualizer(output_dir=Path("work/debug"))
    debug_viz.create_debug_video(video_path, detections_path)
    debug_viz.generate_html_report(analysis_data)
"""

from pathlib import Path
from typing import Dict, List, Any, Optional
import json
import cv2
import numpy as np
from loguru import logger
from datetime import datetime
import subprocess

from video_annotator.overlays.debug_captions import DebugCaptionRenderer


class DebugVisualizer:
    """Generate comprehensive debug visualizations for the annotation pipeline."""

    # Confidence thresholds for issue detection and display
    CRITICAL_CONFIDENCE_THRESHOLD = 0.4
    WARNING_CONFIDENCE_THRESHOLD = 0.6
    HIGH_CONFIDENCE_THRESHOLD = 0.8

    # Thumbnail image settings for HTML dashboard
    THUMBNAIL_WIDTH = 200
    THUMBNAIL_HEIGHT = 150
    JPEG_QUALITY = 70

    # Grid layout configuration
    GRID_COLUMNS = 3  # 3-column grid for dashboard

    # Display limits
    MAX_OBJECTS_IN_SUMMARY = 4  # Max objects to show in condensed view
    MAX_OBJECTS_IN_LIST = 5  # Max objects to show in lists before "+N more"
    MAX_VLM_SIDEBAR_ITEMS = 12  # Max VLM messages in sidebar

    def __init__(self, output_dir: Path):
        """
        Initialize debug visualizer.

        Args:
            output_dir: Directory to save debug outputs
        """
        self.output_dir = Path(output_dir) / "debug"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # Color palette for visualizations
        self.colors = {
            'detection': (0, 255, 0),      # Green for detections
            'tracking': (255, 165, 0),     # Orange for tracked objects
            'lost_track': (0, 0, 255),     # Red for lost tracks
            'text_bg': (0, 0, 0),          # Black background for text
            'confidence_high': (0, 255, 0),  # Green for high confidence
            'confidence_med': (255, 165, 0),  # Orange for medium confidence
            'confidence_low': (255, 0, 0),    # Red for low confidence
        }

        logger.info(f"Debug visualizer initialized: {self.output_dir}")

    def visualize_detections_frame(
        self,
        frame: np.ndarray,
        detections: List[Dict[str, Any]],
        frame_id: int,
        show_tracking: bool = True,
        show_confidence: bool = True
    ) -> np.ndarray:
        """
        Draw all detections on a single frame with comprehensive annotations.

        Args:
            frame: Input frame (BGR)
            detections: List of detection dicts with bbox, class, confidence, etc.
            frame_id: Frame number
            show_tracking: Show tracking info (object IDs)
            show_confidence: Show confidence scores

        Returns:
            Annotated frame
        """
        debug_frame = frame.copy()

        # Draw frame number
        cv2.putText(
            debug_frame,
            f"Frame: {frame_id}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.0,
            (255, 255, 255),
            2
        )

        # Draw detection count
        cv2.putText(
            debug_frame,
            f"Detections: {len(detections)}",
            (10, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 255),
            2
        )

        # Draw each detection
        for det in detections:
            bbox = det.get('bbox', det.get('smoothed_bbox', [0, 0, 0, 0]))
            x1, y1, x2, y2 = map(int, bbox)

            # Choose color based on tracking status
            if det.get('tracked', False):
                color = self.colors['tracking']
            else:
                color = self.colors['detection']

            # Draw bounding box
            thickness = 3 if det.get('tracked', False) else 2
            cv2.rectangle(debug_frame, (x1, y1), (x2, y2), color, thickness)

            # Build label text
            label_parts = []

            # Class name
            class_name = det.get('class_name', 'unknown')
            label_parts.append(class_name)

            # Object ID (if tracking)
            if show_tracking and 'object_id' in det:
                obj_id = det['object_id']
                label_parts.append(f"ID:{obj_id}")

            # Confidence score
            if show_confidence and 'confidence' in det:
                conf = det['confidence']
                label_parts.append(f"{conf:.2f}")

                # Color code by confidence
                if conf > 0.8:
                    text_color = self.colors['confidence_high']
                elif conf > 0.5:
                    text_color = self.colors['confidence_med']
                else:
                    text_color = self.colors['confidence_low']
            else:
                text_color = (255, 255, 255)

            # Tracking confidence
            if show_tracking and 'tracking_confidence' in det:
                track_conf = det['tracking_confidence']
                label_parts.append(f"T:{track_conf:.2f}")

            label = " | ".join(label_parts)

            # Draw label with background
            label_size, _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            label_w, label_h = label_size

            # Label background
            cv2.rectangle(
                debug_frame,
                (x1, y1 - label_h - 10),
                (x1 + label_w + 10, y1),
                self.colors['text_bg'],
                -1
            )

            # Label text
            cv2.putText(
                debug_frame,
                label,
                (x1 + 5, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                text_color,
                2
            )

            # Draw centroid
            if 'centroid' in det:
                cx, cy = map(int, det['centroid'])
                cv2.circle(debug_frame, (cx, cy), 5, color, -1)

            # Draw velocity vector (if available)
            if 'velocity' in det and det['velocity']:
                vx, vy = det['velocity']
                cx, cy = map(int, det.get('centroid', [(x1+x2)/2, (y1+y2)/2]))
                end_x = int(cx + vx * 10)  # Scale velocity for visibility
                end_y = int(cy + vy * 10)
                cv2.arrowedLine(
                    debug_frame,
                    (cx, cy),
                    (end_x, end_y),
                    (255, 255, 0),
                    2
                )

        return debug_frame

    def create_debug_video(
        self,
        video_path: str,
        detections_path: str,
        output_name: str = "debug_detections.mp4"
    ) -> Path:
        """
        Create debug video showing all detections with annotations.

        Args:
            video_path: Path to original video
            detections_path: Path to detections JSON
            output_name: Output video filename

        Returns:
            Path to generated debug video
        """
        logger.info(f"Creating debug video from {video_path}")

        # Load detections
        with open(detections_path, 'r') as f:
            detection_data = json.load(f)

        detections = detection_data['detections']

        # Open video
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # Output path
        output_path = self.output_dir / output_name

        # Create video writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))

        logger.info(f"Processing {total_frames} frames...")

        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Find detections for this frame
            frame_dets = []
            for det_frame in detections:
                if det_frame['frame_id'] == frame_idx:
                    frame_dets = det_frame['objects']
                    break

            # Annotate frame
            debug_frame = self.visualize_detections_frame(
                frame,
                frame_dets,
                frame_idx,
                show_tracking=True,
                show_confidence=True
            )

            # Write frame
            out.write(debug_frame)

            frame_idx += 1

            if frame_idx % 100 == 0:
                logger.debug(f"Processed {frame_idx}/{total_frames} frames")

        cap.release()
        out.release()

        logger.success(f"Debug video created: {output_path}")
        return output_path

    def create_comprehensive_debug_video(
        self,
        video_path: str,
        detections_path: str,
        annotations_path: str,
        overlay_manifest_path: str,
        scenes_path: str,
        output_name: str = "comprehensive_debug.mp4"
    ) -> Path:
        """
        Create comprehensive debug video with VLM decisions, overlays, and metrics.

        This creates a single video showing:
        - Object detections with bboxes and tracking
        - Rendered overlays (arrows, callouts, warnings, progress bars)
        - VLM/Gemini decisions (current step, confidence, keyframe indicators)
        - Active overlays list
        - Scene boundaries
        - Technical metrics (detection counts, tracking stats, frame info)

        Args:
            video_path: Path to original video
            detections_path: Path to detections JSON
            annotations_path: Path to annotations JSON
            overlay_manifest_path: Path to overlay manifest JSON
            scenes_path: Path to scenes JSON
            output_name: Output video filename

        Returns:
            Path to generated comprehensive debug video
        """
        logger.info(f"Creating comprehensive debug video from {video_path}")

        # Load all data
        logger.info("Loading pipeline data...")
        with open(detections_path, 'r') as f:
            detection_data = json.load(f)
        with open(annotations_path, 'r') as f:
            annotation_data = json.load(f)
        with open(overlay_manifest_path, 'r') as f:
            overlay_manifest = json.load(f)
        with open(scenes_path, 'r') as f:
            scenes_data = json.load(f)

        detections = detection_data['detections']
        annotations = annotation_data['annotations']
        scenes = scenes_data['scenes']
        overlay_tracks = overlay_manifest.get('overlay_tracks', {})

        # Build frame-to-step mapping
        frame_to_step = {}
        frame_to_overlays = {}
        keyframe_set = set()

        for annotation in annotations:
            start_frame = annotation['start_frame']
            end_frame = annotation['end_frame']
            step_id = annotation['step_id']
            step_title = annotation['title']

            for frame_num in range(start_frame, end_frame + 1):
                frame_to_step[frame_num] = {
                    'step_id': step_id,
                    'title': step_title,
                    'confidence': annotation.get('confidence', 0.9)
                }

            # Track active overlays per frame
            for overlay in annotation.get('overlays', []):
                ovr_start = overlay.get('start_frame', start_frame)
                ovr_end = overlay.get('end_frame', end_frame)
                ovr_type = overlay.get('type', 'unknown')
                ovr_id = overlay.get('overlay_id', 'unknown')

                for frame_num in range(ovr_start, ovr_end + 1):
                    if frame_num not in frame_to_overlays:
                        frame_to_overlays[frame_num] = []
                    frame_to_overlays[frame_num].append({
                        'type': ovr_type,
                        'id': ovr_id
                    })

        # Track top-level predictive overlays (NEXTGEN feature)
        predictive_overlays = annotation_data.get('predictive_overlays', [])
        logger.info(f"Found {len(predictive_overlays)} predictive overlays to track")

        for overlay in predictive_overlays:
            ovr_type = overlay.get('type', 'unknown')
            ovr_id = overlay.get('overlay_id', f"predictive_{ovr_type}")

            # Get timing - predictive overlays use trigger_frame
            if 'trigger_frame' in overlay:
                ovr_start = overlay['trigger_frame']

                # Calculate duration
                if 'duration_frames' in overlay:
                    ovr_end = ovr_start + overlay['duration_frames']
                elif overlay.get('duration') == 'phase_based':
                    # Phase-based: ~3 seconds (90 frames at 30fps)
                    ovr_end = ovr_start + 90
                else:
                    # Default: 2 seconds (60 frames at 30fps)
                    ovr_end = ovr_start + 60
            elif 'start_frame' in overlay and 'end_frame' in overlay:
                # Fallback to start/end if already converted
                ovr_start = overlay['start_frame']
                ovr_end = overlay['end_frame']
            else:
                logger.warning(f"Predictive overlay {ovr_id} has no timing info - skipping")
                continue

            # Track across frames
            for frame_num in range(ovr_start, ovr_end + 1):
                if frame_num not in frame_to_overlays:
                    frame_to_overlays[frame_num] = []
                frame_to_overlays[frame_num].append({
                    'type': ovr_type,
                    'id': ovr_id,
                    'predictive': True  # Mark as predictive for special rendering
                })

        # Get keyframe indices if available
        if 'debug_data' in annotation_data:
            keyframe_indices = annotation_data['debug_data'].get('keyframe_indices', [])
            keyframe_set = set(keyframe_indices)

        # Open video
        cap = cv2.VideoCapture(video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # Initialize caption renderer for VLM overlays
        caption_renderer = DebugCaptionRenderer(frame_width=width, frame_height=height)
        logger.info("Caption renderer initialized for VLM overlay display")

        # Calculate output dimensions with panels
        panel_height = 80
        output_width = width
        output_height = height + (panel_height * 2)  # Top and bottom panels

        # Output path
        output_path = self.output_dir / output_name

        # Create video writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(str(output_path), fourcc, fps, (output_width, output_height))

        logger.info(f"Processing {total_frames} frames with comprehensive annotations...")

        # Build scene boundaries map
        scene_boundaries = set()
        for scene in scenes:
            scene_boundaries.add(scene['start_frame'])

        # Populate captions from all overlays
        logger.info("Populating captions from VLM overlays...")
        caption_count = 0

        # Add captions from step annotations
        for annotation in annotations:
            for overlay in annotation.get('overlays', []):
                message = self._extract_overlay_message(overlay)
                if message:
                    ovr_start = overlay.get('start_frame', annotation['start_frame'])
                    ovr_end = overlay.get('end_frame', annotation['end_frame'])
                    duration = ovr_end - ovr_start
                    ovr_type = overlay.get('type', 'unknown')
                    confidence = overlay.get('confidence', annotation.get('confidence'))

                    caption_renderer.add_caption(
                        message=message,
                        caption_type=ovr_type,
                        frame_idx=ovr_start,
                        duration_frames=duration,
                        confidence=confidence,
                        metadata=f"Frames {ovr_start}-{ovr_end}"
                    )
                    caption_count += 1

        # Add captions from predictive overlays (NEXTGEN)
        for overlay in predictive_overlays:
            message = self._extract_overlay_message(overlay)
            if message:
                ovr_start = overlay.get('trigger_frame')
                if ovr_start is None:
                    continue

                # Calculate duration
                if 'duration_frames' in overlay:
                    duration = overlay['duration_frames']
                elif overlay.get('duration') == 'phase_based':
                    duration = 90  # ~3 seconds at 30fps
                else:
                    duration = 60  # Default 2 seconds

                ovr_type = overlay.get('type', 'unknown')
                confidence = overlay.get('confidence')
                ovr_end = ovr_start + duration

                caption_renderer.add_caption(
                    message=message,
                    caption_type=ovr_type,
                    frame_idx=ovr_start,
                    duration_frames=duration,
                    confidence=confidence,
                    metadata=f"Frames {ovr_start}-{ovr_end}"
                )
                caption_count += 1

        logger.info(f"Added {caption_count} captions from VLM overlays")

        # Process frames
        frame_idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            # Create canvas with panels
            canvas = np.zeros((output_height, output_width, 3), dtype=np.uint8)

            # Find detections for this frame
            frame_dets = []
            for det_frame in detections:
                if det_frame['frame_id'] == frame_idx:
                    frame_dets = det_frame['objects']
                    break

            # Annotate frame with detections
            debug_frame = self.visualize_detections_frame(
                frame,
                frame_dets,
                frame_idx,
                show_tracking=True,
                show_confidence=True
            )

            # Skip large overlays in debug mode - replaced by VLM banners
            # The large WARNING boxes, Pro Tips, and hints are now shown as
            # unified color-coded banners at the bottom (see caption_renderer below)
            # debug_frame = self._composite_overlays(
            #     debug_frame,
            #     frame_idx,
            #     overlay_tracks,
            #     Path(overlay_manifest_path).parent
            # )

            # Draw scene boundary if at boundary
            if frame_idx in scene_boundaries:
                debug_frame = self._draw_scene_boundary(debug_frame, frame_idx, scenes)

            # Render VLM coaching captions (overlaid on bottom of video)
            debug_frame = caption_renderer.render_frame(debug_frame, frame_idx)

            # Place main video in canvas
            canvas[panel_height:panel_height + height, 0:width] = debug_frame

            # Render top panel (VLM decisions)
            top_panel = self._render_vlm_panel(
                width,
                panel_height,
                frame_idx,
                frame_to_step.get(frame_idx),
                frame_to_overlays.get(frame_idx, []),
                frame_idx in keyframe_set
            )
            canvas[0:panel_height, 0:width] = top_panel

            # Render bottom panel (metrics)
            bottom_panel = self._render_metrics_panel(
                width,
                panel_height,
                frame_idx,
                total_frames,
                len(frame_dets),
                detection_data.get('tracking_summary', {}),
                scenes_data
            )
            canvas[panel_height + height:output_height, 0:width] = bottom_panel

            # Write frame
            out.write(canvas)

            frame_idx += 1

            if frame_idx % 100 == 0:
                logger.debug(f"Processed {frame_idx}/{total_frames} frames")

        cap.release()
        out.release()

        logger.success(f"Comprehensive debug video created: {output_path}")
        logger.info(f"  Resolution: {output_width}x{output_height}")
        logger.info(f"  Features: Detections + Overlays + VLM + Metrics + Scene Boundaries")
        return output_path

    def _composite_overlays(
        self,
        frame: np.ndarray,
        frame_idx: int,
        overlay_tracks: Dict[str, Any],
        overlays_dir: Path
    ) -> np.ndarray:
        """
        Composite overlay PNG frames onto the debug frame.

        Args:
            frame: Base frame
            frame_idx: Current frame number
            overlay_tracks: Overlay manifest tracks
            overlays_dir: Directory containing overlay PNG sequences

        Returns:
            Frame with overlays composited
        """
        result = frame.copy()

        for track_id, track_info in overlay_tracks.items():
            # Get frame range and files list from manifest
            start_frame = track_info.get('start_frame', 0)
            end_frame = track_info.get('end_frame', 0)
            files = track_info.get('files', [])

            # Check if current frame is within this overlay's range
            if start_frame <= frame_idx <= end_frame and files:
                # Calculate index into files list
                file_index = frame_idx - start_frame

                # Bounds check
                if 0 <= file_index < len(files):
                    # Get file path from manifest (already contains full path)
                    overlay_file_path = files[file_index]

                    # Convert to Path and check if it exists
                    overlay_path = Path(overlay_file_path)

                    if overlay_path.exists():
                        # Load overlay with alpha channel
                        overlay_img = cv2.imread(str(overlay_path), cv2.IMREAD_UNCHANGED)

                        if overlay_img is not None and len(overlay_img.shape) == 3 and overlay_img.shape[2] == 4:
                            # Resize if needed
                            if overlay_img.shape[:2] != frame.shape[:2]:
                                overlay_img = cv2.resize(overlay_img, (frame.shape[1], frame.shape[0]))

                            # Extract alpha channel
                            overlay_rgb = overlay_img[:, :, :3]
                            alpha = overlay_img[:, :, 3] / 255.0

                            # Alpha blend
                            for c in range(3):
                                result[:, :, c] = (alpha * overlay_rgb[:, :, c] +
                                                 (1 - alpha) * result[:, :, c])

        return result

    def _draw_scene_boundary(
        self,
        frame: np.ndarray,
        frame_idx: int,
        scenes: List[Dict[str, Any]]
    ) -> np.ndarray:
        """
        Draw visual indicator for scene boundary.

        Args:
            frame: Input frame
            frame_idx: Current frame number
            scenes: List of scene dictionaries

        Returns:
            Frame with scene boundary indicator
        """
        result = frame.copy()

        # Find the scene this frame starts
        for scene in scenes:
            if scene['start_frame'] == frame_idx:
                scene_id = scene['scene_id']
                motion_score = scene.get('motion_score', 0.0)

                # Draw vertical line on left side
                cv2.line(result, (5, 0), (5, frame.shape[0]), (0, 255, 255), 10)

                # Draw scene info
                scene_text = f"SCENE {scene_id}"
                cv2.putText(
                    result,
                    scene_text,
                    (20, 50),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1.5,
                    (0, 255, 255),
                    3
                )

                motion_text = f"Motion: {motion_score:.2f}"
                cv2.putText(
                    result,
                    motion_text,
                    (20, 90),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 255),
                    2
                )

                break

        return result

    def _render_vlm_panel(
        self,
        width: int,
        height: int,
        frame_idx: int,
        step_info: Optional[Dict[str, Any]],
        active_overlays: List[Dict[str, str]],
        is_keyframe: bool
    ) -> np.ndarray:
        """
        Render VLM decisions panel showing Gemini's understanding.

        Args:
            width: Panel width
            height: Panel height
            frame_idx: Current frame number
            step_info: Step mapping info (step_id, title, confidence)
            active_overlays: List of active overlays at this frame
            is_keyframe: Whether this frame was sent to Gemini

        Returns:
            Panel image
        """
        panel = np.zeros((height, width, 3), dtype=np.uint8)
        panel.fill(30)  # Dark gray background

        # Title
        cv2.putText(
            panel,
            "VLM DECISIONS",
            (10, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (100, 200, 255),
            2
        )

        if step_info:
            step_id = step_info['step_id']
            title = step_info['title']
            conf = step_info.get('confidence', 0.0)

            # Confidence color
            if conf > 0.8:
                conf_color = (0, 255, 0)
            elif conf > 0.6:
                conf_color = (0, 165, 255)
            else:
                conf_color = (0, 0, 255)

            # Step info
            step_text = f"Step {step_id}: {title[:35]}"
            cv2.putText(
                panel,
                step_text,
                (10, 55),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )

            # Confidence
            conf_text = f"Conf: {conf:.2f}"
            cv2.putText(
                panel,
                conf_text,
                (width - 150, 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                conf_color,
                2
            )

        # Keyframe indicator
        if is_keyframe:
            cv2.rectangle(panel, (width - 180, 35), (width - 10, 65), (255, 215, 0), 2)
            cv2.putText(
                panel,
                "KEYFRAME",
                (width - 170, 55),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 215, 0),
                2
            )

        # Active overlays
        if active_overlays:
            overlay_text = f"Overlays: {len(active_overlays)}"
            cv2.putText(
                panel,
                overlay_text,
                (width // 2 - 100, 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (150, 255, 150),
                1
            )

            # Highlight technique coaching if active
            tech_highlights = [o for o in active_overlays if o['type'] == 'technique_highlight']
            if tech_highlights:
                cv2.putText(
                    panel,
                    f"🎓 Technique Coaching: {len(tech_highlights)} active",
                    (width // 2 - 100, 45),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    (100, 255, 100),  # Bright green for coaching
                    2
                )

            # List overlay types
            overlay_types = [o['type'] for o in active_overlays[:5]]
            types_text = ", ".join(overlay_types)
            cv2.putText(
                panel,
                types_text[:50],
                (width // 2 - 100, 65),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (150, 255, 150),
                1
            )

        return panel

    def _render_metrics_panel(
        self,
        width: int,
        height: int,
        frame_idx: int,
        total_frames: int,
        detection_count: int,
        tracking_summary: Dict[str, Any],
        scenes_data: Dict[str, Any]
    ) -> np.ndarray:
        """
        Render metrics panel with technical statistics.

        Args:
            width: Panel width
            height: Panel height
            frame_idx: Current frame number
            total_frames: Total frames in video
            detection_count: Detections in current frame
            tracking_summary: Tracking statistics
            scenes_data: Scene analysis data

        Returns:
            Panel image
        """
        panel = np.zeros((height, width, 3), dtype=np.uint8)
        panel.fill(30)  # Dark gray background

        # Frame progress
        progress_pct = (frame_idx / max(1, total_frames - 1)) * 100
        frame_text = f"Frame: {frame_idx}/{total_frames} ({progress_pct:.1f}%)"
        cv2.putText(
            panel,
            frame_text,
            (10, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
        )

        # Detection count
        det_text = f"Detections: {detection_count}"
        cv2.putText(
            panel,
            det_text,
            (10, 55),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 0),
            2
        )

        # Tracking stats
        total_objects = tracking_summary.get('total_unique_objects', 0)
        avg_conf = tracking_summary.get('average_tracking_confidence', 0.0)
        lost_tracks = tracking_summary.get('lost_tracks', 0)

        track_text = f"Tracked: {total_objects} | Avg Conf: {avg_conf:.2f}"
        cv2.putText(
            panel,
            track_text,
            (width // 2 - 50, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 165, 0),
            1
        )

        lost_text = f"Lost Tracks: {lost_tracks}"
        cv2.putText(
            panel,
            lost_text,
            (width // 2 - 50, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 100, 100),
            1
        )

        # Scene info
        total_scenes = scenes_data.get('total_scenes', 0)
        fps = scenes_data.get('fps', 0.0)
        scene_text = f"Scenes: {total_scenes} | FPS: {fps:.1f}"
        cv2.putText(
            panel,
            scene_text,
            (width - 280, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (200, 200, 255),
            1
        )

        # Timestamp
        timestamp = frame_idx / max(1, fps)
        time_text = f"Time: {timestamp:.2f}s"
        cv2.putText(
            panel,
            time_text,
            (width - 280, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (200, 200, 255),
            1
        )

        return panel

    def _extract_overlay_message(self, overlay: Dict[str, Any]) -> Optional[str]:
        """
        Extract message text from overlay data.

        Different overlay types store their message content in different fields.
        This helper extracts the appropriate text for caption display.

        Args:
            overlay: Overlay dictionary from annotations

        Returns:
            Message text or None if no message found
        """
        overlay_type = overlay.get('type', 'unknown')

        # Priority order for message extraction
        if overlay_type == 'technique_highlight':
            # Technique highlights have rich structure
            instruction = overlay.get('instruction')
            if instruction:
                # Add benefit context if available
                benefit = overlay.get('practical_benefit')
                if benefit:
                    return f"{instruction} → {benefit}"
                return instruction

        # Standard message field (used by most overlays)
        if 'message' in overlay:
            return overlay['message']

        # Text field (alternative naming)
        if 'text' in overlay:
            return overlay['text']

        # Description fallback
        if 'description' in overlay:
            return overlay['description']

        # Content fallback
        if 'content' in overlay:
            return overlay['content']

        # Title fallback (for step-based overlays)
        if 'title' in overlay:
            return overlay['title']

        # Label fallback
        if 'label' in overlay:
            return overlay['label']

        return None

    def visualize_gemini_analysis(
        self,
        keyframes: List[np.ndarray],
        frame_indices: List[int],
        analysis: Dict[str, Any],
        output_name: str = "gemini_analysis_viz.jpg"
    ) -> Path:
        """
        Create visualization showing Gemini's understanding and decisions.

        Args:
            keyframes: List of keyframe images
            frame_indices: Frame indices for each keyframe
            analysis: Gemini's analysis output
            output_name: Output filename

        Returns:
            Path to visualization image
        """
        logger.info("Creating Gemini analysis visualization...")

        # Determine grid layout
        n_frames = min(len(keyframes), 12)  # Limit to 12 frames
        grid_cols = 4
        grid_rows = (n_frames + grid_cols - 1) // grid_cols

        # Resize keyframes
        thumb_w, thumb_h = 320, 180

        # Create canvas
        canvas_w = grid_cols * thumb_w
        canvas_h = grid_rows * thumb_h + 300  # Extra space for analysis text
        canvas = np.zeros((canvas_h, canvas_w, 3), dtype=np.uint8)
        canvas.fill(20)  # Dark background

        # Draw keyframes
        for i in range(n_frames):
            row = i // grid_cols
            col = i % grid_cols

            frame = keyframes[i]
            frame_resized = cv2.resize(frame, (thumb_w, thumb_h))

            x = col * thumb_w
            y = row * thumb_h

            canvas[y:y+thumb_h, x:x+thumb_w] = frame_resized

            # Draw frame number
            cv2.putText(
                canvas,
                f"Frame {frame_indices[i]}",
                (x + 10, y + 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )

        # Draw analysis summary
        text_y = grid_rows * thumb_h + 40

        # Title
        cv2.putText(
            canvas,
            "GEMINI 2.0 FLASH ANALYSIS",
            (20, text_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.0,
            (255, 255, 255),
            2
        )

        text_y += 50

        # Step mappings
        if 'step_mappings' in analysis:
            cv2.putText(
                canvas,
                f"Steps Detected: {len(analysis['step_mappings'])}",
                (20, text_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )
            text_y += 40

            for step_mapping in analysis['step_mappings'][:3]:  # Show first 3
                step_id = step_mapping.get('step_id', '?')
                start_f = step_mapping.get('start_frame', 0)
                end_f = step_mapping.get('end_frame', 0)
                conf = step_mapping.get('confidence', 0.0)

                # Color by confidence
                if conf > 0.8:
                    color = (0, 255, 0)
                elif conf > 0.5:
                    color = (0, 165, 255)
                else:
                    color = (0, 0, 255)

                text = f"  Step {step_id}: frames {start_f}-{end_f} (conf: {conf:.2f})"
                cv2.putText(
                    canvas,
                    text,
                    (40, text_y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    color,
                    2
                )
                text_y += 35

        # Object mappings count
        if 'object_mappings' in analysis:
            cv2.putText(
                canvas,
                f"Objects Mapped: {len(analysis['object_mappings'])}",
                (20, text_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 255),
                2
            )

        # Save visualization
        output_path = self.output_dir / output_name
        cv2.imwrite(str(output_path), canvas)

        logger.success(f"Gemini visualization created: {output_path}")
        return output_path

    def generate_html_report(
        self,
        video_path: str,
        scenes_data: Dict[str, Any],
        detections_data: Dict[str, Any],
        annotations_data: Dict[str, Any],
        gemini_raw_response: Optional[Any] = None,
        output_name: str = "debug_report.html"
    ) -> Path:
        """
        Generate comprehensive HTML debug report.

        Args:
            video_path: Path to original video
            scenes_data: Stage 1 output
            detections_data: Stage 2 output
            annotations_data: Stage 3 output
            gemini_raw_response: Raw Gemini API response (dict or str, optional)
            output_name: Output HTML filename

        Returns:
            Path to HTML report
        """
        logger.info("Generating HTML debug report...")

        output_path = self.output_dir / output_name

        # Extract and clean user_intent if present
        user_intent = annotations_data.get('user_intent')
        if user_intent:
            # Remove surrounding quotes and unescape internal quotes
            user_intent = user_intent.strip('"').replace('\\"', '"')

        # Build HTML
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Video Annotation Debug Report</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 0;
            padding: 20px;
            background: #1e1e1e;
            color: #e0e0e0;
        }}
        .container {{
            max-width: 1400px;
            margin: 0 auto;
        }}
        h1 {{
            color: #4CAF50;
            border-bottom: 3px solid #4CAF50;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #FF9800;
            margin-top: 40px;
        }}
        .section {{
            background: #2d2d2d;
            padding: 20px;
            margin: 20px 0;
            border-radius: 8px;
            border-left: 4px solid #4CAF50;
        }}
        .stat {{
            display: inline-block;
            background: #3d3d3d;
            padding: 15px 25px;
            margin: 10px;
            border-radius: 6px;
            min-width: 200px;
        }}
        .stat-label {{
            color: #888;
            font-size: 0.9em;
            text-transform: uppercase;
        }}
        .stat-value {{
            color: #4CAF50;
            font-size: 2em;
            font-weight: bold;
        }}
        .confidence {{
            padding: 3px 8px;
            border-radius: 4px;
            font-weight: bold;
        }}
        .conf-high {{ background: #4CAF50; color: white; }}
        .conf-med {{ background: #FF9800; color: white; }}
        .conf-low {{ background: #f44336; color: white; }}
        pre {{
            background: #1a1a1a;
            padding: 15px;
            border-radius: 6px;
            overflow-x: auto;
            font-size: 0.9em;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #444;
        }}
        th {{
            background: #3d3d3d;
            color: #4CAF50;
        }}
        .timeline {{
            position: relative;
            margin: 40px 0;
            padding: 20px 0;
        }}
        .timeline-item {{
            padding: 15px;
            margin: 10px 0;
            background: #3d3d3d;
            border-left: 4px solid #4CAF50;
            border-radius: 4px;
        }}
        .metadata {{
            color: #888;
            font-size: 0.85em;
            margin-top: 20px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🔍 Video Annotation Pipeline Debug Report</h1>
        <p class="metadata">Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        <p class="metadata">Video: {Path(video_path).name}</p>
        {f'''
        <div class="section" style="background: #2d4a2d; border-left: 4px solid #ffd700;">
            <h2 style="color: #ffd700;">🎯 User Goal (Goal-Aware Mode Active)</h2>
            <p style="font-size: 1.1em; font-weight: 500; color: #f0f0f0;">"{user_intent}"</p>
            <p style="font-size: 0.9em; color: #bbb; margin-top: 10px;">All annotations and overlays have been tailored to help achieve this specific outcome.</p>
        </div>
        ''' if user_intent else ''}

        <div class="section">
            <h2>📊 Pipeline Statistics</h2>
            <div class="stat">
                <div class="stat-label">Total Frames</div>
                <div class="stat-value">{detections_data.get('total_frames', 0)}</div>
            </div>
            <div class="stat">
                <div class="stat-label">Scenes Detected</div>
                <div class="stat-value">{scenes_data.get('total_scenes', 0)}</div>
            </div>
            <div class="stat">
                <div class="stat-label">Objects Tracked</div>
                <div class="stat-value">{detections_data.get('tracking_summary', {}).get('total_unique_objects', 0)}</div>
            </div>
            <div class="stat">
                <div class="stat-label">Steps Annotated</div>
                <div class="stat-value">{annotations_data.get('total_steps', 0)}</div>
            </div>
        </div>

        <div class="section">
            <h2>🎬 Scene Analysis (Stage 1)</h2>
            <table>
                <tr>
                    <th>Scene ID</th>
                    <th>Start Frame</th>
                    <th>End Frame</th>
                    <th>Duration (s)</th>
                    <th>Motion Score</th>
                </tr>
"""

        for scene in scenes_data.get('scenes', [])[:10]:  # First 10 scenes
            duration = scene['end_time'] - scene['start_time']
            motion = scene.get('motion_score', 0.0)
            html += f"""
                <tr>
                    <td>{scene['scene_id']}</td>
                    <td>{scene['start_frame']}</td>
                    <td>{scene['end_frame']}</td>
                    <td>{duration:.2f}</td>
                    <td>{motion:.2f}</td>
                </tr>
"""

        html += """
            </table>
        </div>

        <div class="section">
            <h2>🎯 Object Detection Summary (Stage 2)</h2>
"""

        tracking_summary = detections_data.get('tracking_summary', {})
        avg_conf = tracking_summary.get('average_tracking_confidence', 0.0)
        lost_tracks = tracking_summary.get('lost_tracks', 0)

        html += f"""
            <p><strong>Average Tracking Confidence:</strong> <span class="confidence conf-high">{avg_conf:.2%}</span></p>
            <p><strong>Lost Tracks:</strong> {lost_tracks}</p>
            <p><strong>Detection Model:</strong> {detections_data.get('model', 'unknown')}</p>
"""

        # Sample detections from first frame
        if detections_data.get('detections'):
            first_frame = detections_data['detections'][0]
            html += f"""
            <h3>Sample Frame (Frame {first_frame['frame_id']})</h3>
            <table>
                <tr>
                    <th>Object ID</th>
                    <th>Class</th>
                    <th>Confidence</th>
                    <th>Tracked</th>
                    <th>BBox</th>
                </tr>
"""
            for obj in first_frame.get('objects', [])[:10]:
                conf = obj.get('confidence', 0.0)
                conf_class = 'conf-high' if conf > 0.8 else 'conf-med' if conf > 0.5 else 'conf-low'
                tracked = '✓' if obj.get('tracked', False) else '✗'
                bbox = obj.get('bbox', [0,0,0,0])
                bbox_str = f"[{bbox[0]:.0f}, {bbox[1]:.0f}, {bbox[2]:.0f}, {bbox[3]:.0f}]"

                html += f"""
                <tr>
                    <td>{obj.get('object_id', 'N/A')}</td>
                    <td>{obj.get('class_name', 'unknown')}</td>
                    <td><span class="confidence {conf_class}">{conf:.2f}</span></td>
                    <td>{tracked}</td>
                    <td><small>{bbox_str}</small></td>
                </tr>
"""

            html += """
            </table>
"""

        html += """
        </div>

        <div class="section">
            <h2>🤖 Gemini AI Analysis (Stage 3)</h2>
"""

        if annotations_data.get('metadata'):
            metadata = annotations_data['metadata']
            html += f"""
            <p><strong>Model:</strong> {metadata.get('generated_by', 'unknown')}</p>
            <p><strong>Template Match Accuracy:</strong>
                <span class="confidence conf-high">{metadata.get('template_matched_accuracy', 0.0):.2%}</span>
            </p>
"""

        # Step mappings timeline
        html += """
            <h3>Step Detection Timeline</h3>
            <div class="timeline">
"""

        for annotation in annotations_data.get('annotations', []):
            step_id = annotation['step_id']
            title = annotation['title']
            start_frame = annotation['start_frame']
            end_frame = annotation['end_frame']
            duration = annotation['end_time'] - annotation['start_time']
            overlay_count = len(annotation.get('overlays', []))

            html += f"""
                <div class="timeline-item">
                    <strong>Step {step_id}: {title}</strong><br>
                    Frames: {start_frame} - {end_frame} ({duration:.1f}s)<br>
                    Overlays: {overlay_count}
                </div>
"""

        html += """
            </div>
        </div>
"""

        # Raw Gemini response (if available)
        if gemini_raw_response:
            # Handle both dict and string responses
            if isinstance(gemini_raw_response, dict):
                import json
                response_str = json.dumps(gemini_raw_response, indent=2)
            else:
                response_str = str(gemini_raw_response)

            # Truncate and escape HTML
            truncated = response_str[:2000]
            # Basic HTML escaping
            truncated = truncated.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

            html += f"""
        <div class="section">
            <h2>📝 Raw Gemini Response</h2>
            <pre>{truncated}...</pre>
        </div>
"""

        # Close HTML
        html += """
        <div class="metadata">
            <p>Debug report generated by Video Annotation Pipeline</p>
        </div>
    </div>
</body>
</html>
"""

        # Write HTML
        with open(output_path, 'w') as f:
            f.write(html)

        logger.success(f"HTML report created: {output_path}")
        return output_path

    def save_debug_json(
        self,
        data: Dict[str, Any],
        filename: str
    ) -> Path:
        """
        Save debug data as formatted JSON.

        Args:
            data: Data to save
            filename: Output filename

        Returns:
            Path to saved file
        """
        output_path = self.output_dir / filename

        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2)

        logger.debug(f"Debug JSON saved: {output_path}")
        return output_path

    def _draw_detections_on_frame(
        self,
        frame: np.ndarray,
        detections: List[Dict[str, Any]]
    ) -> np.ndarray:
        """
        Draw bounding boxes with labels on frame.

        Args:
            frame: Input frame (BGR format)
            detections: List of detection dicts with bbox, class_name, confidence

        Returns:
            Frame with drawn detections
        """
        output_frame = frame.copy()

        # Define colors for different classes (consistent across frames)
        colors = {
            'knife': (0, 0, 255),      # Red
            'bowl': (255, 0, 0),       # Blue
            'pan': (0, 255, 0),        # Green
            'spoon': (255, 255, 0),    # Cyan
            'hand': (255, 0, 255),     # Magenta
        }
        default_color = (128, 128, 255)  # Light red

        for det in detections:
            bbox = det.get('bbox', [])
            if len(bbox) < 4:
                continue

            x1, y1, x2, y2 = map(int, bbox[:4])
            class_name = det.get('class_name', 'unknown')
            confidence = det.get('confidence', 0.0)
            track_id = det.get('track_id', -1)

            # Get color for this class
            color = colors.get(class_name, default_color)

            # Draw bounding box
            cv2.rectangle(output_frame, (x1, y1), (x2, y2), color, 2)

            # Prepare label
            label = f"{class_name} {confidence:.2f}"
            if track_id >= 0:
                label += f" #{track_id}"

            # Calculate label size
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.5
            thickness = 1
            (label_w, label_h), baseline = cv2.getTextSize(label, font, font_scale, thickness)

            # Draw label background
            cv2.rectangle(
                output_frame,
                (x1, y1 - label_h - 10),
                (x1 + label_w + 10, y1),
                color,
                -1
            )

            # Draw label text
            cv2.putText(
                output_frame,
                label,
                (x1 + 5, y1 - 5),
                font,
                font_scale,
                (255, 255, 255),
                thickness
            )

        return output_frame

    def _generate_detection_table_html(
        self,
        detections: List[Dict[str, Any]]
    ) -> str:
        """
        Create HTML table for detections.

        Args:
            detections: List of detection dicts

        Returns:
            HTML string for detection table
        """
        if not detections:
            return '<p class="no-data">No detections at this frame</p>'

        # Sort by confidence (highest first)
        sorted_dets = sorted(detections, key=lambda x: x.get('confidence', 0), reverse=True)

        html = """
        <table class="detection-table">
          <thead>
            <tr>
              <th>Class</th>
              <th>Confidence</th>
              <th>BBox (x1, y1, x2, y2)</th>
              <th>Track ID</th>
            </tr>
          </thead>
          <tbody>
        """

        for det in sorted_dets:
            class_name = det.get('class_name', 'unknown')
            conf = det.get('confidence', 0.0)
            bbox = det.get('bbox', [0, 0, 0, 0])
            track_id = det.get('track_id', 'N/A')

            # Format bbox
            bbox_str = f"{int(bbox[0])}, {int(bbox[1])}, {int(bbox[2])}, {int(bbox[3])}"

            # Confidence badge
            conf_class = 'conf-high' if conf >= 0.8 else ('conf-med' if conf >= 0.6 else 'conf-low')

            html += f"""
            <tr>
              <td><strong>{class_name}</strong></td>
              <td><span class="confidence {conf_class}">{conf:.2f}</span></td>
              <td><code>{bbox_str}</code></td>
              <td>#{track_id}</td>
            </tr>
            """

        html += """
          </tbody>
        </table>
        """

        return html

    def _generate_vlm_card_html(
        self,
        frame_idx: int,
        annotations: List[Dict[str, Any]],
        overlays: List[Dict[str, Any]],
        fps: float = 24.0
    ) -> str:
        """
        Create VLM message cards for active messages at this frame.

        Args:
            frame_idx: Current frame index
            annotations: List of annotations
            overlays: List of predictive overlays
            fps: Video FPS

        Returns:
            HTML string for VLM message cards
        """
        active_messages = []

        # Find annotations covering this frame
        for ann in annotations:
            if ann.get('start_frame', 0) <= frame_idx <= ann.get('end_frame', 999999):
                duration_frames = ann.get('end_frame', 0) - ann.get('start_frame', 0)
                duration_sec = duration_frames / fps

                active_messages.append({
                    'type': 'Step Instruction',
                    'text': ann.get('title', 'Unknown'),
                    'confidence': ann.get('confidence', 1.0),
                    'frames': f"{ann.get('start_frame', 0)}-{ann.get('end_frame', 0)}",
                    'duration': f"{duration_sec:.1f}s",
                    'objects': ann.get('objects', [])
                })

        # Find overlays covering this frame
        for overlay in overlays:
            # Overlays use trigger_frame + duration_frames (not start_frame/end_frame)
            trigger_frame = overlay.get('trigger_frame', 0)
            duration_frames = overlay.get('duration_frames')

            # Handle null duration_frames (treat as momentary 1-frame overlay)
            if duration_frames is None:
                duration_frames = 1

            # Calculate actual frame range for this overlay
            start_frame = trigger_frame
            end_frame = trigger_frame + duration_frames - 1

            # Check if overlay is active at current frame
            if start_frame <= frame_idx <= end_frame:
                duration_sec = duration_frames / fps

                # Extract message text using helper method
                message_text = self._extract_overlay_message(overlay)
                if not message_text:
                    continue

                active_messages.append({
                    'type': overlay.get('type', 'Unknown'),
                    'text': message_text,
                    'confidence': overlay.get('confidence', 1.0),
                    'frames': f"{start_frame}-{end_frame}",
                    'duration': f"{duration_sec:.1f}s",
                    'objects': overlay.get('objects', [])
                })

        if not active_messages:
            return '<p class="no-data">No VLM messages active at this frame</p>'

        html = '<div class="vlm-messages">\n'

        for msg in active_messages:
            # Determine card class based on type
            type_lower = msg['type'].lower().replace(' ', '-').replace('_', '-')
            card_class = f"vlm-card vlm-{type_lower}"

            # Format objects list
            objects_str = ', '.join(msg['objects'][:self.MAX_OBJECTS_IN_LIST]) if msg['objects'] else 'None specified'
            if len(msg['objects']) > self.MAX_OBJECTS_IN_LIST:
                objects_str += f" (+{len(msg['objects']) - self.MAX_OBJECTS_IN_LIST} more)"

            # Confidence badge class
            conf = msg['confidence']
            conf_class = (
                'vlm-confidence-high' if conf >= self.HIGH_CONFIDENCE_THRESHOLD
                else 'vlm-confidence-med' if conf >= self.WARNING_CONFIDENCE_THRESHOLD
                else 'vlm-confidence-low'
            )

            html += f"""
            <div class="{card_class}">
              <div class="vlm-header">
                <span class="vlm-type">[{msg['type']}]</span>
                <span class="vlm-confidence {conf_class}">{conf:.2f}</span>
              </div>
              <div class="vlm-text">"{msg['text']}"</div>
              <div class="vlm-meta">
                <span>📍 Frames: {msg['frames']} ({msg['duration']})</span>
                <span>🎯 Objects: {objects_str}</span>
              </div>
            </div>
            """

        html += '</div>\n'
        return html

    def _detect_frame_issues(
        self,
        frame_idx: int,
        detections: List[Dict[str, Any]],
        fps: float
    ) -> List[Dict[str, str]]:
        """
        Detect issues with a frame for visual flagging.

        Args:
            frame_idx: Frame index
            detections: List of detections at this frame
            fps: Video FPS

        Returns:
            List of issue dicts with 'type', 'severity', 'message'
        """
        issues = []

        # No detections (potentially unexpected)
        if not detections:
            issues.append({
                'type': 'no_detections',
                'severity': 'warning',
                'message': 'No objects detected'
            })
            return issues

        # Calculate average confidence
        confidences = [d.get('confidence', 0) for d in detections]
        avg_conf = sum(confidences) / len(confidences)

        # Critical: Very low confidence
        if avg_conf < self.CRITICAL_CONFIDENCE_THRESHOLD:
            issues.append({
                'type': 'low_confidence',
                'severity': 'critical',
                'message': f'Avg conf: {avg_conf:.0%}'
            })
        # Warning: Low-medium confidence
        elif avg_conf < self.WARNING_CONFIDENCE_THRESHOLD:
            issues.append({
                'type': 'low_confidence',
                'severity': 'warning',
                'message': f'Avg conf: {avg_conf:.0%}'
            })

        # Check for tracking gaps (lost tracks)
        tracked_count = sum(1 for d in detections if d.get('tracked', False))
        if len(detections) > 0 and tracked_count == 0:
            issues.append({
                'type': 'tracking_gap',
                'severity': 'warning',
                'message': 'All tracks lost'
            })

        return issues

    def _get_issue_badge_html(self, issues: List[Dict[str, str]]) -> str:
        """
        Generate HTML badge for frame issues.

        Args:
            issues: List of issue dicts

        Returns:
            HTML string for issue badge
        """
        if not issues:
            return ''

        # Use highest severity issue
        critical = [i for i in issues if i['severity'] == 'critical']
        warnings = [i for i in issues if i['severity'] == 'warning']

        if critical:
            issue = critical[0]
            return f'<span class="issue-badge critical">🔴 {issue["message"]}</span>'
        elif warnings:
            issue = warnings[0]
            return f'<span class="issue-badge warning">⚠️ {issue["message"]}</span>'

        return ''

    def _generate_condensed_detection_summary(
        self,
        detections: List[Dict[str, Any]]
    ) -> str:
        """
        Create condensed detection summary for grid cards.

        Args:
            detections: List of detection dicts

        Returns:
            HTML string for condensed summary
        """
        if not detections:
            return '<div class="no-detections">No objects</div>'

        # Calculate average confidence
        confidences = [d.get('confidence', 0) for d in detections]
        avg_conf = sum(confidences) / len(confidences)

        # Count tracked vs new
        tracked_count = sum(1 for d in detections if d.get('tracked', False))
        new_count = len(detections) - tracked_count

        # Get top objects with confidence colors
        object_badges = []
        sorted_dets = sorted(detections, key=lambda x: x.get('confidence', 0), reverse=True)

        for det in sorted_dets[:self.MAX_OBJECTS_IN_SUMMARY]:
            class_name = det.get('class_name', 'unknown')
            conf = det.get('confidence', 0.0)

            # Emoji indicator based on confidence
            if conf >= self.HIGH_CONFIDENCE_THRESHOLD:
                emoji = '🟢'
            elif conf >= self.WARNING_CONFIDENCE_THRESHOLD:
                emoji = '🟡'
            else:
                emoji = '🔴'

            object_badges.append(f'{class_name}{emoji}')

        objects_str = ' '.join(object_badges)

        # Show "+N more" if there are more
        if len(detections) > self.MAX_OBJECTS_IN_SUMMARY:
            objects_str += f' <span class="more-objects">+{len(detections) - self.MAX_OBJECTS_IN_SUMMARY}</span>'

        html = f'''
        <div class="detection-summary">
          <div class="obj-count">🎯 {len(detections)}obj | Avg: {avg_conf:.0%}</div>
          <div class="obj-badges">{objects_str}</div>
        </div>
        '''

        return html

    def _truncate_to_first_sentence(self, text: str) -> str:
        """
        Truncate text to first complete sentence.

        Args:
            text: Input text to truncate

        Returns:
            First sentence with period, or truncated to 100 chars if no sentence
        """
        if not text:
            return ""

        # Try to find first sentence
        sentences = text.split('. ')
        if len(sentences) > 1:
            return sentences[0] + '.'

        # If no sentence break, check for other punctuation
        for punct in ['!', '?']:
            if punct in text:
                parts = text.split(punct)
                return parts[0] + punct

        # No sentence breaks found, truncate at 100 chars
        if len(text) > 100:
            return text[:97] + '...'

        return text

    def _generate_visible_vlm_messages(
        self,
        frame_idx: int,
        annotations: List[Dict[str, Any]],
        overlays: List[Dict[str, Any]],
        fps: float
    ) -> str:
        """
        Generate visible VLM message section showing full message details.

        Shows ALL active VLM messages with:
        - Message type icon and label
        - FULL message text (not truncated)
        - Objects list
        - Confidence and frame range metadata

        Args:
            frame_idx: Current frame index
            annotations: List of annotations
            overlays: List of overlays
            fps: Video FPS

        Returns:
            HTML string with full VLM messages section
        """
        active_messages = []

        # Type icons and labels
        type_icons = {
            'step': ('📝', 'STEP'),
            'preemptive_warning': ('⚠️', 'WARNING'),
            'next_step_hint': ('💡', 'HINT'),
            'technique_highlight': ('🔧', 'TECHNIQUE'),
            'technique_reminder': ('🔧', 'TECHNIQUE'),
            'progress_estimate': ('📊', 'PROGRESS'),
            'error_prevention': ('🛡️', 'SAFETY'),
        }

        # Check annotations for steps
        for ann in annotations:
            if ann.get('start_frame', 0) <= frame_idx <= ann.get('end_frame', 999999):
                start_frame = ann.get('start_frame', 0)
                end_frame = ann.get('end_frame', 0)
                duration = (end_frame - start_frame) / fps

                message_text = ann.get('title', 'Unknown Step')
                objects = ann.get('objects', [])

                active_messages.append({
                    'type': 'step',
                    'icon': '📝',
                    'label': 'STEP',
                    'text': message_text,  # FULL TEXT (not truncated)
                    'objects': objects,
                    'confidence': ann.get('confidence', 1.0),
                    'frame_range': f"{start_frame}-{end_frame}",
                    'duration': f"{duration:.1f}s"
                })

        # Check overlays
        for overlay in overlays:
            # Overlays use trigger_frame + duration_frames (not start_frame/end_frame)
            trigger_frame = overlay.get('trigger_frame', 0)
            duration_frames = overlay.get('duration_frames')

            # Handle null duration_frames (treat as momentary 1-frame overlay)
            if duration_frames is None:
                duration_frames = 1

            # Calculate actual frame range for this overlay
            start_frame = trigger_frame
            end_frame = trigger_frame + duration_frames - 1

            # Check if overlay is active at current frame
            if start_frame <= frame_idx <= end_frame:
                ovr_type = overlay.get('type', 'unknown')
                icon, label = type_icons.get(ovr_type, ('💬', ovr_type.upper()))

                # Extract message text
                message_text = self._extract_overlay_message(overlay)
                if not message_text:
                    continue

                objects = overlay.get('objects', [])
                duration = duration_frames / fps

                active_messages.append({
                    'type': ovr_type,
                    'icon': icon,
                    'label': label,
                    'text': message_text,  # FULL TEXT (not truncated)
                    'objects': objects,
                    'confidence': overlay.get('confidence', 1.0),
                    'frame_range': f"{start_frame}-{end_frame}",
                    'duration': f"{duration:.1f}s"
                })

        if not active_messages:
            return '<div class="no-vlm-messages">No VLM messages active</div>'

        # Build HTML for all messages
        message_count = len(active_messages)
        html = f'<div class="vlm-messages-section"><div class="vlm-section-header">💬 VLM MESSAGES ({message_count} active)</div>'

        for msg in active_messages:
            # Determine CSS class from type
            type_class = msg['type'].replace('_', '-').lower()

            # Format objects list
            objects = msg.get('objects', [])
            if objects:
                objects_str = ', '.join(objects[:self.MAX_OBJECTS_IN_LIST])
                if len(objects) > self.MAX_OBJECTS_IN_LIST:
                    objects_str += f" (+{len(objects) - self.MAX_OBJECTS_IN_LIST} more)"
                objects_html = f'<div class="vlm-msg-objects">🎯 Objects: {objects_str}</div>'
            else:
                objects_html = ''

            html += f'''
            <div class="vlm-message {type_class}">
                <div class="vlm-msg-header">
                    <span class="vlm-msg-icon">{msg['icon']}</span>
                    <span class="vlm-msg-label">{msg['label']}</span>
                    <span class="vlm-msg-conf">{msg['confidence']:.2f}</span>
                </div>
                <div class="vlm-msg-text">"{msg['text']}"</div>
                {objects_html}
                <div class="vlm-msg-meta">📍 Frames {msg['frame_range']} ({msg['duration']})</div>
            </div>
            '''

        html += '</div>'
        return html

    def _extract_detections_data(
        self,
        detections_data: Dict[str, Any]
    ) -> Dict[int, List[Dict[str, Any]]]:
        """
        Extract and normalize detections data from various formats.

        Args:
            detections_data: Detections data in various possible formats

        Returns:
            Dictionary mapping frame_id to list of detection objects

        Raises:
            ValueError: If detections_data is None or empty
        """
        if not detections_data:
            raise ValueError("Detections data is empty or None")

        detections_by_frame = {}

        try:
            # Handle both formats
            if 'detections' in detections_data:
                # Standard format: {"detections": [{"frame_id": 0, "objects": [...]}, ...]}
                for det_frame in detections_data.get('detections', []):
                    if not isinstance(det_frame, dict):
                        logger.warning(f"Skipping invalid detection frame: {det_frame}")
                        continue
                    frame_id = det_frame.get('frame_id', 0)
                    objects = det_frame.get('objects', [])
                    if isinstance(objects, list):
                        detections_by_frame[frame_id] = objects
            else:
                # Alternative format: {"0": [...], "1": [...]} (from tests)
                for k, v in detections_data.items():
                    try:
                        frame_id = int(k)
                        if isinstance(v, list):
                            detections_by_frame[frame_id] = v
                    except (ValueError, TypeError):
                        # Skip non-numeric keys (metadata fields)
                        continue
        except Exception as e:
            logger.error(f"Error extracting detections data: {e}")
            raise ValueError(f"Failed to extract detections data: {e}") from e

        return detections_by_frame

    def _get_video_metadata(
        self,
        video_path: str
    ) -> tuple[cv2.VideoCapture, float, int, int, int, float]:
        """
        Open video and extract metadata.

        Args:
            video_path: Path to video file

        Returns:
            Tuple of (cap, fps, width, height, total_frames, duration)

        Raises:
            RuntimeError: If video cannot be opened
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open video: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0

        return cap, fps, width, height, total_frames, duration

    def _process_frame_cards(
        self,
        cap: cv2.VideoCapture,
        selected_frames: List[tuple],
        detections_by_frame: Dict[int, List[Dict[str, Any]]],
        annotations: List[Dict[str, Any]],
        overlays: List[Dict[str, Any]],
        fps: float
    ) -> tuple[List[Dict[str, Any]], List[tuple], List[tuple]]:
        """
        Process selected frames and generate card data.

        Args:
            cap: Open video capture object
            selected_frames: List of (frame_idx, trigger_type, metadata) tuples
            detections_by_frame: Dictionary mapping frame_id to detections
            annotations: List of annotations
            overlays: List of overlays
            fps: Video FPS

        Returns:
            Tuple of (frame_cards_data, issue_frames, vlm_frames)
        """
        import base64

        frame_cards_data = []
        issue_frames = []
        vlm_frames = []

        for frame_idx, trigger_type, metadata in selected_frames:
            # Read frame
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            if not ret:
                logger.warning(f"Could not read frame {frame_idx}")
                continue

            timestamp = frame_idx / fps

            # Get detections
            frame_detections = detections_by_frame.get(frame_idx, [])

            # Detect issues
            issues = self._detect_frame_issues(frame_idx, frame_detections, fps)
            if issues:
                issue_frames.append((frame_idx, timestamp, issues))

            # Track VLM frames
            if trigger_type.startswith('vlm'):
                vlm_frames.append((frame_idx, timestamp, trigger_type))

            # Draw detections (smaller for thumbnails)
            frame_with_detections = self._draw_detections_on_frame(frame, frame_detections)

            # Resize to thumbnail
            thumb_frame = cv2.resize(
                frame_with_detections,
                (self.THUMBNAIL_WIDTH, self.THUMBNAIL_HEIGHT)
            )

            # Encode as JPEG for size optimization
            encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), self.JPEG_QUALITY]
            _, buffer = cv2.imencode('.jpg', thumb_frame, encode_param)
            img_base64 = base64.b64encode(buffer).decode('utf-8')
            img_data_uri = f"data:image/jpeg;base64,{img_base64}"

            # Generate condensed summaries
            detection_summary = self._generate_condensed_detection_summary(frame_detections)
            vlm_messages_html = self._generate_visible_vlm_messages(frame_idx, annotations, overlays, fps)
            issue_badge = self._get_issue_badge_html(issues)

            # Determine badges
            badges = []
            if issues:
                severity = 'critical' if any(i['severity'] == 'critical' for i in issues) else 'warning'
                badges.append(('issue', severity))
            if trigger_type.startswith('vlm'):
                badges.append(('vlm', 'info'))

            # Store card data
            frame_cards_data.append({
                'frame_idx': frame_idx,
                'timestamp': timestamp,
                'img_uri': img_data_uri,
                'trigger_type': trigger_type,
                'badges': badges,
                'issue_badge': issue_badge,
                'detection_summary': detection_summary,
                'vlm_messages_html': vlm_messages_html,
                'detection_count': len(frame_detections),
                'detections_full': self._generate_detection_table_html(frame_detections),
                'vlm_full': self._generate_vlm_card_html(frame_idx, annotations, overlays, fps),
                'issues': issues
            })

        return frame_cards_data, issue_frames, vlm_frames

    def _build_sidebar_content(
        self,
        issue_frames: List[tuple],
        vlm_frames: List[tuple]
    ) -> tuple[str, str]:
        """
        Build sidebar HTML content.

        Args:
            issue_frames: List of (frame_idx, timestamp, issues) tuples
            vlm_frames: List of (frame_idx, timestamp, trigger_type) tuples

        Returns:
            Tuple of (issue_list_html, vlm_list_html)
        """
        # Generate issue list HTML
        issue_list_html = ''
        if issue_frames:
            for frame_idx, timestamp, issues in issue_frames:
                severity = 'critical' if any(i['severity'] == 'critical' for i in issues) else 'warning'
                icon = '🔴' if severity == 'critical' else '⚠️'
                msg = ', '.join(i['message'] for i in issues)
                issue_list_html += f'<div class="sidebar-item" onclick="scrollToFrame({frame_idx})">{icon} Frame {frame_idx}: {msg}</div>\n'
        else:
            issue_list_html = '<div class="no-issues">✅ No issues detected</div>'

        # Generate VLM list HTML
        vlm_list_html = ''
        for frame_idx, timestamp, trigger_type in vlm_frames[:self.MAX_VLM_SIDEBAR_ITEMS]:
            vlm_list_html += f'<div class="sidebar-item" onclick="scrollToFrame({frame_idx})">💬 Frame {frame_idx} @ {timestamp:.1f}s</div>\n'

        return issue_list_html, vlm_list_html

    def _build_timeline_markers(
        self,
        frame_cards_data: List[Dict[str, Any]],
        total_frames: int
    ) -> str:
        """
        Build timeline markers HTML.

        Args:
            frame_cards_data: List of frame card data dictionaries
            total_frames: Total frames in video

        Returns:
            HTML string for timeline markers
        """
        timeline_markers = ''
        for card in frame_cards_data:
            position = (card['frame_idx'] / total_frames) * 100 if total_frames > 0 else 0
            marker_class = 'timeline-marker'
            if card['issue_badge']:
                marker_class += ' marker-issue'
            elif any(b[0] == 'vlm' for b in card['badges']):
                marker_class += ' marker-vlm'

            timeline_markers += f'<div class="{marker_class}" style="left:{position}%" onclick="scrollToFrame({card['frame_idx']})" title="Frame {card['frame_idx']}"></div>\n'

        return timeline_markers

    def _build_grid_html(self, frame_cards_data: List[Dict[str, Any]]) -> str:
        """
        Build frame grid HTML.

        Args:
            frame_cards_data: List of frame card data dictionaries

        Returns:
            HTML string for frame grid
        """
        grid_html = '<div class="frame-grid">\n'

        for card in frame_cards_data:
            # Build badge HTML
            badge_html_parts = []
            if card['issue_badge']:
                badge_html_parts.append(card['issue_badge'])
            if any(b[0] == 'vlm' for b in card['badges']):
                badge_html_parts.append('<span class="badge-vlm">🎯VLM</span>')

            badges_str = ''.join(badge_html_parts)

            grid_html += f'''
            <div class="frame-card" data-frame="{card['frame_idx']}" data-trigger="{card['trigger_type']}">
              <div class="card-image-wrapper">
                <img src="{card['img_uri']}" class="card-image" alt="Frame {card['frame_idx']}" loading="lazy">
                {badges_str}
              </div>
              <div class="card-info">
                <div class="card-header">#{card['frame_idx']} | {card['timestamp']:.2f}s</div>
                {card['detection_summary']}
              </div>
              <div class="card-vlm-section">
                {card['vlm_messages_html']}
              </div>
              <div class="card-details" id="details-{card['frame_idx']}">
                <h4>📊 Full Detections ({card['detection_count']})</h4>
                {card['detections_full']}
                <h4>💬 All VLM Message Details</h4>
                {card['vlm_full']}
              </div>
            </div>
            '''

        grid_html += '</div>\n'
        return grid_html

    def generate_enhanced_debug_html(
        self,
        video_path: str,
        annotations_data: Dict[str, Any],
        detections_data: Dict[str, Any],
        output_name: str = "debug_dashboard.html"
    ) -> Path:
        """
        Generate VLM-visible debug HTML dashboard.

        Creates a VLM-focused dashboard with:
        - 2×3 grid layout (6-7 frames visible without scrolling)
        - JPEG thumbnails (200×150px) for file size reduction
        - VLM messages visible in default view (no clicks required)
        - Full message text displayed (first sentence truncation)
        - All active VLM messages shown stacked
        - Issue detection and flagging
        - Sidebar filters
        - Interactive timeline
        - Progressive disclosure (expand for full details)

        Args:
            video_path: Path to video file
            annotations_data: Annotations JSON data
            detections_data: Detections JSON data
            output_name: Output HTML filename

        Returns:
            Path to generated HTML file
        """
        from video_annotator.utils.debug_frame_selector import DebugFrameSelector

        logger.info("Generating condensed debug HTML dashboard...")

        # Validate inputs
        if not video_path or not Path(video_path).exists():
            raise ValueError(f"Video file not found: {video_path}")

        if not annotations_data or not isinstance(annotations_data, dict):
            raise ValueError("Annotations data must be a non-empty dictionary")

        if not detections_data or not isinstance(detections_data, dict):
            raise ValueError("Detections data must be a non-empty dictionary")

        # Extract data
        annotations = annotations_data.get('annotations', [])
        overlays = annotations_data.get('predictive_overlays', [])
        user_intent = annotations_data.get('user_intent')  # Extract user intent if present

        # Strip escaped quotes from user_intent if present
        if user_intent:
            # Remove surrounding quotes and unescape internal quotes
            user_intent = user_intent.strip('"').replace('\\"', '"')

        # Extract and normalize detections data
        detections_by_frame = self._extract_detections_data(detections_data)

        # Open video and get metadata
        cap, fps, width, height, total_frames, duration = self._get_video_metadata(video_path)

        try:
            # Select frames to display
            selector = DebugFrameSelector(fps=fps, interval_seconds=5)
            selected_frames = selector.select_frames(annotations, overlays, total_frames)

            logger.info(f"Selected {len(selected_frames)} frames for condensed dashboard")

            # Process frames and generate card data
            frame_cards_data, issue_frames, vlm_frames = self._process_frame_cards(
                cap,
                selected_frames,
                detections_by_frame,
                annotations,
                overlays,
                fps
            )
        finally:
            # Ensure video capture is always released
            cap.release()

        # Build HTML components
        grid_html = self._build_grid_html(frame_cards_data)
        issue_list_html, vlm_list_html = self._build_sidebar_content(issue_frames, vlm_frames)
        timeline_markers = self._build_timeline_markers(frame_cards_data, total_frames)

        # Count stats
        # Count TOTAL unique VLM messages (annotations + overlays), not just frames
        vlm_message_count = len(annotations) + len(overlays)
        interval_frames_count = sum(1 for _, t, _ in selected_frames if t == 'interval')
        total_detections = sum(len(dets) for dets in detections_by_frame.values())
        issue_count = len(issue_frames)

        # Build complete condensed HTML
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>🎬 Debug Dashboard - {Path(video_path).name}</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
            background: #f5f7fa;
            margin: 0;
            padding: 0;
            font-size: 13px;
        }}

        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px 20px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}

        .header h1 {{
            margin: 0;
            font-size: 22px;
            font-weight: 600;
        }}

        .header-info {{
            margin: 5px 0 0 0;
            opacity: 0.95;
            font-size: 12px;
        }}

        .user-goal-banner {{
            background: rgba(255, 255, 255, 0.15);
            border-left: 4px solid #ffd700;
            padding: 10px 15px;
            margin-top: 10px;
            border-radius: 4px;
            backdrop-filter: blur(10px);
        }}

        .user-goal-label {{
            font-size: 10px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            opacity: 0.8;
            margin-bottom: 4px;
        }}

        .user-goal-text {{
            font-size: 14px;
            font-weight: 500;
            line-height: 1.4;
        }}

        .stats {{
            display: flex;
            gap: 10px;
            padding: 15px 20px;
            background: white;
            border-bottom: 1px solid #e0e0e0;
        }}

        .stat {{
            flex: 1;
            text-align: center;
            padding: 10px;
            background: #f8f9fa;
            border-radius: 6px;
            border: 1px solid #e0e0e0;
        }}

        .stat-value {{
            font-size: 24px;
            font-weight: 700;
            color: #667eea;
            margin-bottom: 3px;
        }}

        .stat-label {{
            font-size: 11px;
            color: #666;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}

        .main-container {{
            display: flex;
            height: calc(100vh - 180px);
        }}

        .sidebar {{
            width: 250px;
            background: white;
            border-right: 1px solid #e0e0e0;
            overflow-y: auto;
            padding: 15px;
        }}

        .sidebar h3 {{
            font-size: 13px;
            margin: 0 0 10px 0;
            color: #333;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}

        .sidebar-section {{
            margin-bottom: 25px;
        }}

        .sidebar-item {{
            padding: 8px 10px;
            margin: 5px 0;
            background: #f8f9fa;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
            transition: background 0.2s;
        }}

        .sidebar-item:hover {{
            background: #e9ecef;
        }}

        .no-issues {{
            padding: 10px;
            text-align: center;
            color: #28a745;
            font-size: 12px;
        }}

        .content {{
            flex: 1;
            overflow-y: auto;
            padding: 20px;
        }}

        .timeline-container {{
            background: white;
            padding: 15px;
            margin-bottom: 20px;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}

        .timeline-label {{
            font-size: 11px;
            color: #666;
            margin-bottom: 8px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}

        .timeline {{
            position: relative;
            height: 30px;
            background: #e9ecef;
            border-radius: 4px;
            margin-bottom: 8px;
        }}

        .timeline-marker {{
            position: absolute;
            width: 3px;
            height: 100%;
            background: #667eea;
            cursor: pointer;
            transition: width 0.2s;
        }}

        .timeline-marker:hover {{
            width: 6px;
            background: #5568d3;
        }}

        .timeline-marker.marker-issue {{
            background: #dc3545;
        }}

        .timeline-marker.marker-vlm {{
            background: #28a745;
        }}

        .timeline-legend {{
            display: flex;
            gap: 15px;
            font-size: 11px;
            color: #666;
        }}

        .legend-item {{
            display: flex;
            align-items: center;
            gap: 5px;
        }}

        .legend-color {{
            width: 12px;
            height: 12px;
            border-radius: 2px;
        }}

        .frame-grid {{
            display: grid;
            grid-template-columns: repeat({self.GRID_COLUMNS}, 1fr);
            grid-auto-rows: auto;
            gap: 20px;
            margin-bottom: 20px;
        }}

        .frame-card {{
            background: white;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            transition: transform 0.2s, box-shadow 0.2s;
        }}

        .frame-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(0,0,0,0.15);
        }}

        .card-image-wrapper {{
            position: relative;
            width: 100%;
            padding-top: 75%; /* 4:3 aspect ratio */
            background: #000;
        }}

        .card-image {{
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            object-fit: cover;
        }}

        .issue-badge, .badge-vlm {{
            position: absolute;
            top: 5px;
            right: 5px;
            padding: 3px 8px;
            border-radius: 12px;
            font-size: 10px;
            font-weight: 600;
            box-shadow: 0 1px 3px rgba(0,0,0,0.3);
        }}

        .issue-badge.critical {{
            background: #dc3545;
            color: white;
        }}

        .issue-badge.warning {{
            background: #ffc107;
            color: #333;
        }}

        .badge-vlm {{
            top: 30px;
            background: #28a745;
            color: white;
        }}

        .card-info {{
            padding: 10px;
        }}

        .card-header {{
            font-size: 12px;
            font-weight: 600;
            color: #333;
            margin-bottom: 8px;
        }}

        .detection-summary, .vlm-summary {{
            font-size: 11px;
            margin: 5px 0;
        }}

        .obj-count {{
            color: #666;
            margin-bottom: 4px;
        }}

        .obj-badges {{
            font-size: 12px;
            line-height: 1.6;
        }}

        .more-objects {{
            color: #999;
            font-size: 10px;
        }}

        .card-vlm-section {{
            padding: 12px;
            background: #f8f9fa;
            border-top: 1px solid #e0e0e0;
        }}

        .vlm-messages-section {{
            margin: 0;
        }}

        .vlm-section-header {{
            font-size: 11px;
            font-weight: 700;
            color: #667eea;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 10px;
            padding-bottom: 6px;
            border-bottom: 2px solid #667eea;
        }}

        .vlm-message {{
            padding: 10px;
            margin: 8px 0;
            border-left: 3px solid;
            background: white;
            border-radius: 4px;
            box-shadow: 0 1px 2px rgba(0,0,0,0.05);
        }}

        .vlm-message.step {{
            border-color: #667eea;
            background: #f8f9ff;
        }}

        .vlm-message.preemptive-warning {{
            border-color: #dc3545;
            background: #fff5f5;
        }}

        .vlm-message.next-step-hint {{
            border-color: #28a745;
            background: #f5fff5;
        }}

        .vlm-message.technique-highlight, .vlm-message.technique-reminder {{
            border-color: #ffc107;
            background: #fffbf0;
        }}

        .vlm-message.error-prevention {{
            border-color: #dc3545;
            background: #fff5f5;
        }}

        .vlm-message.progress-estimate {{
            border-color: #17a2b8;
            background: #f0f9ff;
        }}

        .vlm-msg-header {{
            display: flex;
            align-items: center;
            gap: 6px;
            margin-bottom: 6px;
        }}

        .vlm-msg-icon {{
            font-size: 14px;
        }}

        .vlm-msg-label {{
            font-weight: 700;
            font-size: 10px;
            color: #333;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}

        .vlm-msg-conf {{
            margin-left: auto;
            padding: 2px 6px;
            background: #28a745;
            color: white;
            border-radius: 8px;
            font-size: 9px;
            font-weight: 600;
        }}

        .vlm-msg-text {{
            font-size: 12px;
            line-height: 1.5;
            color: #333;
            margin: 6px 0;
            font-weight: 500;
        }}

        .vlm-msg-objects {{
            font-size: 11px;
            color: #555;
            margin: 4px 0;
            padding: 4px 8px;
            background: #f8f9fa;
            border-radius: 4px;
            border-left: 3px solid #17a2b8;
        }}

        .vlm-msg-meta {{
            font-size: 10px;
            color: #666;
            margin-top: 4px;
        }}

        .no-vlm-messages {{
            color: #999;
            font-style: italic;
            font-size: 11px;
            text-align: center;
            padding: 15px;
        }}

        .no-detections {{
            color: #999;
            font-style: italic;
            font-size: 11px;
        }}

        .card-details {{
            padding: 10px;
            border-top: 1px solid #e0e0e0;
            background: #f8f9fa;
        }}

        .card-details h4 {{
            font-size: 12px;
            margin: 10px 0 8px 0;
            color: #667eea;
        }}

        .detection-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 11px;
        }}

        .detection-table th {{
            background: #e9ecef;
            padding: 6px 8px;
            text-align: left;
            font-weight: 600;
            font-size: 10px;
        }}

        .detection-table td {{
            padding: 5px 8px;
            border-bottom: 1px solid #e0e0e0;
        }}

        .confidence {{
            padding: 2px 6px;
            border-radius: 8px;
            font-weight: 600;
            font-size: 10px;
        }}

        .conf-high {{ background: #28a745; color: white; }}
        .conf-med {{ background: #ffc107; color: #333; }}
        .conf-low {{ background: #dc3545; color: white; }}

        .vlm-messages {{
            display: grid;
            gap: 8px;
        }}

        .vlm-card {{
            border-left: 3px solid #667eea;
            background: #f8f9ff;
            padding: 8px;
            border-radius: 4px;
            font-size: 11px;
        }}

        .vlm-header {{
            display: flex;
            justify-content: space-between;
            margin-bottom: 5px;
        }}

        .vlm-type {{
            font-weight: 600;
            font-size: 10px;
        }}

        .vlm-text {{
            font-size: 11px;
            margin: 5px 0;
        }}

        .vlm-meta {{
            font-size: 10px;
            color: #666;
        }}

        .no-data {{
            color: #999;
            font-style: italic;
            font-size: 11px;
            padding: 10px;
            text-align: center;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🎬 Debug Dashboard</h1>
        <div class="header-info">{Path(video_path).name} | {width}×{height} | {total_frames} frames | {duration:.1f}s @ {fps:.1f} fps</div>
        {f'''
        <div class="user-goal-banner">
            <div class="user-goal-label">🎯 User Goal (Goal-Aware Mode Active)</div>
            <div class="user-goal-text">"{user_intent}"</div>
        </div>
        ''' if user_intent else ''}
    </div>

    <div class="stats">
        <div class="stat">
            <div class="stat-value">{len(selected_frames)}</div>
            <div class="stat-label">Frames Shown</div>
        </div>
        <div class="stat">
            <div class="stat-value">{issue_count}</div>
            <div class="stat-label">Issues</div>
        </div>
        <div class="stat">
            <div class="stat-value">{vlm_message_count}</div>
            <div class="stat-label">VLM Messages</div>
        </div>
        <div class="stat">
            <div class="stat-value">{total_detections}</div>
            <div class="stat-label">Total Detections</div>
        </div>
    </div>

    <div class="main-container">
        <div class="sidebar">
            <div class="sidebar-section">
                <h3>⚠️ Issues ({issue_count})</h3>
                {issue_list_html}
            </div>

            <div class="sidebar-section">
                <h3>💬 VLM Messages</h3>
                {vlm_list_html}
            </div>
        </div>

        <div class="content">
            <div class="timeline-container">
                <div class="timeline-label">Video Timeline (0s ─── {duration:.1f}s)</div>
                <div class="timeline">
                    {timeline_markers}
                </div>
                <div class="timeline-legend">
                    <div class="legend-item">
                        <div class="legend-color" style="background:#dc3545;"></div>
                        <span>Issue</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background:#28a745;"></div>
                        <span>VLM Message</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-color" style="background:#667eea;"></div>
                        <span>Interval</span>
                    </div>
                </div>
            </div>

            {grid_html}
        </div>
    </div>

    <script>
        function scrollToFrame(frameIdx) {{
            const card = document.querySelector(`[data-frame="${{frameIdx}}"]`);
            if (card) {{
                card.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
                card.style.border = '2px solid #667eea';
                setTimeout(() => {{ card.style.border = 'none'; }}, 2000);
            }}
        }}
    </script>
</body>
</html>
"""

        # Save HTML
        output_path = self.output_dir / output_name
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)

        file_size = output_path.stat().st_size / (1024 * 1024)  # MB

        logger.success(f"VLM-visible debug HTML saved: {output_path}")
        logger.info(f"  - {len(selected_frames)} frames in {self.GRID_COLUMNS}-column grid layout")
        logger.info(f"  - {issue_count} issues detected")
        logger.info(f"  - File size: {file_size:.2f} MB")
        logger.info(f"  - VLM messages visible in default view (no clicks)")
        logger.info(f"  - ~{self.GRID_COLUMNS * 2} frames visible without scrolling")

        return output_path


if __name__ == "__main__":
    """
    Validation: Test debug visualization with sample data.
    """
    import sys
    from video_annotator.utils.log_config import setup_logging

    setup_logging("debug_viz_test.log")

    # Test with existing video and detections
    debug_viz = DebugVisualizer(Path("work"))

    # Test 1: Create debug video
    try:
        debug_video = debug_viz.create_debug_video(
            video_path="pad-thai_v3.mp4",
            detections_path="work/pad-thai_v3_detections.json",
            output_name="test_debug_video.mp4"
        )
        logger.success(f"✓ Debug video created: {debug_video}")
    except Exception as e:
        logger.error(f"✗ Debug video creation failed: {e}")
        sys.exit(1)

    # Test 2: Create HTML report
    try:
        # Load data
        with open("work/pad-thai_v3_scenes.json") as f:
            scenes = json.load(f)
        with open("work/pad-thai_v3_detections.json") as f:
            detections = json.load(f)
        with open("work/pad-thai_v3_annotations.json") as f:
            annotations = json.load(f)

        report = debug_viz.generate_html_report(
            video_path="pad-thai_v3.mp4",
            scenes_data=scenes,
            detections_data=detections,
            annotations_data=annotations,
            output_name="test_debug_report.html"
        )
        logger.success(f"✓ HTML report created: {report}")
    except Exception as e:
        logger.error(f"✗ HTML report creation failed: {e}")
        sys.exit(1)

    logger.info("✅ VALIDATION PASSED - Debug visualization system works correctly")
    sys.exit(0)
