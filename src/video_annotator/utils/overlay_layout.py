"""
Overlay Layout Manager - Prevents visual collisions between overlays

This module provides intelligent positioning for predictive overlays to ensure
they don't visually block each other when multiple overlays are active simultaneously.

Third-party packages:
- None (uses standard library only)

Sample input: List of predictive overlays with trigger_frame and type
Expected output: Same list with 'position' field added to each overlay
"""

from typing import List, Dict, Any
from loguru import logger


class OverlayLayoutManager:
    """
    Manages spatial layout of overlays to prevent visual blocking.

    Assigns positions to overlays based on:
    - Active overlays at each frame
    - Overlay type priorities (warnings > coaching > hints)
    - Available screen positions

    Example:
        >>> layout_mgr = OverlayLayoutManager()
        >>> positioned_overlays = layout_mgr.assign_positions(
        ...     predictive_overlays=[...],
        ...     total_frames=576
        ... )
    """

    # Position preferences by overlay type (12-position grid)
    # Grid layout: 3 rows (top, middle, bottom) × 4 columns (left, center-left, center-right, right)
    # First position = highest preference, fallback to next if occupied
    POSITION_PREFERENCES = {
        'technique_highlight': [
            'bottom-center-left', 'bottom-center-right', 'bottom-left', 'bottom-right',
            'middle-center-left', 'middle-center-right', 'middle-left', 'middle-right',
            'top-center-left', 'top-center-right'
        ],
        'next_step_hint': [
            'top-center-left', 'top-center-right', 'top-left', 'top-right',
            'middle-center-left', 'middle-center-right'
        ],
        'preemptive_warning': [
            'top-center-left', 'top-center-right', 'top-left', 'top-right'
        ],  # Highest priority - critical info
        'error_prevention': [
            'bottom-left', 'bottom-right', 'bottom-center-left', 'bottom-center-right'
        ],
    }

    # Z-ordering layers for overlay compositing
    # Lower number = rendered first (bottom layer)
    # Higher number = rendered last (top layer, never obscured)
    LAYER_PRIORITY = {
        'progress_bar': 1,          # Decorative - bottom layer
        'step_counter': 1,          # Decorative - bottom layer
        'next_step_hint': 2,        # Informational - middle layer
        'technique_highlight': 2,   # Informational - middle layer
        'error_prevention': 3,      # Critical - top layer
        'preemptive_warning': 3,    # Critical - top layer, always visible
    }

    def __init__(self):
        """Initialize layout manager."""
        self.position_history: Dict[int, List[str]] = {}  # frame -> [positions]

    def assign_positions(
        self,
        predictive_overlays: List[Dict[str, Any]],
        total_frames: int
    ) -> List[Dict[str, Any]]:
        """
        Assign positions to overlays to prevent blocking.

        This function:
        1. Builds a frame-to-overlays map to find simultaneous overlays
        2. For each overlay, finds the first available position from preferences
        3. Records position usage to prevent collisions

        Args:
            predictive_overlays: List of overlay dicts with trigger_frame, type, etc.
            total_frames: Total video frames (for validation)

        Returns:
            Modified overlay list with 'position' field added

        Example:
            >>> overlays = [
            ...     {'type': 'technique_highlight', 'trigger_frame': 5, 'duration': 'phase_based'},
            ...     {'type': 'technique_highlight', 'trigger_frame': 20, 'duration': 'phase_based'}
            ... ]
            >>> positioned = manager.assign_positions(overlays, 150)
            >>> positioned[0]['position']  # 'bottom-center'
            >>> positioned[1]['position']  # 'bottom-left' (center occupied)
        """
        # Validate inputs
        if total_frames <= 0:
            raise ValueError(f"total_frames must be positive, got {total_frames}")

        logger.info("📐 Assigning overlay positions to prevent blocking...")

        # Validate and clean overlay data
        valid_overlays = []
        for overlay in predictive_overlays:
            trigger_frame = overlay.get('trigger_frame', 0)
            duration = self._get_overlay_duration(overlay)

            # Validate frame values
            if trigger_frame < 0:
                logger.warning(f"Invalid trigger_frame {trigger_frame}, skipping overlay")
                continue
            if trigger_frame >= total_frames:
                logger.warning(f"trigger_frame {trigger_frame} exceeds total_frames {total_frames}, skipping overlay")
                continue
            if duration <= 0:
                logger.warning(f"Invalid duration {duration}, skipping overlay")
                continue

            # Ensure end frame doesn't exceed total frames
            end_frame = min(trigger_frame + duration, total_frames)
            if end_frame <= trigger_frame:
                logger.warning(f"Invalid duration range for overlay, skipping")
                continue

            # Update duration to be within bounds
            overlay['original_duration'] = duration  # Keep original for reference
            # The _get_overlay_duration method will return the correct bounded value
            valid_overlays.append(overlay)

        # Sort overlays by trigger frame for chronological processing
        sorted_overlays = sorted(
            valid_overlays,
            key=lambda o: o.get('trigger_frame', 0)
        )

        # Build frame-to-overlays map
        frame_overlays: Dict[int, List[Dict]] = {}
        for overlay in sorted_overlays:
            trigger_frame = overlay.get('trigger_frame', 0)
            duration = self._get_overlay_duration(overlay)

            for frame in range(trigger_frame, min(trigger_frame + duration, total_frames)):
                if frame >= total_frames:
                    break  # Don't exceed video bounds
                if frame not in frame_overlays:
                    frame_overlays[frame] = []
                frame_overlays[frame].append(overlay)

        # Assign positions
        collisions_avoided = 0
        fallback_count = 0

        for overlay in sorted_overlays:
            overlay_type = overlay.get('type', 'unknown')
            trigger_frame = overlay.get('trigger_frame', 0)
            duration = self._get_overlay_duration(overlay)

            # Get preferred positions for this type
            preferences = self.POSITION_PREFERENCES.get(
                overlay_type,
                ['bottom-center']  # Default fallback
            )

            # Find first available position
            assigned_position = None

            for preferred_pos in preferences:
                # Check if this position is available across overlay duration
                position_available = True

                for frame in range(trigger_frame, min(trigger_frame + duration, total_frames)):
                    used_positions = self.position_history.get(frame, [])
                    if preferred_pos in used_positions:
                        position_available = False
                        collisions_avoided += 1
                        break

                if position_available:
                    assigned_position = preferred_pos
                    break

            # Fallback: use preference even if occupied (better than crashing)
            if assigned_position is None:
                assigned_position = preferences[0]
                fallback_count += 1
                logger.warning(
                    f"⚠️  All {len(preferences)} positions occupied at frame {trigger_frame} "
                    f"for {overlay_type} - using fallback {assigned_position}"
                )

            # Assign position
            overlay['position'] = assigned_position

            # Assign Z-order layer for rendering priority
            overlay['layer'] = self.LAYER_PRIORITY.get(overlay_type, 2)  # Default to middle layer

            # Record position usage
            for frame in range(trigger_frame, min(trigger_frame + duration, total_frames)):
                if frame not in self.position_history:
                    self.position_history[frame] = []
                self.position_history[frame].append(assigned_position)

        logger.success(
            f"✓ Position assignment complete: {len(sorted_overlays)} overlays positioned, "
            f"{collisions_avoided} potential collisions avoided, "
            f"{fallback_count} fallback assignments"
        )

        return sorted_overlays

    def _get_overlay_duration(self, overlay: Dict[str, Any]) -> int:
        """
        Calculate overlay duration in frames.

        Args:
            overlay: Overlay dict with duration info

        Returns:
            int: Duration in frames

        Example:
            >>> overlay = {'duration': 'phase_based'}
            >>> manager._get_overlay_duration(overlay)
            90
        """
        if 'duration_frames' in overlay:
            duration = overlay['duration_frames']
        elif overlay.get('duration') == 'phase_based':
            duration = 90  # ~3 seconds at 30fps
        else:
            duration = 60  # Default 2 seconds

        # Ensure duration is positive
        return max(1, duration)


