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


class DebugVisualizer:
    """Generate comprehensive debug visualizations for the annotation pipeline."""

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

            # Composite overlays from Stage 4
            debug_frame = self._composite_overlays(
                debug_frame,
                frame_idx,
                overlay_tracks,
                Path(overlay_manifest_path).parent
            )

            # Draw scene boundary if at boundary
            if frame_idx in scene_boundaries:
                debug_frame = self._draw_scene_boundary(debug_frame, frame_idx, scenes)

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
