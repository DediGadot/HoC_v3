"""
YOLO Object Detection with TensorRT/PyTorch Fallback

This module provides a wrapper around Ultralytics YOLO for object detection
with automatic GPU (TensorRT) / CPU (PyTorch) fallback.

Third-party packages:
- ultralytics: https://docs.ultralytics.com/
- torch: https://pytorch.org/

Sample input: List of numpy arrays (video frames)
Expected output: List of detection dictionaries with bboxes and class labels
"""

from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import time
import numpy as np

try:
    from ultralytics import YOLO
    import torch
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False

from loguru import logger


def check_gpu_available() -> bool:
    """
    Check if CUDA GPU is available for TensorRT/PyTorch.

    Returns:
        bool: True if CUDA GPU is available, False otherwise
    """
    if not YOLO_AVAILABLE:
        return False

    try:
        return torch.cuda.is_available()
    except Exception as e:
        logger.warning(f"GPU check failed: {e}")
        return False


def setup_yolo_model(
    model_name: str = "yolo11n.pt",
    export_trt: bool = True,
    force_cpu: bool = False
) -> Tuple[str, str]:
    """
    Download YOLO model and optionally export to TensorRT.

    This function handles:
    1. Downloading pretrained YOLO weights
    2. Exporting to TensorRT (FP16) if GPU available
    3. Falling back to PyTorch model if export fails or CPU-only

    Args:
        model_name: YOLO model name (e.g., 'yolo11n.pt', 'yolo11s.pt')
        export_trt: Whether to attempt TensorRT export
        force_cpu: Force CPU mode even if GPU available

    Returns:
        tuple: (model_path, backend) where backend is 'tensorrt', 'pytorch_gpu', or 'pytorch_cpu'

    Example:
        >>> model_path, backend = setup_yolo_model("yolo11n.pt")
        >>> logger.info(f"Using {backend} backend at {model_path}")
    """
    if not YOLO_AVAILABLE:
        raise ImportError(
            "Ultralytics YOLO not available. Install with: pip install ultralytics"
        )

    logger.info(f"Setting up YOLO model: {model_name}")

    # Check GPU availability
    has_gpu = check_gpu_available() and not force_cpu

    if has_gpu:
        logger.info("GPU detected (CUDA available)")
    else:
        logger.info("No GPU detected or forced CPU mode - using PyTorch CPU backend")

    # Load model (downloads if not cached)
    try:
        model = YOLO(model_name)
        logger.success(f"Loaded model: {model_name}")
    except Exception as e:
        logger.error(f"Failed to load model {model_name}: {e}")
        raise

    # Attempt TensorRT export if GPU available
    if export_trt and has_gpu:
        try:
            logger.info("Attempting TensorRT export (FP16)...")
            engine_path = model_name.replace('.pt', '.engine')

            # Export to TensorRT
            model.export(
                format='engine',
                half=True,  # FP16 for RTX 4060
                device=0,
                dynamic=True,  # Allow variable input sizes
                workspace=4  # 4 GiB workspace for optimization
            )

            logger.success(f"TensorRT model exported: {engine_path}")
            return engine_path, 'tensorrt'

        except Exception as e:
            logger.warning(f"TensorRT export failed: {e}")
            logger.warning("Falling back to PyTorch GPU backend")
            return model_name, 'pytorch_gpu'

    # Fallback: use PyTorch model
    if has_gpu:
        return model_name, 'pytorch_gpu'
    else:
        return model_name, 'pytorch_cpu'