if __name__ == "__main__":
    """
    Validation: Test overlay layout manager with mock data.
    """
    import sys

    logger.info("=" * 70)
    logger.info("Overlay Layout Manager Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    # Test 1: Basic position assignment
    total_tests += 1
    logger.info("\n[Test 1] Basic position assignment...")

    manager = OverlayLayoutManager()
    test_overlays = [
        {
            'type': 'technique_highlight',
            'trigger_frame': 5,
            'duration': 'phase_based'
        }
    ]

    result = manager.assign_positions(test_overlays, 150)

    if 'position' not in result[0]:
        all_validation_failures.append("Test 1: Position not assigned")
    elif result[0]['position'] != 'bottom-center-left':  # Updated for 12-grid
        all_validation_failures.append(
            f"Test 1: Expected 'bottom-center-left', got '{result[0]['position']}'"
        )
    else:
        logger.success(f"✓ Position assigned: {result[0]['position']}")

    # Test 2: Collision avoidance
    total_tests += 1
    logger.info("\n[Test 2] Collision avoidance (overlapping overlays)...")

    manager2 = OverlayLayoutManager()
    overlapping_overlays = [
        {
            'type': 'technique_highlight',
            'trigger_frame': 5,
            'duration': 'phase_based'
        },
        {
            'type': 'technique_highlight',
            'trigger_frame': 20,  # Overlaps with first (5-95)
            'duration': 'phase_based'
        }
    ]

    result2 = manager2.assign_positions(overlapping_overlays, 150)

    pos1 = result2[0]['position']
    pos2 = result2[1]['position']

    if pos1 == pos2:
        all_validation_failures.append(
            f"Test 2: Overlapping overlays have same position '{pos1}'"
        )
    else:
        logger.success(f"✓ Different positions assigned: {pos1} vs {pos2}")

    # Test 3: Type-based preferences
    total_tests += 1
    logger.info("\n[Test 3] Type-based position preferences...")

    manager3 = OverlayLayoutManager()
    mixed_overlays = [
        {
            'type': 'preemptive_warning',
            'trigger_frame': 10,
            'duration_frames': 60
        },
        {
            'type': 'technique_highlight',
            'trigger_frame': 10,
            'duration_frames': 90
        }
    ]

    result3 = manager3.assign_positions(mixed_overlays, 150)

    # preemptive_warning should get top-center-left (first in 12-grid preferences)
    # technique_highlight should get bottom-center-left (first in 12-grid preferences)
    warning_pos = result3[0]['position']
    coaching_pos = result3[1]['position']

    if warning_pos != 'top-center-left':  # Updated for 12-grid
        all_validation_failures.append(
            f"Test 3: Warning should be 'top-center-left', got '{warning_pos}'"
        )
    elif coaching_pos != 'bottom-center-left':  # Updated for 12-grid
        all_validation_failures.append(
            f"Test 3: Coaching should be 'bottom-center-left', got '{coaching_pos}'"
        )
    else:
        logger.success(f"✓ Type preferences respected: warning={warning_pos}, coaching={coaching_pos}")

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
        logger.success("Overlay layout manager is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
