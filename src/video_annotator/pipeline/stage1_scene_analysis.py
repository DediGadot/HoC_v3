"""
Stage 1: Scene Analysis Pipeline

Analyzes video to detect scene boundaries, extract keyframes, and analyze motion.
This stage provides the foundation for understanding the video structure before
object detection and AI analysis.

Third-party packages:
- scenedetect: https://github.com/Breakthrough/PySceneDetect
- FFmpeg: https://ffmpeg.org/

Sample input: MP4/MOV video file
Expected output: JSON file with scene boundaries and keyframe indices
"""

from pathlib import Path
import json
from typing import Dict, List, Any

from scenedetect import detect, AdaptiveDetector
from loguru import logger

from ..utils.video_io import get_video_info, extract_keyframes
from ..utils.log_config import setup_logging, progress_bar


class SceneAnalyzer:
    """
    Analyze video for scene boundaries and keyframes.

    This class implements the first stage of the video annotation pipeline,
    detecting where task steps might begin/end based on visual scene changes.

    Attributes:
        video_path: Path to input video file
        output_dir: Directory for intermediate outputs
        metadata: Video metadata (fps, duration, etc.)
        scenes: List of detected scenes with timestamps

    Example:
        >>> analyzer = SceneAnalyzer("cooking.mp4", Path("work"))
        >>> results = analyzer.analyze()
        >>> print(f"Detected {results['total_scenes']} scenes")
    """

    def __init__(self, video_path: str, output_dir: Path):
        """
        Initialize scene analyzer.

        Args:
            video_path: Path to input video file
            output_dir: Directory to save intermediate results
        """
        self.video_path = str(video_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.metadata = None
        self.scenes = []

    def analyze(self) -> Dict[str, Any]:
        """
        Run complete scene analysis pipeline.

        Returns:
            dict: Analysis results with scenes, keyframes, and metadata

        Raises:
            RuntimeError: If video cannot be analyzed
        """
        logger.info(f"Starting scene analysis: {self.video_path}")

        # Step 1: Get video metadata
        logger.info("Getting video metadata...")
        self.metadata = get_video_info(self.video_path)

        logger.info(f"Video info: {self.metadata['width']}x{self.metadata['height']} "
                   f"@ {self.metadata['fps']:.2f} fps, "
                   f"{self.metadata['duration']:.1f}s "
                   f"({self.metadata['frame_count']} frames)")

        # Step 2: Detect scenes
        logger.info("Detecting scene boundaries...")
        self.scenes = self._detect_scenes()

        logger.info(f"Detected {len(self.scenes)} scenes")

        # Step 3: Extract keyframes for each scene
        logger.info("Extracting keyframes...")
        keyframe_indices = self._extract_and_assign_keyframes()

        logger.info(f"Extracted {len(keyframe_indices)} total keyframes")

        # Step 4: Compile results
        results = {
            "video_path": self.video_path,
            "total_frames": self.metadata['frame_count'],
            "fps": self.metadata['fps'],
            "duration_seconds": self.metadata['duration'],
            "width": self.metadata['width'],
            "height": self.metadata['height'],
            "scenes": self.scenes,
            "total_scenes": len(self.scenes)
        }

        # Step 5: Save to JSON
        output_file = self.output_dir / f"{Path(self.video_path).stem}_scenes.json"
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)

        logger.success(f"Scene analysis complete: {output_file}")
        logger.info(f"Summary: {len(self.scenes)} scenes, "
                   f"{len(keyframe_indices)} keyframes")

        return results

    def _detect_scenes(self) -> List[Dict[str, Any]]:
        """
        Detect scene boundaries using PySceneDetect's AdaptiveDetector.

        The AdaptiveDetector uses adaptive thresholding on frame-by-frame
        content changes to find scene cuts. It's more robust than threshold-based
        detectors for videos with varying lighting conditions.

        Returns:
            list: Scene information with start/end frames and timestamps
        """
        logger.info("Running PySceneDetect adaptive detector...")

        try:
            # Detect scenes using AdaptiveDetector
            # This returns a list of (start_time, end_time) tuples
            scene_list = detect(self.video_path, AdaptiveDetector())

            if not scene_list:
                # No scene cuts detected - treat entire video as one scene
                logger.warning("No scene cuts detected, treating video as single scene")
                # Create mock time objects for single scene
                frame_count = self.metadata['frame_count']
                duration = self.metadata['duration']
                scene_list = [
                    (
                        type('Time', (), {'get_frames': lambda self=None: 0, 'get_seconds': lambda self=None: 0.0})(),
                        type('Time', (), {
                            'get_frames': lambda self=None, fc=frame_count: fc,
                            'get_seconds': lambda self=None, d=duration: d
                        })()
                    )
                ]

        except Exception as e:
            logger.error(f"Scene detection failed: {e}")
            # Fallback: single scene
            logger.warning("Falling back to single scene")
            frame_count = self.metadata['frame_count']
            duration = self.metadata['duration']
            scene_list = [
                (
                    type('Time', (), {'get_frames': lambda self=None: 0, 'get_seconds': lambda self=None: 0.0})(),
                    type('Time', (), {
                        'get_frames': lambda self=None, fc=frame_count: fc,
                        'get_seconds': lambda self=None, d=duration: d
                    })()
                )
            ]

        # Convert to our format
        scenes = []
        for i, (start_time, end_time) in enumerate(scene_list):
            start_frame = start_time.get_frames()
            end_frame = end_time.get_frames()
            start_sec = start_time.get_seconds()
            end_sec = end_time.get_seconds()

            duration = end_sec - start_sec
            num_frames = end_frame - start_frame

            scene = {
                "scene_id": i,
                "start_frame": start_frame,
                "end_frame": end_frame,
                "start_time": round(start_sec, 2),
                "end_time": round(end_sec, 2),
                "duration": round(duration, 2),
                "num_frames": num_frames,
                "keyframes": [],  # Will be populated in next step
                "motion_score": 0.0,  # Placeholder for future enhancement
                "description": f"Scene {i + 1}"
            }

            scenes.append(scene)

        return scenes

    def _extract_and_assign_keyframes(self) -> List[int]:
        """
        Extract keyframes and assign them to scenes.

        Extracts I-frames from the video and assigns each keyframe to the
        appropriate scene based on frame index.

        Returns:
            list: All keyframe indices
        """
        keyframes_dir = self.output_dir / "keyframes"
        keyframes_dir.mkdir(exist_ok=True)

        # Extract keyframes
        try:
            keyframe_indices = extract_keyframes(self.video_path, keyframes_dir)
        except Exception as e:
            logger.error(f"Keyframe extraction failed: {e}")
            keyframe_indices = []

        if not keyframe_indices:
            logger.warning("No keyframes extracted, will sample uniformly")
            # Fallback: sample frames uniformly (every 30th frame, ~1 per second at 30fps)
            fps = self.metadata['fps']
            sample_interval = int(fps) if fps > 1 else 30
            keyframe_indices = list(range(0, self.metadata['frame_count'], sample_interval))

        logger.info(f"Total keyframes: {len(keyframe_indices)}")

        # Assign keyframes to scenes
        for scene in self.scenes:
            scene_keyframes = [
                kf for kf in keyframe_indices
                if scene['start_frame'] <= kf <= scene['end_frame']
            ]
            scene['keyframes'] = scene_keyframes

            logger.debug(f"Scene {scene['scene_id']}: "
                        f"{len(scene_keyframes)} keyframes "
                        f"(frames {scene['start_frame']}-{scene['end_frame']})")

        return keyframe_indices


