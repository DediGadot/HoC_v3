"""
Debug Frame Selector

Selects representative frames for debug HTML visualization using a hybrid strategy:
1. VLM-triggered frames (first frame of each overlay type and annotation step)
2. Fixed 5-second interval frames (to fill gaps)

Author: Claude Code
Date: 2025-11-14
"""

from typing import List, Dict, Any, Tuple, Set
from loguru import logger


class DebugFrameSelector:
    """Selects frames for debug visualization using hybrid VLM + interval strategy."""

    def __init__(self, fps: float = 24.0, interval_seconds: int = 5):
        """
        Initialize frame selector.

        Args:
            fps: Video frames per second
            interval_seconds: Interval between fixed frames (default: 5 seconds)
        """
        self.fps = fps
        self.interval_seconds = interval_seconds
        logger.debug(f"DebugFrameSelector initialized: fps={fps}, interval={interval_seconds}s")

    def select_frames(
        self,
        annotations: List[Dict[str, Any]],
        overlays: List[Dict[str, Any]],
        total_frames: int
    ) -> List[Tuple[int, str, Dict[str, Any]]]:
        """
        Select frames using hybrid strategy.

        Args:
            annotations: List of annotation dictionaries with start_frame, end_frame, etc.
            overlays: List of predictive overlay dictionaries
            total_frames: Total number of frames in video

        Returns:
            List of tuples: (frame_idx, trigger_type, metadata)
            trigger_type: 'vlm_step', 'vlm_overlay', 'interval'
            metadata: Additional info about why this frame was selected
        """
        selected = {}  # frame_idx -> (trigger_type, metadata)

        # 1. Get VLM-triggered frames
        vlm_frames = self._get_vlm_triggered_frames(annotations, overlays)
        for frame_idx, trigger_type, metadata in vlm_frames:
            selected[frame_idx] = (trigger_type, metadata)

        # 2. Get interval frames (fill gaps only)
        interval_frames = self._get_interval_frames(total_frames, set(selected.keys()))
        for frame_idx, trigger_type, metadata in interval_frames:
            if frame_idx not in selected:  # Don't override VLM frames
                selected[frame_idx] = (trigger_type, metadata)

        # 3. Sort by frame index and convert to list
        result = [
            (frame_idx, trigger_type, metadata)
            for frame_idx, (trigger_type, metadata) in sorted(selected.items())
        ]

        logger.info(f"Selected {len(result)} frames: {len(vlm_frames)} VLM + {len(interval_frames)} interval")
        return result

    def _get_vlm_triggered_frames(
        self,
        annotations: List[Dict[str, Any]],
        overlays: List[Dict[str, Any]]
    ) -> List[Tuple[int, str, Dict[str, Any]]]:
        """
        Get frames triggered by VLM annotations and overlays.

        Returns first frame of:
        - Each annotation step (priority)
        - ALL overlay frames (up to 5 per type to avoid cluttering dashboard)

        Args:
            annotations: List of annotations
            overlays: List of predictive overlays

        Returns:
            List of (frame_idx, 'vlm_step' or 'vlm_overlay', metadata)
        """
        frames_dict = {}  # Use dict to handle duplicates (steps override overlays)
        overlay_type_counts = {}  # Track how many of each type we've added

        # First: Add overlay frames (will be overridden by steps if same frame)
        for overlay in overlays:
            overlay_type = overlay.get('type', 'unknown')
            # Overlays use trigger_frame (not start_frame)
            trigger_frame = overlay.get('trigger_frame', 0)

            # Limit to first 5 overlays per type to avoid dashboard clutter
            count = overlay_type_counts.get(overlay_type, 0)
            if count < 5:
                overlay_type_counts[overlay_type] = count + 1

                # Try multiple fields for message text (overlays store messages differently)
                message_text = (
                    overlay.get('message', '') or
                    overlay.get('text', '') or
                    overlay.get('instruction', '') or
                    ''
                )
                metadata = {
                    'overlay_type': overlay_type,
                    'message': message_text[:50],  # Truncate long messages
                    'confidence': overlay.get('confidence', 1.0)
                }
                frames_dict[trigger_frame] = ('vlm_overlay', metadata)
                logger.debug(f"VLM overlay frame {trigger_frame}: {overlay_type}")

        # Second: Add step frames (override overlays at same frame)
        for ann in annotations:
            start_frame = ann.get('start_frame', 0)
            metadata = {
                'title': ann.get('title', 'Unknown Step'),
                'step_id': ann.get('step_id', 0),
                'confidence': ann.get('confidence', 1.0)
            }
            frames_dict[start_frame] = ('vlm_step', metadata)  # Override any overlay at this frame
            logger.debug(f"VLM step frame {start_frame}: {metadata['title']}")

        # Convert dict to list of tuples
        return [(frame_idx, trigger_type, metadata)
                for frame_idx, (trigger_type, metadata) in frames_dict.items()]

    def _get_interval_frames(
        self,
        total_frames: int,
        exclude_frames: Set[int]
    ) -> List[Tuple[int, str, Dict[str, Any]]]:
        """
        Get fixed interval frames.

        Args:
            total_frames: Total frames in video
            exclude_frames: Frames to exclude (already selected by VLM)

        Returns:
            List of (frame_idx, 'interval', metadata)
        """
        frames = []
        interval_frames_count = int(self.fps * self.interval_seconds)

        for frame_idx in range(0, total_frames, interval_frames_count):
            if frame_idx not in exclude_frames:
                timestamp = frame_idx / self.fps
                metadata = {
                    'timestamp': f"{timestamp:.2f}s",
                    'interval': self.interval_seconds
                }
                frames.append((frame_idx, 'interval', metadata))
                logger.debug(f"Interval frame {frame_idx} @ {timestamp:.2f}s")

        return frames

    def get_trigger_badge_html(self, trigger_type: str, metadata: Dict[str, Any]) -> str:
        """
        Generate HTML badge for trigger type.

        Args:
            trigger_type: 'vlm_step', 'vlm_overlay', or 'interval'
            metadata: Associated metadata

        Returns:
            HTML string for badge
        """
        if trigger_type == 'vlm_step':
            title = metadata.get('title', 'Step')
            return f'<span class="trigger-badge vlm">⚡ VLM Step: {title}</span>'
        elif trigger_type == 'vlm_overlay':
            overlay_type = metadata.get('overlay_type', 'Overlay')
            return f'<span class="trigger-badge vlm">⚡ VLM Overlay: {overlay_type}</span>'
        else:  # interval
            timestamp = metadata.get('timestamp', '0.00s')
            return f'<span class="trigger-badge interval">⏱️ 5s Interval @ {timestamp}</span>'


