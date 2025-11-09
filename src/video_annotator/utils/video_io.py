"""
Video I/O utilities for reading and writing videos with GPU acceleration.

This module provides wrappers around ffmpegcv for efficient video processing
with automatic GPU/CPU fallback support.

Third-party packages:
- ffmpegcv: https://github.com/chenxinfeng4/ffmpegcv
- FFmpeg: https://ffmpeg.org/

Sample input: MP4/MOV video file
Expected output: Frame-by-frame numpy arrays or encoded video file
"""

import subprocess
import json
from pathlib import Path
from typing import Iterator, Optional, Dict, Any
import numpy as np

try:
    import ffmpegcv
    FFMPEGCV_AVAILABLE = True
except ImportError:
    FFMPEGCV_AVAILABLE = False
    import cv2  # Fallback to OpenCV


def check_gpu_available() -> bool:
    """
    Check if NVIDIA GPU and drivers are available for hardware encoding.

    Returns:
        bool: True if GPU is available, False otherwise
    """
    try:
        result = subprocess.run(
            ['nvidia-smi'],
            capture_output=True,
            timeout=5
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def get_video_info(video_path: str) -> Dict[str, Any]:
    """
    Get video metadata using FFprobe.

    Args:
        video_path: Path to input video file

    Returns:
        dict: Video metadata including fps, resolution, frame_count, duration
    """
    cmd = [
        'ffprobe',
        '-v', 'quiet',
        '-print_format', 'json',
        '-show_streams',
        '-show_format',
        video_path
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFprobe failed: {result.stderr}")

    data = json.loads(result.stdout)

    # Find video stream
    video_stream = None
    for stream in data.get('streams', []):
        if stream.get('codec_type') == 'video':
            video_stream = stream
            break

    if not video_stream:
        raise ValueError(f"No video stream found in {video_path}")

    # Extract metadata
    fps_parts = video_stream.get('r_frame_rate', '30/1').split('/')
    fps = float(fps_parts[0]) / float(fps_parts[1])

    width = int(video_stream.get('width', 0))
    height = int(video_stream.get('height', 0))

    duration = float(data.get('format', {}).get('duration', 0))
    frame_count = int(video_stream.get('nb_frames', 0))

    # If frame count not available, estimate from duration
    if frame_count == 0 and duration > 0:
        frame_count = int(duration * fps)

    return {
        'fps': fps,
        'width': width,
        'height': height,
        'duration': duration,
        'frame_count': frame_count,
        'codec': video_stream.get('codec_name', 'unknown'),
        'bitrate': int(data.get('format', {}).get('bit_rate', 0))
    }


def extract_keyframes(video_path: str, output_dir: Path) -> list:
    """
    Extract I-frames (keyframes) from video using FFmpeg.

    Args:
        video_path: Path to input video
        output_dir: Directory to save keyframe images

    Returns:
        list: Frame indices of extracted keyframes
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Extract keyframes
    cmd = [
        'ffmpeg',
        '-i', video_path,
        '-vf', 'select=eq(pict_type\\,I)',
        '-vsync', 'vfr',
        '-frame_pts', '1',
        f'{output_dir}/keyframe_%04d.png'
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Keyframe extraction failed: {result.stderr}")

    # Get list of extracted frames
    keyframe_files = sorted(output_dir.glob('keyframe_*.png'))

    # Extract frame indices from filenames
    indices = []
    for f in keyframe_files:
        # Parse frame number from filename
        # Note: This is approximate, would need frame_pts metadata for exact indices
        frame_num = int(f.stem.split('_')[1])
        indices.append(frame_num)

    return indices


class VideoReader:
    """
    Video reader with GPU acceleration support.

    Wraps ffmpegcv.VideoReaderNV for GPU-accelerated video decoding when
    available, falls back to CPU decoding if GPU is not available.

    Example:
        >>> reader = VideoReader("input.mp4")
        >>> print(f"FPS: {reader.fps}, Frames: {reader.frame_count}")
        >>> for frame in reader:
        ...     # Process frame (numpy array)
        ...     pass
    """

    def __init__(self, video_path: str, gpu_id: int = 0):
        """
        Initialize video reader.

        Args:
            video_path: Path to input video file
            gpu_id: GPU device ID (0 for first GPU, only used if GPU available)
        """
        self.path = str(video_path)
        self.gpu_id = gpu_id
        self.has_gpu = check_gpu_available()

        # Get video metadata
        info = get_video_info(self.path)
        self.fps = info['fps']
        self.width = info['width']
        self.height = info['height']
        self.frame_count = info['frame_count']
        self.duration = info['duration']

        # Initialize reader
        self._init_reader()

    def _init_reader(self):
        """Initialize the appropriate reader based on GPU availability."""
        if FFMPEGCV_AVAILABLE and self.has_gpu:
            try:
                self.reader = ffmpegcv.VideoReaderNV(
                    self.path,
                    pix_fmt='nv12',
                    gpu=self.gpu_id
                )
                self.backend = "ffmpegcv_gpu"
            except Exception:
                # GPU reader failed, fall back to CPU
                self.reader = ffmpegcv.VideoReader(self.path)
                self.backend = "ffmpegcv_cpu"
        elif FFMPEGCV_AVAILABLE:
            self.reader = ffmpegcv.VideoReader(self.path)
            self.backend = "ffmpegcv_cpu"
        else:
            # Fallback to OpenCV
            self.reader = cv2.VideoCapture(self.path)
            self.backend = "opencv"

    def __iter__(self) -> Iterator[np.ndarray]:
        """Iterate over video frames."""
        if self.backend == "opencv":
            while True:
                ret, frame = self.reader.read()
                if not ret:
                    break
                yield frame
        else:
            for frame in self.reader:
                yield frame

    def get_frame(self, frame_idx: int) -> Optional[np.ndarray]:
        """
        Get specific frame by index.

        Args:
            frame_idx: Frame index to retrieve

        Returns:
            numpy array of frame, or None if frame not available
        """
        if self.backend == "opencv":
            self.reader.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = self.reader.read()
            return frame if ret else None
        else:
            # ffmpegcv doesn't support random access easily
            # Would need to iterate to that frame
            raise NotImplementedError(
                "Random frame access not implemented for ffmpegcv backend. "
                "Use iteration instead."
            )

    def close(self):
        """Close the video reader and release resources."""
        if self.backend == "opencv":
            self.reader.release()
        else:
            # ffmpegcv readers auto-close on iteration end
            pass

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


class VideoWriter:
    """
    Video writer with GPU acceleration support.

    Wraps ffmpegcv.VideoWriterNV for GPU-accelerated video encoding when
    available, falls back to CPU encoding if GPU is not available.

    Example:
        >>> writer = VideoWriter("output.mp4", fps=30, width=1920, height=1080)
        >>> for frame in frames:
        ...     writer.write_frame(frame)
        >>> writer.close()
    """

    def __init__(
        self,
        output_path: str,
        fps: float,
        width: int,
        height: int,
        bitrate: str = "12M",
        gpu_id: int = 0
    ):
        """
        Initialize video writer.

        Args:
            output_path: Path to output video file
            fps: Frames per second
            width: Video width in pixels
            height: Video height in pixels
            bitrate: Target bitrate (e.g., "12M" for 12 Mbps)
            gpu_id: GPU device ID (only used if GPU available)
        """
        self.path = str(output_path)
        self.fps = fps
        self.width = width
        self.height = height
        self.bitrate = bitrate
        self.gpu_id = gpu_id
        self.has_gpu = check_gpu_available()

        # Initialize writer
        self._init_writer()

    def _init_writer(self):
        """Initialize the appropriate writer based on GPU availability."""
        if FFMPEGCV_AVAILABLE and self.has_gpu:
            try:
                self.writer = ffmpegcv.VideoWriterNV(
                    self.path,
                    codec='h264_nvenc',
                    fps=self.fps,
                    pix_fmt='nv12',
                    gpu=self.gpu_id,
                    bitrate=self.bitrate
                )
                self.backend = "ffmpegcv_gpu"
            except Exception:
                # GPU writer failed, fall back to CPU
                self.writer = ffmpegcv.VideoWriter(
                    self.path,
                    codec='libx264',
                    fps=self.fps,
                    bitrate=self.bitrate
                )
                self.backend = "ffmpegcv_cpu"
        elif FFMPEGCV_AVAILABLE:
            self.writer = ffmpegcv.VideoWriter(
                self.path,
                codec='libx264',
                fps=self.fps,
                bitrate=self.bitrate
            )
            self.backend = "ffmpegcv_cpu"
        else:
            # Fallback to OpenCV
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            self.writer = cv2.VideoWriter(
                self.path,
                fourcc,
                self.fps,
                (self.width, self.height)
            )
            self.backend = "opencv"

    def write_frame(self, frame: np.ndarray):
        """
        Write a single frame to video.

        Args:
            frame: Frame as numpy array (H, W, C) in BGR format
        """
        self.writer.write(frame)

    def close(self):
        """Close the video writer and finalize the output file."""
        if self.backend == "opencv":
            self.writer.release()
        else:
            self.writer.release()

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()


if __name__ == "__main__":
    """
    Validation: Test video I/O functionality.
    """
    import sys
    from loguru import logger

    logger.info("=" * 60)
    logger.info("Video I/O Module Validation")
    logger.info("=" * 60)

    # Test 1: Create synthetic test video
    logger.info("\n[Test 1] Creating synthetic test video...")

    test_video = Path("test_io_video.mp4")

    # Generate test video with FFmpeg
    cmd = [
        'ffmpeg', '-f', 'lavfi',
        '-i', 'testsrc=duration=2:size=640x480:rate=30',
        '-c:v', 'libx264', '-preset', 'fast',
        '-y', str(test_video)
    ]

    result = subprocess.run(cmd, capture_output=True)
    if result.returncode != 0:
        logger.error("Failed to create test video")
        sys.exit(1)

    logger.success(f"Created test video: {test_video}")

    # Test 2: Get video info
    logger.info("\n[Test 2] Testing get_video_info()...")

    try:
        info = get_video_info(str(test_video))
        logger.info(f"Video info: {info}")

        assert info['fps'] == 30.0, f"Expected FPS 30, got {info['fps']}"
        assert info['width'] == 640, f"Expected width 640, got {info['width']}"
        assert info['height'] == 480, f"Expected height 480, got {info['height']}"
        assert info['frame_count'] > 0, "Frame count should be > 0"

        logger.success("✅ get_video_info() passed")
    except Exception as e:
        logger.error(f"❌ get_video_info() failed: {e}")
        sys.exit(1)

    # Test 3: Read video frames
    logger.info("\n[Test 3] Testing VideoReader...")

    try:
        reader = VideoReader(str(test_video))
        logger.info(f"Reader backend: {reader.backend}")
        logger.info(f"FPS: {reader.fps}, Frames: {reader.frame_count}")

        frame_count = 0
        for frame in reader:
            frame_count += 1
            assert isinstance(frame, np.ndarray), "Frame should be numpy array"
            assert frame.shape[0] == 480, f"Height should be 480, got {frame.shape[0]}"
            assert frame.shape[1] == 640, f"Width should be 640, got {frame.shape[1]}"

        logger.info(f"Read {frame_count} frames")
        assert frame_count > 0, "Should read at least 1 frame"

        reader.close()
        logger.success("✅ VideoReader passed")
    except Exception as e:
        logger.error(f"❌ VideoReader failed: {e}")
        sys.exit(1)

    # Test 4: Write video
    logger.info("\n[Test 4] Testing VideoWriter...")

    output_video = Path("test_io_output.mp4")

    try:
        # Read frames
        reader = VideoReader(str(test_video))
        frames = []
        for i, frame in enumerate(reader):
            frames.append(frame)
            if i >= 10:  # Only first 10 frames
                break
        reader.close()

        # Write frames
        writer = VideoWriter(
            str(output_video),
            fps=30,
            width=640,
            height=480
        )
        logger.info(f"Writer backend: {writer.backend}")

        for frame in frames:
            writer.write_frame(frame)

        writer.close()

        # Verify output
        assert output_video.exists(), "Output video should exist"
        output_info = get_video_info(str(output_video))
        logger.info(f"Output video: {output_info}")

        assert output_info['width'] == 640, "Output width should be 640"
        assert output_info['height'] == 480, "Output height should be 480"

        logger.success("✅ VideoWriter passed")
    except Exception as e:
        logger.error(f"❌ VideoWriter failed: {e}")
        sys.exit(1)

    # Test 5: Extract keyframes
    logger.info("\n[Test 5] Testing extract_keyframes()...")

    keyframes_dir = Path("test_keyframes")

    try:
        indices = extract_keyframes(str(test_video), keyframes_dir)
        logger.info(f"Extracted {len(indices)} keyframes")

        assert len(indices) > 0, "Should extract at least 1 keyframe"
        assert keyframes_dir.exists(), "Keyframes directory should exist"

        keyframe_files = list(keyframes_dir.glob('*.png'))
        assert len(keyframe_files) > 0, "Should have keyframe files"

        logger.success("✅ extract_keyframes() passed")
    except Exception as e:
        logger.error(f"❌ extract_keyframes() failed: {e}")
        sys.exit(1)

    # Cleanup
    logger.info("\n[Cleanup] Removing test files...")
    test_video.unlink()
    output_video.unlink()
    for f in keyframes_dir.glob('*'):
        f.unlink()
    keyframes_dir.rmdir()

    logger.info("\n" + "=" * 60)
    logger.success("✅ ALL TESTS PASSED - Video I/O module is validated")
    logger.info("=" * 60)
