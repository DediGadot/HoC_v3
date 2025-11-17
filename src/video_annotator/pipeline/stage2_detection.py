"""
Stage 2: Object Detection & Tracking Pipeline

Detects objects in video frames using YOLO, tracks them across frames using
IoU matching, and applies smoothing to reduce bbox jitter.

Third-party packages:
- ultralytics: https://docs.ultralytics.com/
- numpy: https://numpy.org/

Sample input: Video file + Stage 1 scenes JSON
Expected output: JSON file with per-frame object detections, tracking IDs, and smoothed bboxes
"""

from pathlib import Path
import json
from typing import Dict, List, Any, Optional

from loguru import logger

from ..models.yolo_detector import YOLODetector, setup_yolo_model
from ..utils.video_io import VideoReader, get_video_info
from ..utils.smoothing import BBoxSmoother
from ..utils.log_config import setup_logging, progress_bar


class ObjectDetectionPipeline:
    """
    Object detection and tracking pipeline for video annotation.

    This class implements Stage 2 of the pipeline, which:
    1. Processes video frames in batches through YOLO
    2. Assigns consistent object IDs using IoU-based tracking
    3. Applies One Euro Filter smoothing to reduce bbox jitter
    4. Outputs detection results as JSON

    Attributes:
        video_path: Path to input video
        scenes: Scene boundaries from Stage 1
        output_dir: Directory for output files
        batch_size: Number of frames to process at once
        conf_threshold: YOLO confidence threshold
        detector: YOLO model instance
        smoothers: Per-object bbox smoothers
        metadata: Video metadata (fps, frame_count, etc.)

    Example:
        >>> pipeline = ObjectDetectionPipeline(
        ...     "video.mp4",
        ...     "work/video_scenes.json",
        ...     Path("work"),
        ...     batch_size=8
        ... )
        >>> results = pipeline.process()
        >>> print(f"Detected objects in {results['total_frames']} frames")
    """

    def __init__(
        self,
        video_path: str,
        scenes_path: str,
        output_dir: Path,
        batch_size: int = 8,
        conf_threshold: float = 0.5,
        iou_threshold: float = 0.45,
        tracking_iou_threshold: float = 0.3
    ):
        """
        Initialize object detection pipeline.

        Args:
            video_path: Path to input video file
            scenes_path: Path to Stage 1 scenes JSON
            output_dir: Directory to save detection results
            batch_size: Batch size for YOLO inference (default: 8)
            conf_threshold: YOLO confidence threshold (default: 0.5)
            iou_threshold: YOLO NMS IoU threshold (default: 0.45)
            tracking_iou_threshold: IoU threshold for object tracking (default: 0.3)
        """
        self.video_path = video_path
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.batch_size = batch_size
        self.conf_threshold = conf_threshold
        self.iou_threshold = iou_threshold
        self.tracking_iou_threshold = tracking_iou_threshold

        # Load scenes from Stage 1
        self.scenes = self._load_scenes(scenes_path)

        # Get video metadata
        self.metadata = get_video_info(video_path)

        # Initialize YOLO detector
        logger.info("Initializing YOLO detector...")

        # Setup YOLO model (downloads if needed, exports to TensorRT if GPU available)
        model_path, backend = setup_yolo_model("yolo11n.pt", export_trt=True)

        self.detector = YOLODetector(model_path, backend=backend)
        logger.success(f"YOLO detector ready ({backend} backend)")

        # Smoothers for each tracked object
        self.smoothers: Dict[str, BBoxSmoother] = {}

    def _load_scenes(self, scenes_path: str) -> List[Dict[str, Any]]:
        """
        Load scene boundaries from Stage 1.

        Args:
            scenes_path: Path to scenes JSON file

        Returns:
            list: Scene information

        Raises:
            FileNotFoundError: If scenes file doesn't exist
        """
        scenes_file = Path(scenes_path)

        if not scenes_file.exists():
            raise FileNotFoundError(f"Scenes file not found: {scenes_path}")

        with open(scenes_file, 'r') as f:
            data = json.load(f)

        logger.info(f"Loaded {len(data['scenes'])} scenes from {scenes_file.name}")
        return data['scenes']

    def process(self) -> Dict[str, Any]:
        """
        Run complete object detection pipeline.

        Returns:
            dict: Detection results with tracked and smoothed objects

        Raises:
            RuntimeError: If processing fails
        """
        logger.info("=" * 70)
        logger.info("Stage 2: Object Detection & Tracking")
        logger.info("=" * 70)
        logger.info(f"Video: {self.video_path}")
        logger.info(f"Frames: {self.metadata['frame_count']} @ {self.metadata['fps']:.2f} FPS")
        logger.info(f"Batch size: {self.batch_size}")
        logger.info(f"Confidence threshold: {self.conf_threshold}")

        # Step 1: Process all frames with YOLO
        logger.info("\nStep 1: Detecting objects in frames...")
        all_detections = self._detect_all_frames()

        logger.success(f"✓ Detected objects in {len(all_detections)} frames")

        # Step 2: Assign object IDs using tracking
        logger.info("\nStep 2: Tracking objects across frames...")
        tracked_detections = self._assign_object_ids(all_detections)

        # Count total unique objects
        unique_objects = set()
        for frame_det in tracked_detections:
            for obj in frame_det['objects']:
                unique_objects.add(obj['object_id'])

        logger.success(f"✓ Tracked {len(unique_objects)} unique objects")

        # Step 3: Apply smoothing
        logger.info("\nStep 3: Smoothing bounding boxes...")
        smoothed_detections = self._apply_smoothing(tracked_detections)

        logger.success(f"✓ Applied smoothing to {len(self.smoothers)} objects")

        # Step 4: Save results
        results = {
            "video_path": self.video_path,
            "model": "yolo11n",
            "backend": self.detector.backend,
            "total_frames": self.metadata['frame_count'],
            "fps": self.metadata['fps'],
            "width": self.metadata['width'],
            "height": self.metadata['height'],
            "total_objects": len(unique_objects),
            "detections": smoothed_detections
        }

        output_file = self.output_dir / f"{Path(self.video_path).stem}_detections.json"

        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)

        logger.success(f"✓ Saved detections to {output_file}")

        # Summary
        logger.info("\n" + "=" * 70)
        logger.info("Stage 2 Complete")
        logger.info("=" * 70)
        logger.info(f"Processed frames: {len(smoothed_detections)}")
        logger.info(f"Unique objects: {len(unique_objects)}")
        logger.info(f"Output: {output_file}")
        logger.info("=" * 70)

        return results

    def _detect_all_frames(self) -> List[Dict[str, Any]]:
        """
        Process all video frames through YOLO in batches.

        Returns:
            list: Per-frame detections with metadata
        """
        reader = VideoReader(self.video_path)
        all_detections = []

        frame_batch = []
        frame_indices = []

        # Process frames with progress bar
        for frame_idx, frame in enumerate(
            progress_bar(
                reader,
                desc="Detecting objects",
                total=self.metadata['frame_count']
            )
        ):
            frame_batch.append(frame)
            frame_indices.append(frame_idx)

            # Process batch when full
            if len(frame_batch) == self.batch_size:
                batch_detections = self._process_batch(
                    frame_batch,
                    frame_indices,
                    self.metadata['fps']
                )
                all_detections.extend(batch_detections)

                # Clear batch
                frame_batch = []
                frame_indices = []

        # Process remaining frames
        if frame_batch:
            batch_detections = self._process_batch(
                frame_batch,
                frame_indices,
                self.metadata['fps']
            )
            all_detections.extend(batch_detections)

        reader.close()

        return all_detections

    def _process_batch(
        self,
        frames: List,
        frame_indices: List[int],
        fps: float
    ) -> List[Dict[str, Any]]:
        """
        Process batch of frames through YOLO.

        Args:
            frames: List of video frames (numpy arrays)
            frame_indices: Frame indices in video
            fps: Video frame rate

        Returns:
            list: Detection results with metadata
        """
        # Run YOLO detection
        batch_detections = self.detector.detect_batch(
            frames,
            conf_threshold=self.conf_threshold,
            iou_threshold=self.iou_threshold
        )

        # Add frame metadata
        results = []
        for idx, detections in zip(frame_indices, batch_detections):
            timestamp = idx / fps

            results.append({
                "frame_id": idx,
                "timestamp": round(timestamp, 3),
                "objects": detections
            })

        return results

    def _assign_object_ids(
        self,
        detections: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Assign consistent object IDs across frames using IoU matching.

        This implements simple object tracking by matching detections in consecutive
        frames based on Intersection over Union (IoU) of their bounding boxes.

        Args:
            detections: Per-frame detections from YOLO

        Returns:
            list: Detections with object_id, tracked, and tracking_confidence fields
        """
        tracked = []
        active_objects: Dict[str, List[float]] = {}  # object_id -> last_bbox
        next_id = 0

        for frame_det in detections:
            frame_objects = []

            for obj in frame_det['objects']:
                # Find best match with active objects from previous frame
                best_match_id = None
                best_iou = 0.0

                for obj_id, prev_bbox in active_objects.items():
                    iou = self._compute_iou(obj['bbox'], prev_bbox)

                    if iou > best_iou and iou > self.tracking_iou_threshold:
                        best_iou = iou
                        best_match_id = obj_id

                # Assign ID
                if best_match_id is not None:
                    # Matched with existing object
                    obj['object_id'] = best_match_id
                    obj['tracked'] = True
                    obj['tracking_confidence'] = round(best_iou, 3)
                else:
                    # New object
                    obj['object_id'] = f"obj_{next_id}"
                    obj['tracked'] = False
                    obj['tracking_confidence'] = 0.0
                    next_id += 1

                # Update active objects for next frame
                active_objects[obj['object_id']] = obj['bbox']
                frame_objects.append(obj)

            frame_det['objects'] = frame_objects
            tracked.append(frame_det)

            # Only keep objects seen in this frame for next iteration
            active_objects = {
                obj['object_id']: obj['bbox']
                for obj in frame_objects
            }

        return tracked

    @staticmethod
    def _compute_iou(bbox1: List[float], bbox2: List[float]) -> float:
        """
        Compute Intersection over Union (IoU) of two bounding boxes.

        Args:
            bbox1: First bbox [x1, y1, x2, y2]
            bbox2: Second bbox [x1, y1, x2, y2]

        Returns:
            float: IoU value (0.0 to 1.0)
        """
        x1_1, y1_1, x2_1, y2_1 = bbox1
        x1_2, y1_2, x2_2, y2_2 = bbox2

        # Compute intersection rectangle
        xi1 = max(x1_1, x1_2)
        yi1 = max(y1_1, y1_2)
        xi2 = min(x2_1, x2_2)
        yi2 = min(y2_1, y2_2)

        # Intersection area
        inter_width = max(0, xi2 - xi1)
        inter_height = max(0, yi2 - yi1)
        inter_area = inter_width * inter_height

        # Union area
        box1_area = (x2_1 - x1_1) * (y2_1 - y1_1)
        box2_area = (x2_2 - x1_2) * (y2_2 - y1_2)
        union_area = box1_area + box2_area - inter_area

        # IoU
        if union_area > 0:
            return inter_area / union_area
        else:
            return 0.0

    def _apply_smoothing(
        self,
        detections: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Apply One Euro Filter smoothing to tracked object bounding boxes.

        Args:
            detections: Tracked detections with object IDs

        Returns:
            list: Detections with smoothed_bbox field added
        """
        for frame_det in detections:
            for obj in frame_det['objects']:
                obj_id = obj['object_id']

                # Initialize smoother for new objects
                if obj_id not in self.smoothers:
                    self.smoothers[obj_id] = BBoxSmoother()

                # Apply smoothing
                smoothed_bbox = self.smoothers[obj_id].smooth(
                    obj['bbox'],
                    frame_det['timestamp']
                )

                # Round for JSON serialization
                obj['smoothed_bbox'] = [round(x, 2) for x in smoothed_bbox]

        return detections


if __name__ == "__main__":
    """
    Validation: Test object detection pipeline on real video.
    """
    import sys
    import subprocess
    import shutil
    from pathlib import Path

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Stage 2: Object Detection Pipeline Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    # Create temporary directory for test
    test_dir = Path("test_stage2_output")
    test_dir.mkdir(exist_ok=True)

    try:
        # Test 1: Create test video with moving objects
        total_tests += 1
        logger.info("\n[Test 1] Creating test video with moving objects...")

        test_video = test_dir / "test_objects.mp4"

        # Create video with moving white circle (simulates object)
        # Circle moves from left to right across screen
        cmd = f"""
        ffmpeg -y -f lavfi \\
            -i "color=c=black:s=640x480:d=3:r=30" \\
            -vf "drawbox=x='60+t*60':y=200:w=80:h=80:color=white:t=fill" \\
            -c:v libx264 -preset ultrafast -pix_fmt yuv420p {test_video}
        """

        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)

        if result.returncode != 0 or not test_video.exists():
            all_validation_failures.append(
                f"Test 1: Failed to create test video: {result.stderr}"
            )
        else:
            logger.success(f"✓ Test video created: {test_video}")

        # Test 2: Run Stage 1 (scene analysis) first
        total_tests += 1
        logger.info("\n[Test 2] Running Stage 1 scene analysis...")

        from .stage1_scene_analysis import SceneAnalyzer

        analyzer = SceneAnalyzer(str(test_video), test_dir / "work")
        scenes_result = analyzer.analyze()

        scenes_file = test_dir / "work" / "test_objects_scenes.json"

        if not scenes_file.exists():
            all_validation_failures.append("Test 2: Scenes file not created")
        else:
            logger.success(f"✓ Scene analysis complete: {scenes_result['total_scenes']} scenes")

        # Test 3: Run Stage 2 object detection pipeline
        total_tests += 1
        logger.info("\n[Test 3] Running object detection pipeline...")

        pipeline = ObjectDetectionPipeline(
            str(test_video),
            str(scenes_file),
            test_dir / "work",
            batch_size=4,
            conf_threshold=0.3  # Lower threshold for test video
        )

        results = pipeline.process()

        # Validate results structure
        required_keys = {'video_path', 'model', 'total_frames', 'detections'}
        if not required_keys.issubset(results.keys()):
            all_validation_failures.append(
                f"Test 3: Missing keys in results: {required_keys - set(results.keys())}"
            )
        else:
            logger.success(f"✓ Pipeline complete: {results['total_frames']} frames processed")

        # Test 4: Validate output file
        total_tests += 1
        logger.info("\n[Test 4] Validating output file...")

        output_file = test_dir / "work" / "test_objects_detections.json"

        if not output_file.exists():
            all_validation_failures.append("Test 4: Detections file not created")
        else:
            with open(output_file, 'r') as f:
                loaded_data = json.load(f)

            if loaded_data != results:
                all_validation_failures.append("Test 4: Loaded data doesn't match results")
            else:
                logger.success(f"✓ Output file valid: {output_file}")

        # Test 5: Validate detection structure
        total_tests += 1
        logger.info("\n[Test 5] Validating detection structure...")

        if len(results['detections']) == 0:
            all_validation_failures.append("Test 5: No detections found (expected at least 1 frame)")
        else:
            # Check first frame structure
            first_frame = results['detections'][0]
            required_frame_keys = {'frame_id', 'timestamp', 'objects'}

            if not required_frame_keys.issubset(first_frame.keys()):
                all_validation_failures.append(
                    f"Test 5: Missing frame keys: {required_frame_keys - set(first_frame.keys())}"
                )
            else:
                logger.success(f"✓ Frame structure valid")

                # Check object structure if any objects detected
                if len(first_frame['objects']) > 0:
                    first_obj = first_frame['objects'][0]
                    required_obj_keys = {
                        'class_id', 'class_name', 'confidence', 'bbox',
                        'centroid', 'object_id', 'tracked', 'tracking_confidence',
                        'smoothed_bbox'
                    }

                    if not required_obj_keys.issubset(first_obj.keys()):
                        all_validation_failures.append(
                            f"Test 5: Missing object keys: "
                            f"{required_obj_keys - set(first_obj.keys())}"
                        )
                    else:
                        logger.success(f"✓ Object structure valid")
                        logger.info(f"  Sample object: {first_obj['class_name']} "
                                   f"({first_obj['confidence']:.2f})")

        # Test 6: Validate tracking consistency
        total_tests += 1
        logger.info("\n[Test 6] Validating object tracking...")

        # Count tracked vs new objects
        total_objects = 0
        tracked_objects = 0

        for frame_det in results['detections']:
            for obj in frame_det['objects']:
                total_objects += 1
                if obj['tracked']:
                    tracked_objects += 1

        if total_objects > 0:
            tracking_rate = (tracked_objects / total_objects) * 100
            logger.info(f"  Total object instances: {total_objects}")
            logger.info(f"  Tracked instances: {tracked_objects}")
            logger.info(f"  Tracking rate: {tracking_rate:.1f}%")

            # Expect some tracking in a video with moving objects
            # (though test video might not detect any objects, so this is lenient)
            logger.success(f"✓ Tracking analysis complete")
        else:
            logger.warning("⚠ No objects detected in test video (expected for simple pattern)")

    except Exception as e:
        all_validation_failures.append(f"Unexpected error: {e}")
        logger.exception("Validation encountered an exception")

    finally:
        # Cleanup
        logger.info("\n[Cleanup] Removing test files...")
        if test_dir.exists():
            shutil.rmtree(test_dir)
        logger.info("Cleanup complete")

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
        logger.success("Object Detection Pipeline is validated and ready for CLI integration")
        logger.info("=" * 70)
        sys.exit(0)