if __name__ == "__main__":
    """Validation: Test frame selector with sample data."""
    import sys

    # Sample annotations (3 steps)
    annotations = [
        {'start_frame': 0, 'end_frame': 59, 'title': 'Chop Vegetables', 'step_id': 1, 'confidence': 0.95},
        {'start_frame': 60, 'end_frame': 103, 'title': 'Transfer to Pan', 'step_id': 2, 'confidence': 0.92},
        {'start_frame': 104, 'end_frame': 572, 'title': 'Stir-fry', 'step_id': 3, 'confidence': 0.96}
    ]

    # Sample overlays (different types) - using trigger_frame + duration_frames
    overlays = [
        {'trigger_frame': 0, 'duration_frames': 30, 'type': 'technique_highlight', 'message': 'Maintain 45° angle', 'confidence': 0.85},
        {'trigger_frame': 50, 'duration_frames': 20, 'type': 'preemptive_warning', 'message': 'Sharp knife - 2s', 'confidence': 0.90},
        {'trigger_frame': 100, 'duration_frames': 30, 'type': 'next_step_hint', 'message': 'Next: Transfer', 'confidence': 0.88},
        {'trigger_frame': 200, 'duration_frames': 50, 'type': 'technique_highlight', 'message': 'Stir continuously', 'confidence': 0.87},
    ]

    total_frames = 576  # 24 seconds @ 24fps

    # Create selector
    selector = DebugFrameSelector(fps=24, interval_seconds=5)

    # Select frames
    selected_frames = selector.select_frames(annotations, overlays, total_frames)

    # Validate results
    print("=" * 70)
    print("VALIDATION: Debug Frame Selector")
    print("=" * 70)

    print(f"\nTotal frames in video: {total_frames}")
    print(f"Frames selected: {len(selected_frames)}")

    vlm_count = sum(1 for _, t, _ in selected_frames if t.startswith('vlm'))
    interval_count = sum(1 for _, t, _ in selected_frames if t == 'interval')

    print(f"  - VLM-triggered: {vlm_count}")
    print(f"  - Interval: {interval_count}")

    print("\nSelected frames:")
    for frame_idx, trigger_type, metadata in selected_frames:
        timestamp = frame_idx / 24
        print(f"  Frame {frame_idx:4d} @ {timestamp:5.2f}s | {trigger_type:15s} | {metadata}")

    # Expected results
    # 3 steps + 2 unique overlay types (technique_highlight@0 overridden by step, only 2 others count)
    expected_vlm = 3 + 2  # 3 steps + 2 non-overlapping overlay types
    expected_interval = (total_frames // (24 * 5)) + 1  # Every 5s

    print("\n" + "=" * 70)
    print("VALIDATION RESULTS:")
    print("=" * 70)

    success = True

    # Check VLM count
    if vlm_count == expected_vlm:
        print(f"✅ VLM frames: {vlm_count} (expected: {expected_vlm})")
    else:
        print(f"❌ VLM frames: {vlm_count} (expected: {expected_vlm})")
        success = False

    # Check interval count (approximate, some may overlap with VLM)
    if interval_count <= expected_interval:
        print(f"✅ Interval frames: {interval_count} (expected: ≤{expected_interval})")
    else:
        print(f"⚠️  Interval frames: {interval_count} (expected: ≤{expected_interval})")

    # Check no duplicates
    frame_indices = [f for f, _, _ in selected_frames]
    if len(frame_indices) == len(set(frame_indices)):
        print("✅ No duplicate frames")
    else:
        print("❌ Duplicate frames detected!")
        success = False

    # Check sorted
    if frame_indices == sorted(frame_indices):
        print("✅ Frames are sorted")
    else:
        print("❌ Frames are not sorted!")
        success = False

    print("=" * 70)
    if success:
        print("✅ VALIDATION PASSED - Frame selector working correctly")
        sys.exit(0)
    else:
        print("❌ VALIDATION FAILED - Check implementation")
        sys.exit(1)