class YOLODetector:
    """
    YOLO object detector with automatic GPU/CPU backend selection.

    This class wraps Ultralytics YOLO and provides:
    - Automatic GPU (TensorRT/PyTorch CUDA) / CPU fallback
    - Batch inference for video processing
    - Standardized output format
    - Bounding box centroid calculation

    Attributes:
        model: YOLO model instance
        backend: Current backend ('tensorrt', 'pytorch_gpu', 'pytorch_cpu')
        device: Torch device (0 for GPU, 'cpu' for CPU)

    Example:
        >>> detector = YOLODetector("yolo11n.engine")
        >>> frames = [frame1, frame2, frame3]
        >>> detections = detector.detect_batch(frames, conf_threshold=0.5)
        >>> print(f"Detected {len(detections[0])} objects in first frame")
    """

    def __init__(
        self,
        model_path: str = "yolo11n.pt",
        backend: Optional[str] = None,
        device: int = 0
    ):
        """
        Initialize YOLO detector.

        Args:
            model_path: Path to YOLO model (.pt or .engine file)
            backend: Backend to use (auto-detected if None)
            device: GPU device index (ignored for CPU backend)
        """
        if not YOLO_AVAILABLE:
            raise ImportError(
                "Ultralytics YOLO not available. Install with: pip install ultralytics"
            )

        self.model_path = model_path
        self.device = device

        # Auto-detect backend if not specified
        if backend is None:
            if model_path.endswith('.engine'):
                self.backend = 'tensorrt'
            elif check_gpu_available():
                self.backend = 'pytorch_gpu'
            else:
                self.backend = 'pytorch_cpu'
        else:
            self.backend = backend

        logger.info(f"Initializing YOLODetector with {self.backend} backend")

        # Load model
        try:
            if self.backend == 'pytorch_cpu':
                self.model = YOLO(model_path)
                self.device = 'cpu'
            else:
                self.model = YOLO(model_path)
                self.device = device

            logger.success(f"YOLO model loaded: {model_path}")
            logger.info(f"Backend: {self.backend}, Device: {self.device}")

        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            raise

    def detect_batch(
        self,
        frames: List[np.ndarray],
        conf_threshold: float = 0.5,
        iou_threshold: float = 0.45,
        classes: Optional[List[int]] = None
    ) -> List[List[Dict[str, Any]]]:
        """
        Detect objects in batch of frames.

        Args:
            frames: List of numpy arrays (H, W, 3) in BGR format
            conf_threshold: Confidence threshold (0.0-1.0)
            iou_threshold: NMS IoU threshold
            classes: Filter by class IDs (None = all classes)

        Returns:
            list: List of frame detections, where each frame has list of objects:
                [
                    [  # Frame 0
                        {'class_name': 'person', 'confidence': 0.95,
                         'bbox': [x1, y1, x2, y2], 'centroid': [cx, cy]},
                        ...
                    ],
                    [  # Frame 1
                        ...
                    ]
                ]
        """
        try:
            # Run inference
            results = self.model.predict(
                frames,
                conf=conf_threshold,
                iou=iou_threshold,
                classes=classes,
                device=self.device,
                verbose=False,
                stream=False  # Return all results at once
            )

            # Parse results
            return self._parse_results(results)

        except Exception as e:
            logger.error(f"Batch detection failed: {e}")
            raise

    def detect_single(
        self,
        frame: np.ndarray,
        conf_threshold: float = 0.5,
        iou_threshold: float = 0.45,
        classes: Optional[List[int]] = None
    ) -> List[Dict[str, Any]]:
        """
        Detect objects in single frame.

        Args:
            frame: Single numpy array (H, W, 3) in BGR format
            conf_threshold: Confidence threshold
            iou_threshold: NMS IoU threshold
            classes: Filter by class IDs

        Returns:
            list: List of detected objects (same format as detect_batch)
        """
        detections = self.detect_batch(
            [frame],
            conf_threshold=conf_threshold,
            iou_threshold=iou_threshold,
            classes=classes
        )
        return detections[0]

    def _parse_results(self, results) -> List[List[Dict[str, Any]]]:
        """
        Parse YOLO results to standardized format.

        Args:
            results: YOLO prediction results

        Returns:
            list: Parsed detections in standard format
        """
        all_detections = []

        for result in results:
            frame_detections = []

            if result.boxes is not None:
                for box in result.boxes:
                    # Extract bbox coordinates (xyxy format)
                    bbox = box.xyxy[0].cpu().numpy().tolist()

                    # Extract class and confidence
                    class_id = int(box.cls)
                    class_name = result.names[class_id]
                    confidence = float(box.conf)

                    # Compute centroid
                    centroid = self._compute_centroid(bbox)

                    frame_detections.append({
                        'class_id': class_id,
                        'class_name': class_name,
                        'confidence': confidence,
                        'bbox': bbox,  # [x1, y1, x2, y2]
                        'centroid': centroid  # [cx, cy]
                    })

            all_detections.append(frame_detections)

        return all_detections

    @staticmethod
    def _compute_centroid(bbox: List[float]) -> List[float]:
        """
        Compute bounding box centroid.

        Args:
            bbox: Bounding box [x1, y1, x2, y2]

        Returns:
            list: Centroid [cx, cy]
        """
        x1, y1, x2, y2 = bbox
        cx = (x1 + x2) / 2
        cy = (y1 + y2) / 2
        return [cx, cy]


