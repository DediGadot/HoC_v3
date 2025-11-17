"""
Stage 4: Overlay Generation Pipeline

This stage loads the annotation timeline from Stage 3 and generates all
visual overlays (arrows, callouts, effects) as PNG sequences ready for
video compositing in Stage 5.

Third-party packages:
- PIL (Pillow): https://pillow.readthedocs.io/
- numpy: https://numpy.org/doc/

Sample input: annotations.json
Expected output: PNG sequences + overlay_manifest.json
"""

import json
from pathlib import Path
from typing import Dict, List, Any, Tuple
import numpy as np
import cv2
from PIL import Image

from loguru import logger

from ..utils.video_io import get_video_info
from ..utils.log_config import progress_bar
from ..overlays.arrows import ArrowGenerator
from ..overlays.callouts import CalloutGenerator
from ..overlays.next_step_hints import NextStepHintGenerator
from ..overlays.preemptive_warnings import PreemptiveWarningGenerator
from ..overlays.skill_indicators import SkillIndicatorGenerator
from ..overlays.technique_highlights import TechniqueHighlightGenerator
from ..overlays.professional_step_indicator import ProfessionalStepIndicatorGenerator
from ..overlays.professional_instruction import ProfessionalInstructionGenerator


class OverlayGenerationPipeline:
    """
    Pipeline for generating all video overlays from annotation timeline.

    This class orchestrates the overlay generation process:
    1. Loads annotation timeline from Stage 3
    2. For each overlay specification, generates PNG sequence
    3. Creates overlay manifest for Stage 5 compositing

    Attributes:
        video_path: Path to input video
        annotations: Annotation timeline from Stage 3
        output_dir: Directory for overlay PNG sequences
        video_width: Video width in pixels
        video_height: Video height in pixels

    Example:
        >>> pipeline = OverlayGenerationPipeline(
        ...     video_path="cooking.mp4",
        ...     annotations_path="work/cooking_annotations.json",
        ...     output_dir=Path("work/overlays")
        ... )
        >>> manifest = pipeline.process()
        >>> print(f"Generated {len(manifest)} overlay tracks")
    """

    def __init__(
        self,
        video_path: str,
        annotations_path: str,
        output_dir: Path,
        detections_path: str = None,
        professional_mode: bool = False,
        professional_style: str = "modern"
    ):
        """
        Initialize overlay generation pipeline.

        Args:
            video_path: Path to input video file
            annotations_path: Path to Stage 3 annotations JSON
            output_dir: Directory to save overlay PNG sequences
            detections_path: Optional path to Stage 2 detections JSON for object tracking
            professional_mode: Enable professional visualization mode (default: False)
            professional_style: Professional style variant (default: "modern")
        """
        self.professional_mode = professional_mode
        self.professional_style = professional_style
        self.video_path = str(video_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Load annotations
        logger.info(f"Loading annotations from {annotations_path}")
        with open(annotations_path, 'r') as f:
            annotations_data = json.load(f)

        self.annotations = annotations_data['annotations']
        # Handle both template-based and NEXTGEN (zero-template) modes
        self.template_name = annotations_data.get('template_name', 'nextgen')
        self.metadata = annotations_data.get('metadata', {})

        # Load predictive overlays (NEXTGEN feature - top-level array)
        self.predictive_overlays = annotations_data.get('predictive_overlays', [])

        # For NEXTGEN mode, use task_name for better logging
        task_name = annotations_data.get('task_name', 'Unknown Task')
        display_name = self.template_name if self.template_name != 'nextgen' else f"NEXTGEN: {task_name}"

        logger.info(
            f"Loaded annotations: {len(self.annotations)} steps, "
            f"mode={display_name}"
        )

        # Load detections for object tracking
        self.detections = None
        self.detection_index = {}  # frame_id -> detections mapping

        if detections_path:
            self._load_detections(detections_path)
        else:
            # Try to find detections file automatically
            video_stem = Path(video_path).stem
            auto_detections_path = Path(annotations_path).parent / f"{video_stem}_detections.json"
            if auto_detections_path.exists():
                logger.info(f"Auto-detected detections file: {auto_detections_path}")
                self._load_detections(str(auto_detections_path))
            else:
                logger.warning("No detections file found - using fallback positioning")

        # Get video info for dimensions
        video_info = get_video_info(self.video_path)
        self.video_width = video_info['width']
        self.video_height = video_info['height']
        self.video_fps = video_info['fps']
        self.video_frame_count = video_info['frame_count']

        logger.info(
            f"Video: {self.video_width}x{self.video_height} @ {self.video_fps} fps, "
            f"{self.video_frame_count} frames"
        )

        # Initialize generators
        self.arrow_gen = ArrowGenerator(color="#FF6B6B", width=5)
        self.callout_gen = CalloutGenerator(
            text_color="#FFFFFF",
            bg_color="#000000AA",
            font_size=36
        )

        # Initialize NEXTGEN predictive overlay generators
        self.next_step_gen = NextStepHintGenerator(
            text_color="#FFFFFF",
            bg_color="#4A90E2",
            font_size=32,
            position="top-center"
        )
        self.warning_gen = PreemptiveWarningGenerator(
            font_size=42,
            show_countdown=True,
            fps=self.video_fps
        )
        self.skill_indicator_gen = SkillIndicatorGenerator(
            font_size=24,
            star_size=20,
            position="top-right"
        )
        self.technique_gen = TechniqueHighlightGenerator(
            font_size=28,
            position="bottom-center"
        )

        # Initialize professional mode generators if enabled
        if self.professional_mode:
            logger.info(f"Professional mode ENABLED - using style: {self.professional_style}")
            self.pro_step_gen = ProfessionalStepIndicatorGenerator(
                style=self.professional_style,
                font_size=24,
                position="top-left"
            )
            self.pro_instruction_gen = ProfessionalInstructionGenerator(
                style=self.professional_style,
                font_size=32,
                position="bottom-center"
            )

    def _load_detections(self, detections_path: str):
        """
        Load object detections from Stage 2 for tracking.

        Args:
            detections_path: Path to detections JSON file
        """
        logger.info(f"Loading object detections from {detections_path}")

        with open(detections_path, 'r') as f:
            detections_data = json.load(f)

        self.detections = detections_data['detections']

        # Build index for fast frame lookup
        for frame_det in self.detections:
            frame_id = frame_det['frame_id']
            self.detection_index[frame_id] = frame_det['objects']

        logger.success(
            f"Loaded {len(self.detections)} frames with "
            f"{sum(len(f['objects']) for f in self.detections)} total detections"
        )

    def _find_object_in_frame(
        self,
        frame_id: int,
        target_object: str,
        class_name: str = None
    ) -> Tuple[int, int] | None:
        """
        Find object position in a specific frame.

        Args:
            frame_id: Frame number to search
            target_object: Object name from template (e.g., "green onions")
            class_name: YOLO class to search for (e.g., "bowl", "knife")

        Returns:
            tuple: (x, y) centroid position or None if not found
        """
        if not self.detections or frame_id not in self.detection_index:
            return None

        objects = self.detection_index[frame_id]

        # Try to find object by class name
        if class_name:
            for obj in objects:
                if obj['class_name'] == class_name:
                    # Use smoothed bbox if available, otherwise regular bbox
                    bbox = obj.get('smoothed_bbox', obj.get('bbox'))
                    if bbox:
                        # Return centroid
                        x1, y1, x2, y2 = bbox
                        return (int((x1 + x2) / 2), int((y1 + y2) / 2))

        # If not found by class, try to match any relevant object
        # (could enhance with fuzzy matching on object names)
        if objects:
            # Return first object as fallback
            obj = objects[0]
            bbox = obj.get('smoothed_bbox', obj.get('bbox'))
            if bbox:
                x1, y1, x2, y2 = bbox
                return (int((x1 + x2) / 2), int((y1 + y2) / 2))

        return None

    def _track_object_across_frames(
        self,
        start_frame: int,
        end_frame: int,
        target_object: str,
        class_name: str = None
    ) -> List[Tuple[int, int] | None]:
        """
        Track object position across a frame range.

        Args:
            start_frame: Starting frame number
            end_frame: Ending frame number
            target_object: Object name from template
            class_name: YOLO class to match

        Returns:
            list: List of (x, y) positions for each frame, None if object not visible
        """
        positions = []

        for frame_id in range(start_frame, end_frame):
            pos = self._find_object_in_frame(frame_id, target_object, class_name)
            positions.append(pos)

        return positions

    def _process_professional_mode(self) -> Dict[str, Any]:
        """
        Process overlays in professional mode (clean, minimal overlays only).

        Generates:
        - Professional step indicators (X / Y counter)
        - Professional instruction overlays (high-confidence only, ≥0.70)
        - NO arrows, callouts, or debug overlays

        Returns:
            dict: Overlay manifest with professional overlay tracks
        """
        logger.info(f"🎨 PROFESSIONAL MODE: Generating clean, minimal overlays")
        logger.info(f"   Style: {self.professional_style}")
        logger.info(f"   Confidence threshold: ≥0.70")

        overlay_tracks = {}
        total_steps = len(self.annotations)

        # Validate annotations for professional mode consistency
        approved_file = self.output_dir.parent / "approved_annotations.json"
        if not approved_file.exists():
            logger.warning("⚠️  No approved_annotations.json found!")
            logger.warning("   Annotations may vary between runs (VLM uses temperature=0.7)")
            logger.warning(f"   To lock annotations: video-annotator lock-annotations {self.video_path}")
        else:
            logger.success("✅ Using approved (locked) annotations - professional output will be consistent")

        # Generate step indicators for each annotation step
        for step_idx, annotation in enumerate(self.annotations):
            step_number = step_idx + 1
            step_title = annotation.get('title', f'Step {step_number}')
            start_frame = annotation.get('start_frame', 0)
            end_frame = annotation.get('end_frame', 100)
            duration_frames = end_frame - start_frame

            # Generate step indicator
            logger.info(f"   Generating step indicator: {step_number}/{total_steps} - {step_title}")

            step_frames = self.pro_step_gen.generate_step_indicator_sequence(
                step_number=step_number,
                total_steps=total_steps,
                step_title=step_title,
                duration_frames=duration_frames,
                image_size=(self.video_width, self.video_height),
                fade_in_frames=25,
                fade_out_frames=25
            )

            # Save step indicator frames
            overlay_id = f"pro_step_{step_number:03d}"
            overlay_dir = self.output_dir / overlay_id
            overlay_dir.mkdir(parents=True, exist_ok=True)

            frame_files = []
            for frame_offset, frame in enumerate(step_frames):
                frame_number = start_frame + frame_offset
                filename = f"{overlay_id}_frame_{frame_number:06d}.png"
                filepath = overlay_dir / filename

                # Convert numpy array to PIL Image and save
                img = Image.fromarray(frame)
                img.save(filepath)
                frame_files.append(str(filepath.relative_to(self.output_dir)))

            overlay_tracks[overlay_id] = {
                'type': 'professional_step_indicator',
                'start_frame': start_frame,
                'end_frame': end_frame,
                'files': frame_files,  # Changed from 'frames' to 'files' for Stage 5 compatibility
                'step_number': step_number,
                'total_steps': total_steps
            }

        # Generate instruction overlays for high-confidence annotations
        instruction_count = 0
        for step_idx, annotation in enumerate(self.annotations):
            step_confidence = annotation.get('confidence', 1.0)
            step_title = annotation.get('title', '')
            start_frame = annotation.get('start_frame', 0)
            end_frame = annotation.get('end_frame', 100)
            duration_frames = end_frame - start_frame

            # Filter by confidence (≥0.70)
            if step_confidence < 0.70:
                logger.debug(f"   Skipping low-confidence instruction: {step_title} (conf={step_confidence:.2f})")
                continue

            instruction_count += 1
            logger.info(f"   Generating instruction: {step_title} (conf={step_confidence:.2f})")

            instruction_frames = self.pro_instruction_gen.generate_instruction_sequence(
                message=step_title,
                duration_frames=duration_frames,
                image_size=(self.video_width, self.video_height),
                confidence=step_confidence,
                fade_in_frames=25,
                fade_out_frames=25,
                is_bold=False
            )

            # Save instruction frames
            overlay_id = f"pro_instruction_{instruction_count:03d}"
            overlay_dir = self.output_dir / overlay_id
            overlay_dir.mkdir(parents=True, exist_ok=True)

            frame_files = []
            for frame_offset, frame in enumerate(instruction_frames):
                frame_number = start_frame + frame_offset
                filename = f"{overlay_id}_frame_{frame_number:06d}.png"
                filepath = overlay_dir / filename

                # Convert numpy array to PIL Image and save
                img = Image.fromarray(frame)
                img.save(filepath)
                frame_files.append(str(filepath.relative_to(self.output_dir)))

            overlay_tracks[overlay_id] = {
                'type': 'professional_instruction',
                'start_frame': start_frame,
                'end_frame': end_frame,
                'files': frame_files,  # Changed from 'frames' to 'files' for Stage 5 compatibility
                'message': step_title,
                'confidence': step_confidence
            }

        logger.success(f"✅ Generated {len(overlay_tracks)} professional overlay tracks")
        logger.info(f"   - {total_steps} step indicators")
        logger.info(f"   - {instruction_count} instruction overlays (≥0.70 confidence)")

        # Create manifest
        manifest = {
            "video_path": self.video_path,
            "template_name": self.template_name,
            "video_size": (self.video_width, self.video_height),
            "total_frames": self.video_frame_count,
            "fps": self.video_fps,
            "overlay_tracks": overlay_tracks,
            "professional_mode": True,
            "professional_style": self.professional_style
        }

        # Validate frame coverage
        covered_frames = set()
        for track_id, track in overlay_tracks.items():
            start = track['start_frame']
            end = track['end_frame']
            covered_frames.update(range(start, end))

        total_frames = self.video_frame_count
        uncovered_frames = set(range(total_frames)) - covered_frames
        coverage_pct = (len(covered_frames) / total_frames * 100) if total_frames > 0 else 0

        logger.info(f"📊 Frame Coverage Analysis:")
        logger.info(f"   Total frames: {total_frames}")
        logger.info(f"   Covered frames: {len(covered_frames)} ({coverage_pct:.1f}%)")

        if uncovered_frames:
            gap_count = len(uncovered_frames)
            if gap_count <= 20:
                logger.warning(f"   ⚠️  {gap_count} frames without overlays: {sorted(list(uncovered_frames))[:20]}")
            else:
                logger.warning(f"   ⚠️  {gap_count} frames without overlays (showing first 20): {sorted(list(uncovered_frames))[:20]}...")
        else:
            logger.success("   ✅ 100% frame coverage - all frames have overlays")

        # Save manifest
        manifest_path = self.output_dir / "overlay_manifest.json"
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2)

        logger.success(f"Overlay manifest saved: {manifest_path}")

        logger.info("=" * 70)
        logger.success("Professional Mode Overlay Generation Complete")
        logger.info("=" * 70)

        return manifest

    def process(self) -> Dict[str, Any]:
        """
        Run complete overlay generation pipeline.

        Returns:
            dict: Overlay manifest with frame-to-file mappings

        Example:
            >>> manifest = pipeline.process()
            >>> print(manifest.keys())
            dict_keys(['overlays', 'total_frames', 'video_size'])
        """
        logger.info("=" * 70)
        logger.info("Starting Overlay Generation Pipeline")
        logger.info("=" * 70)

        # Use professional mode if enabled
        if self.professional_mode:
            return self._process_professional_mode()

        # Otherwise, use standard mode

        # Collect all overlays from all steps
        all_overlays = []
        for annotation in self.annotations:
            all_overlays.extend(annotation.get('overlays', []))

        # Include top-level predictive overlays (NEXTGEN feature)
        # These are VLM-generated overlays not tied to specific steps
        step_based_count = len(all_overlays)

        # Assign overlay_ids and normalize timing for predictive overlays
        for i, overlay_spec in enumerate(self.predictive_overlays):
            if 'overlay_id' not in overlay_spec:
                # Generate ID based on type and index
                overlay_type = overlay_spec.get('type', 'unknown')
                overlay_spec['overlay_id'] = f"predictive_{overlay_type}_{i:03d}"

            # Convert trigger_frame + duration to start_frame/end_frame
            if 'trigger_frame' in overlay_spec and 'start_frame' not in overlay_spec:
                trigger = overlay_spec['trigger_frame']
                overlay_spec['start_frame'] = trigger

                # Calculate end_frame based on duration
                if 'duration_frames' in overlay_spec:
                    overlay_spec['end_frame'] = trigger + overlay_spec['duration_frames']
                elif overlay_spec.get('duration') == 'phase_based':
                    # Phase-based: show for ~3 seconds based on actual FPS
                    overlay_spec['end_frame'] = trigger + int(round(self.video_fps * 3.0))
                else:
                    # Default: 2 seconds using the actual FPS
                    overlay_spec['end_frame'] = trigger + int(round(self.video_fps * 2.0))

        all_overlays.extend(self.predictive_overlays)

        logger.info(f"Total overlays to generate: {len(all_overlays)}")
        logger.info(f"  - Step-based overlays: {step_based_count}")
        logger.info(f"  - Predictive overlays: {len(self.predictive_overlays)}")

        # Generate each overlay
        overlay_tracks = {}

        for i, overlay_spec in enumerate(progress_bar(
            all_overlays,
            desc="Generating overlays"
        )):
            logger.debug(f"Processing overlay {i+1}/{len(all_overlays)}: {overlay_spec.get('overlay_id')}")

            overlay_type = overlay_spec.get('type')

            if overlay_type == 'arrow':
                track = self._generate_arrow_overlay(overlay_spec)
            elif overlay_type == 'callout':
                track = self._generate_callout_overlay(overlay_spec)
            elif overlay_type == 'step_counter':
                track = self._generate_step_counter(overlay_spec)
            elif overlay_type == 'highlight_box':
                track = self._generate_highlight_box(overlay_spec)
            elif overlay_type == 'safety_warning':
                track = self._generate_safety_warning(overlay_spec)
            elif overlay_type == 'progress_bar':
                track = self._generate_progress_bar(overlay_spec)
            # NEXTGEN predictive overlays
            elif overlay_type == 'next_step_hint':
                track = self._generate_next_step_hint(overlay_spec)
            elif overlay_type == 'preemptive_warning':
                track = self._generate_preemptive_warning(overlay_spec)
            elif overlay_type == 'skill_indicator':
                track = self._generate_skill_indicator(overlay_spec)
            elif overlay_type == 'technique_highlight':
                track = self._generate_technique_highlight(overlay_spec)
            else:
                logger.warning(f"Unknown overlay type: {overlay_type}")
                continue

            if track:
                overlay_tracks[overlay_spec['overlay_id']] = track

        logger.success(f"Generated {len(overlay_tracks)} overlay tracks")

        # Create manifest
        manifest = {
            "video_path": self.video_path,
            "template_name": self.template_name,
            "video_size": (self.video_width, self.video_height),
            "total_frames": self.video_frame_count,
            "fps": self.video_fps,
            "overlay_tracks": overlay_tracks
        }

        # Save manifest
        manifest_path = self.output_dir / "overlay_manifest.json"
        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2)

        logger.success(f"Overlay manifest saved: {manifest_path}")

        logger.info("=" * 70)
        logger.success("Overlay Generation Pipeline Complete")
        logger.info("=" * 70)

        return manifest

    def _generate_arrow_overlay(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate arrow overlay PNG sequence with object tracking.

        Args:
            spec: Arrow overlay specification with optional target_object

        Returns:
            dict: Overlay track info with file paths
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        duration = end_frame - start_frame

        target_object = spec.get('target_object', None)
        target_class = spec.get('target_class', None)
        arrow_color = spec.get('arrow_color')

        # Try to find object position using tracking
        tracked_position = None
        if self.detections and target_object:
            # Find object at middle frame for target position
            mid_frame = (start_frame + end_frame) // 2
            tracked_position = self._find_object_in_frame(
                mid_frame,
                target_object,
                target_class
            )

            if tracked_position:
                logger.debug(
                    f"Tracked '{target_object}' to position {tracked_position} "
                    f"at frame {mid_frame}"
                )
            else:
                logger.warning(
                    f"Could not track '{target_object}' - using fallback position"
                )

        # Determine arrow start and end positions
        if tracked_position:
            # Arrow points TO the tracked object
            end_pos = tracked_position

            # Start position: offset from object (arrow comes from side)
            offset_x = -200  # Offset to the left
            offset_y = -100  # Offset upward
            start_pos = (
                max(50, end_pos[0] + offset_x),
                max(50, end_pos[1] + offset_y)
            )
        else:
            # Fallback to reasonable default positions
            start_pos = (self.video_width // 4, self.video_height // 3)
            end_pos = (self.video_width // 2, self.video_height // 2)

        logger.debug(f"Generating arrow: {start_pos} → {end_pos}, {duration} frames")

        # Generate arrow sequence
        arrow_frames = self.arrow_gen.generate_arrow_sequence(
            start_pos=start_pos,
            end_pos=end_pos,
            duration_frames=duration,
            image_size=(self.video_width, self.video_height),
            animation=spec.get('animation', 'bezier_ease_in_out'),
            color=arrow_color
        )

        # Save frames
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for i, frame in enumerate(arrow_frames):
            frame_num = start_frame + i
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            # Save as PNG
            img = Image.fromarray(frame)
            img.save(filepath)

            frame_files.append(str(filepath))

        return {
            "type": "arrow",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir),
            "tracked": tracked_position is not None,
            "target_object": target_object
        }

    def _generate_callout_overlay(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate callout overlay (static or sequence).

        Args:
            spec: Callout overlay specification

        Returns:
            dict: Overlay track info
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        text = spec.get('text', 'Label')

        # Position (for now, centered - in full implementation from tracking)
        position = (self.video_width // 2, self.video_height // 3)

        logger.debug(f"Generating callout: '{text}' at {position}")

        # Generate callout image
        callout_img = self.callout_gen.generate_callout(
            text=text,
            position=position,
            image_size=(self.video_width, self.video_height),
            style=spec.get('style', 'rounded_rectangle')
        )

        # Save callout (same image for all frames)
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for frame_num in range(start_frame, end_frame + 1):
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            # Save as PNG
            img = Image.fromarray(callout_img)
            img.save(filepath)

            frame_files.append(str(filepath))

        return {
            "type": "callout",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir)
        }

    def _generate_step_counter(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate step counter overlay.

        Args:
            spec: Step counter specification

        Returns:
            dict: Overlay track info
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        text = spec.get('text', 'Step 1/4')
        position_str = spec.get('position', 'top_right')

        # Map position string to coordinates
        position_map = {
            'top_left': (100, 50),
            'top_right': (self.video_width - 200, 50),
            'bottom_left': (100, self.video_height - 100),
            'bottom_right': (self.video_width - 200, self.video_height - 100)
        }

        position = position_map.get(position_str, (self.video_width - 200, 50))

        logger.debug(f"Generating step counter: '{text}' at {position_str}")

        # Generate step counter using callout generator
        counter_img = self.callout_gen.generate_callout(
            text=text,
            position=position,
            image_size=(self.video_width, self.video_height),
            style='rounded_rectangle'
        )

        # Save counter (same image for all frames)
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for frame_num in range(start_frame, end_frame + 1):
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            # Save as PNG
            img = Image.fromarray(counter_img)
            img.save(filepath)

            frame_files.append(str(filepath))

        return {
            "type": "step_counter",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir)
        }

    def _generate_highlight_box(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate highlight box overlay that tracks a detected object.

        Args:
            spec: Highlight box specification with target_object

        Returns:
            dict: Overlay track info with file paths
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        target_object = spec.get('target_object', None)
        target_class = spec.get('target_class', None)
        color = spec.get('color', '#FFC107')  # Amber by default
        thickness = spec.get('thickness', 4)
        pulse = spec.get('pulse', True)  # Animated pulsing effect
        label = spec.get('label', None)

        logger.debug(f"Generating highlight box: target='{target_object}' frames {start_frame}-{end_frame}")

        if not self.detections:
            logger.warning(f"No detections available for highlight box '{overlay_id}' - skipping")
            return None

        # Convert hex color to RGB
        color_rgb = tuple(int(color.lstrip('#')[i:i+2], 16) for i in (0, 2, 4))

        # Create overlay directory
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        tracked_count = 0

        for frame_num in range(start_frame, end_frame + 1):
            # Find object in this frame
            obj_info = self._find_object_bbox_in_frame(
                frame_num,
                target_object,
                target_class
            )

            # Create blank transparent image
            img = np.zeros((self.video_height, self.video_width, 4), dtype=np.uint8)

            if obj_info:
                bbox, class_name, conf = obj_info
                x1, y1, x2, y2 = [int(v) for v in bbox]

                # Calculate pulse effect
                if pulse:
                    progress = (frame_num - start_frame) / (end_frame - start_frame)
                    pulse_factor = 0.8 + 0.2 * abs(np.sin(progress * 4 * np.pi))
                    curr_thickness = int(thickness * pulse_factor)
                    curr_alpha = int(200 * pulse_factor)
                else:
                    curr_thickness = thickness
                    curr_alpha = 200

                # Draw highlight box
                color_rgba = (*color_rgb, curr_alpha)
                cv2.rectangle(img, (x1, y1), (x2, y2), color_rgba, curr_thickness)

                # Add corner accents (short lines at corners)
                corner_len = 20
                cv2.line(img, (x1, y1), (x1 + corner_len, y1), color_rgba, curr_thickness + 2)
                cv2.line(img, (x1, y1), (x1, y1 + corner_len), color_rgba, curr_thickness + 2)
                cv2.line(img, (x2, y1), (x2 - corner_len, y1), color_rgba, curr_thickness + 2)
                cv2.line(img, (x2, y1), (x2, y1 + corner_len), color_rgba, curr_thickness + 2)
                cv2.line(img, (x1, y2), (x1 + corner_len, y2), color_rgba, curr_thickness + 2)
                cv2.line(img, (x1, y2), (x1, y2 - corner_len), color_rgba, curr_thickness + 2)
                cv2.line(img, (x2, y2), (x2 - corner_len, y2), color_rgba, curr_thickness + 2)
                cv2.line(img, (x2, y2), (x2, y2 - corner_len), color_rgba, curr_thickness + 2)

                # Add label if specified
                if label:
                    label_text = f"{label} ({conf:.0%})"
                    font = cv2.FONT_HERSHEY_SIMPLEX
                    font_scale = 0.6
                    label_thickness = 2

                    # Get text size
                    (text_width, text_height), baseline = cv2.getTextSize(
                        label_text, font, font_scale, label_thickness
                    )

                    # Draw label background
                    label_y = y1 - 10
                    if label_y < text_height + 10:
                        label_y = y1 + text_height + 10

                    cv2.rectangle(
                        img,
                        (x1, label_y - text_height - 5),
                        (x1 + text_width + 10, label_y + 5),
                        (*color_rgb, curr_alpha),
                        -1
                    )

                    # Draw label text
                    cv2.putText(
                        img,
                        label_text,
                        (x1 + 5, label_y),
                        font,
                        font_scale,
                        (255, 255, 255, curr_alpha),
                        label_thickness
                    )

                tracked_count += 1

            # Save frame
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename
            img_pil = Image.fromarray(img)
            img_pil.save(filepath)
            frame_files.append(str(filepath))

        if tracked_count > 0:
            logger.success(
                f"Highlight box tracked '{target_object}' in {tracked_count}/{end_frame - start_frame + 1} frames"
            )
        else:
            logger.warning(
                f"Highlight box could not track '{target_object}' in any frames"
            )

        return {
            "type": "highlight_box",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir),
            "tracked": tracked_count > 0,
            "target_object": target_object,
            "frames_tracked": tracked_count
        }

    def _find_object_bbox_in_frame(
        self,
        frame_id: int,
        target_object: str,
        class_name: str = None
    ) -> tuple | None:
        """
        Find object bounding box in a specific frame.

        Returns:
            tuple: (bbox, class_name, confidence) or None if not found
        """
        if not self.detections or frame_id not in self.detection_index:
            return None

        objects = self.detection_index[frame_id]

        # Try to find object by class name
        if class_name:
            for obj in objects:
                if obj['class_name'] == class_name:
                    bbox = obj.get('smoothed_bbox', obj.get('bbox'))
                    if bbox:
                        return (bbox, obj['class_name'], obj['confidence'])

        # Fallback to first object
        if objects:
            obj = objects[0]
            bbox = obj.get('smoothed_bbox', obj.get('bbox'))
            if bbox:
                return (bbox, obj['class_name'], obj['confidence'])

        return None

    def _generate_safety_warning(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate safety warning overlay near dangerous objects.

        Args:
            spec: Safety warning specification with danger_type and target_object

        Returns:
            dict: Overlay track info with file paths
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        danger_type = spec.get('danger_type', 'caution')  # caution, sharp, hot, electrical
        target_object = spec.get('target_object', None)
        target_class = spec.get('target_class', None)
        warning_text = spec.get('warning_text', 'CAUTION')
        position = spec.get('position', 'auto')  # auto, top, bottom, left, right

        logger.debug(f"Generating safety warning: '{warning_text}' for '{target_object}' frames {start_frame}-{end_frame}")

        if not self.detections:
            logger.warning(f"No detections available for safety warning '{overlay_id}' - using static position")
            target_object = None

        # Danger type colors and icons
        danger_config = {
            'caution': {'color': (255, 193, 7), 'symbol': '⚠'},      # Amber
            'sharp': {'color': (244, 67, 54), 'symbol': '⚠'},        # Red
            'hot': {'color': (255, 87, 34), 'symbol': '🔥'},         # Deep Orange
            'electrical': {'color': (255, 235, 59), 'symbol': '⚡'}, # Yellow
            'chemical': {'color': (156, 39, 176), 'symbol': '☠'},   # Purple
        }

        config = danger_config.get(danger_type, danger_config['caution'])
        color = config['color']
        symbol = config['symbol']

        # Create overlay directory
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        tracked_count = 0

        for frame_num in range(start_frame, end_frame + 1):
            # Create blank transparent image
            img = np.zeros((self.video_height, self.video_width, 4), dtype=np.uint8)

            # Find warning position
            if target_object and self.detections:
                obj_info = self._find_object_bbox_in_frame(
                    frame_num, target_object, target_class
                )

                if obj_info:
                    bbox, class_name, conf = obj_info
                    x1, y1, x2, y2 = [int(v) for v in bbox]

                    # Position warning based on specification
                    if position == 'auto':
                        # Place above and to the right of object
                        warning_x = min(x2 + 20, self.video_width - 250)
                        warning_y = max(y1 - 80, 80)
                    elif position == 'top':
                        warning_x = (x1 + x2) // 2 - 100
                        warning_y = max(y1 - 80, 80)
                    elif position == 'bottom':
                        warning_x = (x1 + x2) // 2 - 100
                        warning_y = min(y2 + 20, self.video_height - 80)
                    elif position == 'left':
                        warning_x = max(x1 - 220, 20)
                        warning_y = (y1 + y2) // 2 - 30
                    elif position == 'right':
                        warning_x = min(x2 + 20, self.video_width - 250)
                        warning_y = (y1 + y2) // 2 - 30
                    else:
                        warning_x = min(x2 + 20, self.video_width - 250)
                        warning_y = max(y1 - 80, 80)

                    tracked_count += 1
                else:
                    # Object not detected, use default position
                    warning_x = self.video_width - 250
                    warning_y = 80
            else:
                # No tracking, use static position
                warning_x = self.video_width - 250
                warning_y = 80

            # Calculate pulse animation
            progress = (frame_num - start_frame) / max(1, (end_frame - start_frame))
            pulse_factor = 0.7 + 0.3 * abs(np.sin(progress * 6 * np.pi))  # Faster pulse
            curr_alpha = int(255 * pulse_factor)

            # Draw warning background (rounded rectangle)
            padding = 15
            text_width = 180
            text_height = 50

            # Background with alpha
            overlay = img.copy()
            cv2.rectangle(
                overlay,
                (warning_x, warning_y),
                (warning_x + text_width, warning_y + text_height),
                (*color, 220),
                -1
            )
            # Add rounded corners effect with circles
            corner_radius = 10
            cv2.circle(overlay, (warning_x + corner_radius, warning_y + corner_radius), corner_radius, (*color, 220), -1)
            cv2.circle(overlay, (warning_x + text_width - corner_radius, warning_y + corner_radius), corner_radius, (*color, 220), -1)
            cv2.circle(overlay, (warning_x + corner_radius, warning_y + text_height - corner_radius), corner_radius, (*color, 220), -1)
            cv2.circle(overlay, (warning_x + text_width - corner_radius, warning_y + text_height - corner_radius), corner_radius, (*color, 220), -1)

            # Blend with alpha
            img = cv2.addWeighted(overlay, pulse_factor, img, 1 - pulse_factor, 0)

            # Draw border
            cv2.rectangle(
                img,
                (warning_x, warning_y),
                (warning_x + text_width, warning_y + text_height),
                (255, 255, 255, curr_alpha),
                3
            )

            # Draw warning symbol
            symbol_font = cv2.FONT_HERSHEY_SIMPLEX
            symbol_scale = 1.2
            symbol_thickness = 2
            (sym_w, sym_h), _ = cv2.getTextSize(symbol, symbol_font, symbol_scale, symbol_thickness)
            cv2.putText(
                img,
                symbol,
                (warning_x + 15, warning_y + 35),
                symbol_font,
                symbol_scale,
                (255, 255, 255, curr_alpha),
                symbol_thickness
            )

            # Draw warning text
            text_font = cv2.FONT_HERSHEY_SIMPLEX
            text_scale = 0.6
            text_thickness = 2
            cv2.putText(
                img,
                warning_text,
                (warning_x + 50, warning_y + 35),
                text_font,
                text_scale,
                (255, 255, 255, curr_alpha),
                text_thickness
            )

            # Save frame
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename
            img_pil = Image.fromarray(img)
            img_pil.save(filepath)
            frame_files.append(str(filepath))

        if tracked_count > 0:
            logger.success(
                f"Safety warning tracked '{target_object}' in {tracked_count}/{end_frame - start_frame + 1} frames"
            )
        else:
            logger.info(
                f"Safety warning using static position (no tracking)"
            )

        return {
            "type": "safety_warning",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir),
            "tracked": tracked_count > 0,
            "target_object": target_object,
            "danger_type": danger_type,
            "frames_tracked": tracked_count
        }

    def _generate_progress_bar(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate enhanced progress bar overlay with visual feedback.

        Args:
            spec: Progress bar specification with position and style

        Returns:
            dict: Overlay track info with file paths
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        position = spec.get('position', 'bottom')  # top, bottom
        style = spec.get('style', 'modern')  # modern, minimal, gradient
        show_time = spec.get('show_time', True)
        show_percentage = spec.get('show_percentage', True)
        color = spec.get('color', '#4CAF50')  # Green by default
        height = spec.get('height', 8)

        logger.debug(f"Generating progress bar: style='{style}' position='{position}' frames {start_frame}-{end_frame}")

        # Convert hex color to RGB
        color_rgb = tuple(int(color.lstrip('#')[i:i+2], 16) for i in (0, 2, 4))

        # Create overlay directory
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        total_frames = end_frame - start_frame + 1

        for frame_num in range(start_frame, end_frame + 1):
            # Create blank transparent image
            img = np.zeros((self.video_height, self.video_width, 4), dtype=np.uint8)

            # Calculate progress
            progress = (frame_num - start_frame) / max(1, total_frames - 1)

            # Position settings
            if position == 'bottom':
                bar_y = self.video_height - 60
                text_y = bar_y - 10
            else:  # top
                bar_y = 60
                text_y = bar_y + height + 25

            # Bar dimensions
            bar_width = self.video_width - 100
            bar_x = 50
            filled_width = int(bar_width * progress)

            if style == 'modern':
                # Background bar (semi-transparent gray)
                cv2.rectangle(
                    img,
                    (bar_x, bar_y),
                    (bar_x + bar_width, bar_y + height),
                    (100, 100, 100, 150),
                    -1
                )

                # Progress fill with gradient effect
                for i in range(filled_width):
                    gradient_factor = 0.7 + 0.3 * (i / max(1, filled_width))
                    fill_color = tuple(int(c * gradient_factor) for c in color_rgb) + (255,)
                    cv2.line(
                        img,
                        (bar_x + i, bar_y),
                        (bar_x + i, bar_y + height),
                        fill_color,
                        1
                    )

                # Progress indicator circle (playhead)
                if filled_width > 0:
                    circle_x = bar_x + filled_width
                    circle_y = bar_y + height // 2
                    # Outer glow
                    cv2.circle(img, (circle_x, circle_y), 12, (*color_rgb, 100), -1)
                    # Main circle
                    cv2.circle(img, (circle_x, circle_y), 8, (*color_rgb, 255), -1)
                    # Inner highlight
                    cv2.circle(img, (circle_x, circle_y), 4, (255, 255, 255, 200), -1)

            elif style == 'minimal':
                # Simple thin bar
                cv2.rectangle(
                    img,
                    (bar_x, bar_y),
                    (bar_x + filled_width, bar_y + height),
                    (*color_rgb, 220),
                    -1
                )

            elif style == 'gradient':
                # Rainbow gradient progress
                for i in range(filled_width):
                    hue = int(180 * (i / max(1, bar_width)))  # Red to Blue
                    color_grad = cv2.cvtColor(
                        np.uint8([[[hue, 255, 255]]]),
                        cv2.COLOR_HSV2RGB
                    )[0][0]
                    cv2.line(
                        img,
                        (bar_x + i, bar_y),
                        (bar_x + i, bar_y + height),
                        (*color_grad.tolist(), 255),
                        1
                    )

            # Add text overlays
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.5
            font_thickness = 2

            if show_percentage:
                pct_text = f"{int(progress * 100)}%"
                (text_w, text_h), _ = cv2.getTextSize(pct_text, font, font_scale, font_thickness)
                text_x = bar_x + bar_width + 15
                # Text shadow
                cv2.putText(
                    img,
                    pct_text,
                    (text_x + 1, bar_y + height // 2 + text_h // 2 + 1),
                    font,
                    font_scale,
                    (0, 0, 0, 180),
                    font_thickness
                )
                # Main text
                cv2.putText(
                    img,
                    pct_text,
                    (text_x, bar_y + height // 2 + text_h // 2),
                    font,
                    font_scale,
                    (255, 255, 255, 255),
                    font_thickness
                )

            if show_time:
                # Calculate time
                current_time = (frame_num - start_frame) / self.video_fps
                total_time = total_frames / self.video_fps
                time_text = f"{int(current_time)}s / {int(total_time)}s"
                (text_w, text_h), _ = cv2.getTextSize(time_text, font, font_scale, font_thickness)
                time_x = bar_x
                time_y = text_y if position == 'bottom' else text_y
                # Text shadow
                cv2.putText(
                    img,
                    time_text,
                    (time_x + 1, time_y + 1),
                    font,
                    font_scale,
                    (0, 0, 0, 180),
                    font_thickness
                )
                # Main text
                cv2.putText(
                    img,
                    time_text,
                    (time_x, time_y),
                    font,
                    font_scale,
                    (255, 255, 255, 255),
                    font_thickness
                )

            # Save frame
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename
            img_pil = Image.fromarray(img)
            img_pil.save(filepath)
            frame_files.append(str(filepath))

        logger.success(f"Progress bar generated: {total_frames} frames, {style} style")

        return {
            "type": "progress_bar",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir),
            "style": style,
            "position": position
        }

    def _generate_next_step_hint(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate next-step hint overlay (NEXTGEN predictive feature).

        Args:
            spec: Next-step hint specification with message and timing

        Returns:
            dict: Overlay track info with file paths
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        message = spec.get('message', 'Next: Upcoming action')
        duration = end_frame - start_frame

        logger.debug(f"Generating next-step hint: '{message}' frames {start_frame}-{end_frame}")

        # Generate animated hint sequence with fade-in/out
        hint_frames = self.next_step_gen.generate_hint_sequence(
            message=message,
            duration_frames=duration,
            image_size=(self.video_width, self.video_height),
            fade_in_frames=10,
            fade_out_frames=10
        )

        # Save frames
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for i, frame in enumerate(hint_frames):
            frame_num = start_frame + i
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            img = Image.fromarray(frame)
            img.save(filepath)
            frame_files.append(str(filepath))

        logger.success(f"Next-step hint generated: {len(frame_files)} frames")

        return {
            "type": "next_step_hint",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir),
            "message": message,
            "layer": spec.get('layer', 2),  # Informational - middle layer
            "position": spec.get('position', 'top-center')
        }

    def _generate_preemptive_warning(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate pre-emptive warning overlay (NEXTGEN predictive feature).

        Args:
            spec: Pre-emptive warning specification with hazard type, severity, and countdown

        Returns:
            dict: Overlay track info with file paths
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        hazard_type = spec.get('hazard_type', 'other')
        message = spec.get('message', 'Warning')
        severity = spec.get('severity', 'moderate')
        countdown_from = spec.get('countdown_from', 3.0)
        duration = end_frame - start_frame

        logger.debug(
            f"Generating pre-emptive warning: {hazard_type} ({severity}), "
            f"'{message}' frames {start_frame}-{end_frame}"
        )

        # Generate animated warning sequence with pulsing and countdown
        warning_frames = self.warning_gen.generate_warning_sequence(
            hazard_type=hazard_type,
            message=message,
            severity=severity,
            duration_frames=duration,
            countdown_from=countdown_from,
            image_size=(self.video_width, self.video_height)
        )

        # Save frames
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for i, frame in enumerate(warning_frames):
            frame_num = start_frame + i
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            img = Image.fromarray(frame)
            img.save(filepath)
            frame_files.append(str(filepath))

        logger.success(f"Pre-emptive warning generated: {len(frame_files)} frames, {hazard_type} hazard")

        return {
            "type": "preemptive_warning",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir),
            "hazard_type": hazard_type,
            "severity": severity,
            "message": message,
            "layer": spec.get('layer', 3),  # Critical - top layer priority
            "position": spec.get('position', 'top-center')
        }

    def _generate_skill_indicator(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate skill level indicator badge overlay (NEXTGEN adaptive feature).

        Args:
            spec: Skill indicator specification with difficulty level

        Returns:
            dict: Overlay track info with file paths
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        difficulty_level = spec.get('difficulty_level', 'intermediate')

        logger.debug(f"Generating skill indicator: {difficulty_level}, frames {start_frame}-{end_frame}")

        # Generate skill badge (static for entire duration)
        badge_img = self.skill_indicator_gen.generate_skill_badge(
            difficulty_level=difficulty_level,
            image_size=(self.video_width, self.video_height),
            fade_alpha=1.0
        )

        # Save badge for all frames
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for frame_num in range(start_frame, end_frame + 1):
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            img = Image.fromarray(badge_img)
            img.save(filepath)
            frame_files.append(str(filepath))

        logger.success(f"Skill indicator generated: {len(frame_files)} frames, {difficulty_level} level")

        return {
            "type": "skill_indicator",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir),
            "difficulty_level": difficulty_level
        }

    def _generate_technique_highlight(self, spec: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate technique highlight (pro tip) overlay (NEXTGEN adaptive feature).
        Enhanced to support detailed coaching with practical benefits and professional context.

        Args:
            spec: Technique highlight specification with:
                - instruction: Main coaching text (or tip_text for legacy)
                - practical_benefit: What outcome this provides (optional)
                - professional_context: How/why experts do this (optional)
                - technique_type: Type of technique (hand_grip, tool_angle, etc.)
                - phase: Action phase (setup, execution, completion)
                - skill_level: Difficulty level

        Returns:
            dict: Overlay track info with file paths
        """
        overlay_id = spec['overlay_id']
        start_frame = spec['start_frame']
        end_frame = spec['end_frame']
        skill_level = spec.get('skill_level', 'intermediate')
        duration = end_frame - start_frame

        # Build rich coaching text from new fields (or fall back to legacy tip_text)
        if 'instruction' in spec:
            # New format: instruction + practical_benefit + professional_context
            coaching_text = spec['instruction']

            # Optionally append practical benefit and professional context
            # if present (commented out to keep callout concise - can be enabled if desired)
            # practical = spec.get('practical_benefit', '')
            # professional = spec.get('professional_context', '')
            # if practical:
            #     coaching_text += f" ({practical})"
            # if professional:
            #     coaching_text += f" - {professional}"

            tip_text = f"Pro Tip: {coaching_text}"
        else:
            # Legacy format
            tip_text = spec.get('tip_text', 'Pro Tip: Advanced technique')

        logger.debug(
            f"Generating technique highlight: '{tip_text[:50]}...', "
            f"type={spec.get('technique_type', 'N/A')}, "
            f"phase={spec.get('phase', 'N/A')}, "
            f"skill_level={skill_level}, frames {start_frame}-{end_frame}"
        )

        # Get assigned position (from layout manager) or use default
        position = spec.get('position', 'bottom-center')

        logger.debug(f"Using position: {position}")

        # Generate animated technique highlight sequence
        # Note: Auto-hides for beginner skill level
        highlight_frames = self.technique_gen.generate_highlight_sequence(
            tip_text=tip_text,
            duration_frames=duration,
            image_size=(self.video_width, self.video_height),
            fade_in_frames=10,
            fade_out_frames=10,
            position=position,
            skill_level=skill_level
        )

        # Save frames
        overlay_dir = self.output_dir / overlay_id
        overlay_dir.mkdir(exist_ok=True)

        frame_files = []
        for i, frame in enumerate(highlight_frames):
            frame_num = start_frame + i
            filename = f"{overlay_id}_frame_{frame_num:06d}.png"
            filepath = overlay_dir / filename

            img = Image.fromarray(frame)
            img.save(filepath)
            frame_files.append(str(filepath))

        if skill_level == "beginner":
            logger.info(f"Technique highlight hidden for beginner level: {len(frame_files)} transparent frames")
        else:
            logger.success(f"Technique highlight generated: {len(frame_files)} frames, {skill_level} level")

        return {
            "type": "technique_highlight",
            "start_frame": start_frame,
            "end_frame": end_frame,
            "files": frame_files,
            "directory": str(overlay_dir),
            "tip_text": tip_text,
            "skill_level": skill_level,
            "visible": skill_level != "beginner",
            "layer": spec.get('layer', 2),  # Z-order layer for rendering priority
            "position": position  # Store position for reference
        }


if __name__ == "__main__":
    """
    Validation: Test overlay generation pipeline with mock data.
    """
    import sys
    import subprocess
    import shutil
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Stage 4: Overlay Generation Pipeline Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    # Create test directory
    test_dir = Path("test_stage4_output")
    test_dir.mkdir(exist_ok=True)

    try:
        # Test 1: Create test video
        total_tests += 1
        logger.info("\n[Test 1] Creating test video...")

        test_video = test_dir / "test.mp4"

        cmd = [
            'ffmpeg', '-y', '-f', 'lavfi',
            '-i', 'testsrc=duration=1:size=640x480:rate=30',
            '-c:v', 'libx264', '-preset', 'ultrafast',
            str(test_video)
        ]

        result = subprocess.run(cmd, capture_output=True)

        if result.returncode != 0:
            all_validation_failures.append("Test 1: Failed to create test video")
        else:
            logger.success(f"✓ Created test video: {test_video}")

        # Test 2: Create mock annotations
        total_tests += 1
        logger.info("\n[Test 2] Creating mock annotations...")

        mock_annotations = {
            "video_path": str(test_video),
            "template_name": "test_template",
            "annotations": [
                {
                    "step_id": 1,
                    "title": "Test Step",
                    "start_frame": 0,
                    "end_frame": 30,
                    "overlays": [
                        {
                            "overlay_id": "arrow_001",
                            "type": "arrow",
                            "start_frame": 5,
                            "end_frame": 20,
                            "animation": "bezier_ease_in_out"
                        },
                        {
                            "overlay_id": "callout_001",
                            "type": "callout",
                            "start_frame": 10,
                            "end_frame": 25,
                            "text": "Test callout",
                            "style": "rounded_rectangle"
                        },
                        {
                            "overlay_id": "counter_001",
                            "type": "step_counter",
                            "start_frame": 0,
                            "end_frame": 30,
                            "text": "Step 1/1",
                            "position": "top_right"
                        }
                    ]
                }
            ]
        }

        annotations_path = test_dir / "test_annotations.json"
        with open(annotations_path, 'w') as f:
            json.dump(mock_annotations, f)

        logger.success("✓ Created mock annotations")

        # Test 3: Initialize pipeline
        total_tests += 1
        logger.info("\n[Test 3] Initializing overlay generation pipeline...")

        try:
            pipeline = OverlayGenerationPipeline(
                video_path=str(test_video),
                annotations_path=str(annotations_path),
                output_dir=test_dir / "overlays"
            )

            logger.success("✓ Pipeline initialized")
            logger.info(f"  Video: {pipeline.video_width}x{pipeline.video_height}")
            logger.info(f"  Steps: {len(pipeline.annotations)}")

        except Exception as e:
            all_validation_failures.append(f"Test 3: Pipeline init failed: {e}")

        # Test 4: Generate overlays
        if not all_validation_failures:
            total_tests += 1
            logger.info("\n[Test 4] Generating overlays...")

            try:
                manifest = pipeline.process()

                if 'overlay_tracks' not in manifest:
                    all_validation_failures.append(
                        "Test 4: Manifest missing 'overlay_tracks'"
                    )
                elif len(manifest['overlay_tracks']) != 3:  # arrow + callout + counter
                    all_validation_failures.append(
                        f"Test 4: Expected 3 overlay tracks, got {len(manifest['overlay_tracks'])}"
                    )
                else:
                    logger.success(f"✓ Generated {len(manifest['overlay_tracks'])} overlay tracks")

                    # Check manifest file
                    manifest_file = test_dir / "overlays" / "overlay_manifest.json"
                    if not manifest_file.exists():
                        all_validation_failures.append(
                            "Test 4: Manifest file not created"
                        )
                    else:
                        logger.info(f"  Manifest saved: {manifest_file}")

            except Exception as e:
                all_validation_failures.append(f"Test 4: Overlay generation failed: {e}")

        # Test 5: Verify overlay files exist
        if not all_validation_failures:
            total_tests += 1
            logger.info("\n[Test 5] Verifying overlay files...")

            overlays_dir = test_dir / "overlays"

            # Check arrow directory
            arrow_dir = overlays_dir / "arrow_001"
            if not arrow_dir.exists():
                all_validation_failures.append("Test 5: Arrow directory not created")
            else:
                arrow_files = list(arrow_dir.glob("*.png"))
                expected_arrow_files = 20 - 5  # frames 5-20
                if len(arrow_files) != expected_arrow_files:
                    all_validation_failures.append(
                        f"Test 5: Expected {expected_arrow_files} arrow files, got {len(arrow_files)}"
                    )
                else:
                    logger.success(f"✓ Arrow overlay: {len(arrow_files)} PNG files")

            # Check callout directory
            callout_dir = overlays_dir / "callout_001"
            if not callout_dir.exists():
                all_validation_failures.append("Test 5: Callout directory not created")
            else:
                callout_files = list(callout_dir.glob("*.png"))
                expected_callout_files = 25 - 10 + 1  # frames 10-25 inclusive
                if len(callout_files) != expected_callout_files:
                    all_validation_failures.append(
                        f"Test 5: Expected {expected_callout_files} callout files, got {len(callout_files)}"
                    )
                else:
                    logger.success(f"✓ Callout overlay: {len(callout_files)} PNG files")

            # Check counter directory
            counter_dir = overlays_dir / "counter_001"
            if not counter_dir.exists():
                all_validation_failures.append("Test 5: Counter directory not created")
            else:
                counter_files = list(counter_dir.glob("*.png"))
                expected_counter_files = 30 - 0 + 1  # frames 0-30 inclusive
                if len(counter_files) != expected_counter_files:
                    all_validation_failures.append(
                        f"Test 5: Expected {expected_counter_files} counter files, got {len(counter_files)}"
                    )
                else:
                    logger.success(f"✓ Step counter: {len(counter_files)} PNG files")

    except Exception as e:
        all_validation_failures.append(f"Unexpected error: {e}")
        logger.exception("Validation encountered an exception")

    finally:
        # Cleanup
        logger.info("\n[Cleanup] Removing test files...")
        if test_dir.exists():
            shutil.rmtree(test_dir)

    # Final validation result
    logger.info("\n" + "=" * 70)
    if all_validation_failures:
        logger.error(
            f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:"
        )
        for failure in all_validation_failures:
            logger.error(f"  - {failure}")
        logger.info("=" * 70)
        sys.exit(1)
    else:
        logger.success(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        logger.success("Overlay generation pipeline is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