if __name__ == "__main__":
    """
    Validation: Test scene analysis on synthetic video.
    """
    import sys
    import subprocess
    import shutil

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 60)
    logger.info("Stage 1: Scene Analysis Validation")
    logger.info("=" * 60)

    # Create temporary directory for test
    test_dir = Path("test_stage1_output")
    test_dir.mkdir(exist_ok=True)

    try:
        # Create test video with scene changes
        logger.info("\n[Setup] Creating test video with multiple scenes...")

        test_video = test_dir / "test_scenes.mp4"

        # Create video with different patterns (simulating scene changes)
        # Scene 1: testsrc (0-2s)
        # Scene 2: rgbtestsrc (2-4s)
        # Scene 3: smptebars (4-6s)
        cmd = f"""
        ffmpeg -y \\
            -f lavfi -i testsrc=duration=2:size=640x480:rate=30 \\
            -f lavfi -i rgbtestsrc=duration=2:size=640x480:rate=30 \\
            -f lavfi -i smptebars=duration=2:size=640x480:rate=30 \\
            -filter_complex "[0:v][1:v][2:v]concat=n=3:v=1[outv]" \\
            -map "[outv]" -c:v libx264 -preset ultrafast {test_video}
        """

        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            logger.error(f"Failed to create test video: {result.stderr}")
            sys.exit(1)

        logger.success(f"Created test video: {test_video}")

        # Test: Run scene analysis
        logger.info("\n[Test] Running scene analysis...")

        analyzer = SceneAnalyzer(
            str(test_video),
            test_dir / "work"
        )

        results = analyzer.analyze()

        # Validate results
        logger.info("\n[Validation] Checking results...")

        # Check structure
        assert 'total_scenes' in results, "Missing 'total_scenes' in results"
        assert 'scenes' in results, "Missing 'scenes' in results"
        assert 'fps' in results, "Missing 'fps' in results"

        # Check scenes
        assert results['total_scenes'] > 0, "Should detect at least 1 scene"
        logger.info(f"✓ Detected {results['total_scenes']} scenes")

        # Check each scene
        for scene in results['scenes']:
            assert 'scene_id' in scene, "Scene missing 'scene_id'"
            assert 'start_frame' in scene, "Scene missing 'start_frame'"
            assert 'end_frame' in scene, "Scene missing 'end_frame'"
            assert 'start_time' in scene, "Scene missing 'start_time'"
            assert 'end_time' in scene, "Scene missing 'end_time'"
            assert 'keyframes' in scene, "Scene missing 'keyframes'"

            assert scene['end_frame'] > scene['start_frame'], \
                "End frame should be after start frame"

            logger.info(f"✓ Scene {scene['scene_id']}: "
                       f"frames {scene['start_frame']}-{scene['end_frame']}, "
                       f"{len(scene['keyframes'])} keyframes")

        # Check output file
        output_file = test_dir / "work" / "test_scenes_scenes.json"
        assert output_file.exists(), "Output JSON file should exist"
        logger.info(f"✓ Output file created: {output_file}")

        # Verify file can be loaded
        with open(output_file, 'r') as f:
            loaded_data = json.load(f)
            assert loaded_data == results, "Loaded data should match results"

        logger.info(f"✓ JSON file valid and loadable")

        # Check keyframes directory
        keyframes_dir = test_dir / "work" / "keyframes"
        assert keyframes_dir.exists(), "Keyframes directory should exist"

        keyframe_files = list(keyframes_dir.glob('*.png'))
        logger.info(f"✓ Keyframes directory has {len(keyframe_files)} images")

        logger.info("\n" + "=" * 60)
        logger.success("✅ ALL VALIDATIONS PASSED")
        logger.success(f"Scene analysis detected {results['total_scenes']} scenes")
        logger.success(f"Extracted {len(keyframe_files)} keyframes")
        logger.info("=" * 60)

    except Exception as e:
        logger.exception(f"Validation failed: {e}")
        sys.exit(1)

    finally:
        # Cleanup
        logger.info("\n[Cleanup] Removing test files...")
        if test_dir.exists():
            shutil.rmtree(test_dir)
        logger.info("Cleanup complete")

    logger.info("\n✅ Stage 1: Scene Analysis - VALIDATED")