def benchmark_batch_size(
    model_path: str,
    test_frames: List[np.ndarray],
    batch_sizes: List[int] = [1, 4, 8, 16, 32],
    backend: Optional[str] = None
) -> Dict[int, float]:
    """
    Benchmark different batch sizes to find optimal setting.

    This function tests various batch sizes and measures FPS to find
    the optimal setting for your hardware (e.g., RTX 4060).

    Args:
        model_path: Path to YOLO model
        test_frames: List of test frames (should be >100 frames)
        batch_sizes: List of batch sizes to test
        backend: Backend to use (auto-detected if None)

    Returns:
        dict: Mapping of batch_size -> FPS

    Example:
        >>> frames = [cv2.imread(f"frame_{i}.jpg") for i in range(100)]
        >>> results = benchmark_batch_size("yolo11n.engine", frames)
        >>> best_batch = max(results.keys(), key=lambda k: results[k])
        >>> print(f"Optimal batch size: {best_batch} ({results[best_batch]:.1f} FPS)")
    """
    logger.info("=" * 60)
    logger.info("YOLO Batch Size Benchmark")
    logger.info("=" * 60)

    detector = YOLODetector(model_path, backend=backend)

    benchmark_results = {}

    for batch_size in batch_sizes:
        try:
            logger.info(f"\\nTesting batch size: {batch_size}")

            # Warmup (for GPU)
            warmup_batch = test_frames[:batch_size]
            detector.detect_batch(warmup_batch)

            # Benchmark
            start = time.time()
            processed_frames = 0

            for i in range(0, len(test_frames), batch_size):
                batch = test_frames[i:i + batch_size]
                detector.detect_batch(batch)
                processed_frames += len(batch)

            elapsed = time.time() - start
            fps = processed_frames / elapsed

            benchmark_results[batch_size] = fps

            logger.success(f"Batch {batch_size:2d}: {fps:6.1f} FPS "
                          f"({elapsed:.2f}s for {processed_frames} frames)")

        except RuntimeError as e:
            if 'out of memory' in str(e).lower():
                logger.error(f"Batch {batch_size:2d}: Out of memory - stopping benchmark")
                break
            else:
                logger.error(f"Batch {batch_size:2d}: Error - {e}")
                break
        except Exception as e:
            logger.error(f"Batch {batch_size:2d}: Unexpected error - {e}")
            break

    # Summary
    if benchmark_results:
        logger.info("\\n" + "=" * 60)
        logger.info("Benchmark Results:")
        logger.info("=" * 60)

        for batch_size, fps in sorted(benchmark_results.items()):
            logger.info(f"Batch {batch_size:2d}: {fps:6.1f} FPS")

        best_batch = max(benchmark_results.keys(), key=lambda k: benchmark_results[k])
        best_fps = benchmark_results[best_batch]

        logger.success(f"\\nOptimal batch size: {best_batch} ({best_fps:.1f} FPS)")
        logger.info("=" * 60)

    return benchmark_results


if __name__ == "__main__":
    """
    Validation: Test YOLO detector with GPU/CPU fallback and batch inference.
    """
    import sys
    import subprocess
    import cv2
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("YOLO Detector Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Check YOLO availability
        total_tests += 1
        logger.info("\\n[Test 1] Checking YOLO availability...")

        if not YOLO_AVAILABLE:
            all_validation_failures.append("Test 1: YOLO/torch not available")
        else:
            logger.success("✓ YOLO and torch are available")

        # Test 2: GPU detection
        total_tests += 1
        logger.info("\\n[Test 2] Checking GPU availability...")

        has_gpu = check_gpu_available()
        if has_gpu:
            logger.success("✓ GPU detected (CUDA available)")
        else:
            logger.warning("⚠ No GPU detected - will use CPU fallback")

        # Test 3: Model setup
        total_tests += 1
        logger.info("\\n[Test 3] Setting up YOLO model...")

        model_path, backend = setup_yolo_model(
            "yolo11n.pt",
            export_trt=has_gpu,
            force_cpu=not has_gpu
        )

        expected_backend = 'tensorrt' if has_gpu else 'pytorch_cpu'
        if backend not in ['tensorrt', 'pytorch_gpu', 'pytorch_cpu']:
            all_validation_failures.append(
                f"Test 3: Invalid backend '{backend}', expected {expected_backend}"
            )
        else:
            logger.success(f"✓ Model setup complete: {model_path} ({backend})")

        # Test 4: Create test frames
        total_tests += 1
        logger.info("\\n[Test 4] Creating test frames...")

        # Generate synthetic test frames
        test_dir = Path("test_yolo_output")
        test_dir.mkdir(exist_ok=True)

        # Create test image with FFmpeg
        test_image = test_dir / "test_frame.jpg"
        cmd = f"""
        ffmpeg -y -f lavfi -i testsrc=duration=0.1:size=640x480:rate=1 \\
            -frames:v 1 {test_image}
        """

        result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        if result.returncode != 0 or not test_image.exists():
            all_validation_failures.append(
                f"Test 4: Failed to create test image: {result.stderr}"
            )
        else:
            logger.success(f"✓ Test image created: {test_image}")

        # Test 5: Single frame detection
        total_tests += 1
        logger.info("\\n[Test 5] Testing single frame detection...")

        detector = YOLODetector(model_path, backend=backend)
        frame = cv2.imread(str(test_image))

        if frame is None:
            all_validation_failures.append("Test 5: Failed to load test image")
        else:
            detections = detector.detect_single(frame, conf_threshold=0.5)

            # Validate structure
            if not isinstance(detections, list):
                all_validation_failures.append(
                    f"Test 5: Expected list, got {type(detections)}"
                )
            else:
                logger.success(f"✓ Single frame detection: {len(detections)} objects detected")

                # Check detection format
                if len(detections) > 0:
                    det = detections[0]
                    required_keys = {'class_id', 'class_name', 'confidence', 'bbox', 'centroid'}
                    if not required_keys.issubset(det.keys()):
                        all_validation_failures.append(
                            f"Test 5: Missing keys in detection: {required_keys - set(det.keys())}"
                        )
                    else:
                        logger.info(f"  Sample detection: {det['class_name']} "
                                   f"({det['confidence']:.2f}) at {det['bbox']}")

        # Test 6: Batch detection
        total_tests += 1
        logger.info("\\n[Test 6] Testing batch detection...")

        frames = [frame, frame, frame]  # 3 identical frames
        batch_detections = detector.detect_batch(frames, conf_threshold=0.5)

        if len(batch_detections) != 3:
            all_validation_failures.append(
                f"Test 6: Expected 3 frame detections, got {len(batch_detections)}"
            )
        else:
            logger.success(f"✓ Batch detection: {len(batch_detections)} frames processed")
            for i, frame_dets in enumerate(batch_detections):
                logger.info(f"  Frame {i}: {len(frame_dets)} objects")

        # Test 7: Benchmark (small scale)
        total_tests += 1
        logger.info("\\n[Test 7] Testing benchmark function...")

        test_frames_bench = [frame] * 10  # Small benchmark
        bench_results = benchmark_batch_size(
            model_path,
            test_frames_bench,
            batch_sizes=[1, 2, 4],
            backend=backend
        )

        if not bench_results:
            all_validation_failures.append("Test 7: Benchmark returned no results")
        else:
            logger.success(f"✓ Benchmark complete: {len(bench_results)} batch sizes tested")

        # Cleanup
        logger.info("\\n[Cleanup] Removing test files...")
        import shutil
        if test_dir.exists():
            shutil.rmtree(test_dir)
        logger.info("Cleanup complete")

    except Exception as e:
        all_validation_failures.append(f"Unexpected error: {e}")
        logger.exception("Validation encountered an exception")

    # Final validation result
    logger.info("\\n" + "=" * 70)
    if all_validation_failures:
        logger.error(f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:")
        for failure in all_validation_failures:
            logger.error(f"  - {failure}")
        logger.info("=" * 70)
        sys.exit(1)
    else:
        logger.success(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        logger.success("YOLODetector is validated and ready for Stage 2 integration")
        logger.info("=" * 70)
        sys.exit(0)
