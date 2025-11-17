"""
Debug Caption Renderer for VLM Overlay Messages - 3-Tier Banner System

This module provides a 3-tier stacked caption display system for VLM (Vision Language Model)
overlay messages in debug videos. VLM messages are grouped by urgency (CRITICAL, IMPORTANT,
INFORMATIONAL) and displayed as color-coded banners at the bottom of the video.

Features:
- 3 stacked banners: Red (critical) → Yellow (important) → Blue (informational)
- Color-coded by message urgency using traffic light semantics
- 94% opacity backgrounds for maximum readability
- ASCII-only icons (no Unicode emojis - prevents rendering issues)
- Dynamic banner display (only show active tiers, no placeholders)
- Tier-based message selection (max 1 message per tier)

Message Tier Mapping:
- CRITICAL: preemptive_warning, error_prevention (Red banner, bottom position)
- IMPORTANT: next_step_hint, technique_highlight (Yellow banner, middle position)
- INFORMATIONAL: progress_estimate, skill_indicator (Blue banner, top position)

Usage:
    renderer = DebugCaptionRenderer(frame_width=1280, frame_height=880)

    # Add captions as overlays become active
    renderer.add_caption(
        message="Keep your wrist straight for better control",
        caption_type="technique_highlight",
        frame_idx=150,
        duration_frames=90
    )

    # Render captions on each frame (up to 3 banners stacked)
    frame_with_captions = renderer.render_frame(frame, current_frame_idx)

Expected Output:
    Video frame with 0-3 stacked banners at bottom:
    - Each banner: 42px height, full-width colored background, white text
    - 2px spacing between banners
    - Total stack height: 130px (when all 3 banners visible)
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from enum import Enum
import cv2
import numpy as np
from loguru import logger


class MessageTier(Enum):
    """VLM message urgency tiers for 3-banner display system."""
    CRITICAL = "CRITICAL"           # Bottom banner (most prominent)
    IMPORTANT = "IMPORTANT"         # Middle banner
    INFORMATIONAL = "INFORMATIONAL" # Top banner (least prominent)


@dataclass
class CaptionConfig:
    """Configuration constants for 3-tier caption rendering."""

    # Banner dimensions
    banner_height: int = 42          # Individual banner height (reduced from 50)
    banner_gap: int = 2              # Vertical spacing between banners
    max_banners: int = 3             # Maximum simultaneous banners

    # Typography
    font_face: int = cv2.FONT_HERSHEY_SIMPLEX
    font_scale: float = 0.70         # Reduced from 0.85 for 3-banner fit
    font_thickness: int = 2
    outline_thickness: int = 4       # Increased from 3 for better contrast

    # Positioning
    text_padding_left: int = 20
    text_baseline_offset: int = 28   # Vertical center within 42px banner
    icon_text_gap: int = 12

    # Text limits
    max_message_length: int = 110    # Character limit before truncation

    # Color scheme - Traffic light semantics (BGR format for OpenCV)
    critical_bg: Tuple[int, int, int] = (58, 30, 196)      # Dark red #C41E3A
    important_bg: Tuple[int, int, int] = (16, 137, 214)    # Dark amber #D68910
    info_bg: Tuple[int, int, int] = (123, 77, 30)          # Dark blue #1E4D7B

    text_white: Tuple[int, int, int] = (255, 255, 255)
    text_black: Tuple[int, int, int] = (0, 0, 0)

    opacity: float = 0.94            # Background opacity (increased from 0.92)

    # Banner Y-positions in 1280x880 debug video frame
    # Main video area is 720px (80px top panel + 720px video + 80px bottom panel)
    # Banners positioned in bottom portion of main video area
    info_y: int = 546                # Top of 3-banner stack
    important_y: int = 590           # Middle banner (546 + 42 + 2)
    critical_y: int = 634            # Bottom banner (590 + 42 + 2)


class ASCIIIcons:
    """ASCII-only icons for VLM message types (eliminates Unicode emoji rendering issues)."""

    # Critical tier icons
    PREEMPTIVE_WARNING = "[!]"
    ERROR_PREVENTION = "[X]"

    # Important tier icons
    NEXT_STEP_HINT = "[>>]"
    TECHNIQUE_HIGHLIGHT = "[*]"

    # Informational tier icons
    PROGRESS_ESTIMATE = "[~]"
    SKILL_INDICATOR = "[=]"

    DEFAULT = "[?]"

    @staticmethod
    def get_icon(message_type: str) -> str:
        """Retrieve ASCII icon for given message type."""
        icon_map = {
            'preemptive_warning': ASCIIIcons.PREEMPTIVE_WARNING,
            'error_prevention': ASCIIIcons.ERROR_PREVENTION,
            'next_step_hint': ASCIIIcons.NEXT_STEP_HINT,
            'technique_highlight': ASCIIIcons.TECHNIQUE_HIGHLIGHT,
            'progress_estimate': ASCIIIcons.PROGRESS_ESTIMATE,
            'skill_indicator': ASCIIIcons.SKILL_INDICATOR,
        }
        return icon_map.get(message_type, ASCIIIcons.DEFAULT)


class VLMMessageCategorizer:
    """Maps VLM message types to display tiers."""

    TIER_MAPPING = {
        MessageTier.CRITICAL: [
            'preemptive_warning',
            'error_prevention'
        ],
        MessageTier.IMPORTANT: [
            'next_step_hint',
            'technique_highlight'
        ],
        MessageTier.INFORMATIONAL: [
            'progress_estimate',
            'skill_indicator'
        ]
    }

    @staticmethod
    def categorize(message_type: str) -> MessageTier:
        """Assign message to appropriate display tier."""
        for tier, types in VLMMessageCategorizer.TIER_MAPPING.items():
            if message_type in types:
                return tier
        return MessageTier.INFORMATIONAL  # Default fallback


@dataclass
class Caption:
    """Represents a single caption to be displayed."""
    message: str
    caption_type: str
    start_frame: int
    duration_frames: int
    tier: MessageTier
    color: Tuple[int, int, int]
    text_color: Tuple[int, int, int]
    outline_color: Tuple[int, int, int]
    icon: str
    confidence: Optional[float] = None
    metadata: Optional[str] = None

    @property
    def end_frame(self) -> int:
        """Calculate the last frame this caption should be visible."""
        return self.start_frame + self.duration_frames


class DebugCaptionRenderer:
    """
    Renders VLM overlay messages as 3-tier stacked captions at the bottom of debug videos.

    This renderer transforms VLM overlays into a unified, tier-based caption display system
    optimized for debugging and analysis. Messages are grouped by urgency and displayed
    with color-coded banners.
    """

    def __init__(self, frame_width: int, frame_height: int):
        """
        Initialize the 3-tier caption renderer.

        Args:
            frame_width: Width of video frame in pixels
            frame_height: Height of video frame in pixels
        """
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.config = CaptionConfig()
        self.captions: List[Caption] = []

        logger.info(
            f"DebugCaptionRenderer initialized: {frame_width}x{frame_height}, "
            f"3-tier banner system, {int(self.config.opacity * 100)}% opacity"
        )

    def add_caption(
        self,
        message: str,
        caption_type: str,
        frame_idx: int,
        duration_frames: int,
        confidence: Optional[float] = None,
        metadata: Optional[str] = None
    ) -> None:
        """
        Add a new caption to the render queue.

        Args:
            message: Text content of the caption (emojis will be stripped)
            caption_type: Type of overlay (technique_highlight, preemptive_warning, etc.)
            frame_idx: Frame where caption should first appear
            duration_frames: How many frames to display caption
            confidence: Optional confidence score (0.0-1.0)
            metadata: Optional metadata string (e.g., "Frame 150-240")
        """
        # Strip any Unicode emojis from message
        message = self._strip_emojis(message)

        # Categorize message into tier
        tier = VLMMessageCategorizer.categorize(caption_type)

        # Get banner colors based on tier
        if tier == MessageTier.CRITICAL:
            bg_color = self.config.critical_bg
            text_color = self.config.text_white
            outline_color = self.config.text_black
        elif tier == MessageTier.IMPORTANT:
            bg_color = self.config.important_bg
            text_color = self.config.text_black
            outline_color = self.config.text_white
        else:  # INFORMATIONAL
            bg_color = self.config.info_bg
            text_color = self.config.text_white
            outline_color = self.config.text_black

        # Get ASCII icon
        icon = ASCIIIcons.get_icon(caption_type)

        caption = Caption(
            message=message,
            caption_type=caption_type,
            start_frame=frame_idx,
            duration_frames=duration_frames,
            tier=tier,
            color=bg_color,
            text_color=text_color,
            outline_color=outline_color,
            icon=icon,
            confidence=confidence,
            metadata=metadata
        )

        self.captions.append(caption)
        logger.debug(
            f"Caption added: [{caption_type}] tier={tier.value}, "
            f"frame {frame_idx}-{caption.end_frame}, message: {message[:50]}..."
        )

    def _strip_emojis(self, text: str) -> str:
        """
        Remove Unicode emojis from text (prevents OpenCV rendering issues).

        Args:
            text: Input text that may contain emojis

        Returns:
            Text with all emojis removed
        """
        # Remove characters outside basic printable ASCII range (0x20-0x7E)
        # This eliminates emojis while preserving standard text
        # Also keep common Latin-1 characters (0xA0-0xFF for accented chars)
        cleaned = []
        for char in text:
            code = ord(char)
            if (0x20 <= code <= 0x7E) or (0xA0 <= code <= 0xFF):
                cleaned.append(char)
            elif code in (0x09, 0x0A, 0x0D):  # Keep tabs and newlines
                cleaned.append(char)
        return ''.join(cleaned)

    def _select_display_messages(self, frame_idx: int) -> Dict[MessageTier, Caption]:
        """
        Select up to 3 messages for display (one per tier).

        Args:
            frame_idx: Current frame index

        Returns:
            Dictionary mapping tiers to selected captions
        """
        # Get all active captions for this frame
        active = [c for c in self.captions if c.start_frame <= frame_idx <= c.end_frame]

        if not active:
            return {}

        # Group messages by tier
        tiered_messages: Dict[MessageTier, List[Caption]] = {
            MessageTier.CRITICAL: [],
            MessageTier.IMPORTANT: [],
            MessageTier.INFORMATIONAL: []
        }

        for caption in active:
            tiered_messages[caption.tier].append(caption)

        # Select most recent message from each tier
        selected: Dict[MessageTier, Caption] = {}

        for tier, messages in tiered_messages.items():
            if messages:
                # Sort by start_frame (most recent first)
                messages.sort(key=lambda m: m.start_frame, reverse=True)
                selected[tier] = messages[0]

        return selected

    def render_frame(self, frame: np.ndarray, frame_idx: int) -> np.ndarray:
        """
        Render up to 3 caption banners on the given frame (one per tier).

        Args:
            frame: Video frame to render captions on (modified in-place)
            frame_idx: Current frame index

        Returns:
            Frame with banner(s) rendered
        """
        # Select messages for display (max 3, one per tier)
        selected = self._select_display_messages(frame_idx)

        if not selected:
            return frame

        # Banner rendering specifications
        banner_specs = [
            {
                'tier': MessageTier.INFORMATIONAL,
                'y_pos': self.config.info_y,
            },
            {
                'tier': MessageTier.IMPORTANT,
                'y_pos': self.config.important_y,
            },
            {
                'tier': MessageTier.CRITICAL,
                'y_pos': self.config.critical_y,
            }
        ]

        # Render each active banner
        for spec in banner_specs:
            tier = spec['tier']

            if tier not in selected:
                continue  # Skip empty tiers

            self._render_single_banner(
                frame=frame,
                caption=selected[tier],
                y_position=spec['y_pos']
            )

        return frame

    def _render_single_banner(
        self,
        frame: np.ndarray,
        caption: Caption,
        y_position: int
    ) -> None:
        """
        Render a single caption banner on the frame.

        Args:
            frame: Video frame to draw on (1280x880)
            caption: Caption to render
            y_position: Y-coordinate for banner top edge
        """
        # Create semi-transparent background overlay
        overlay = frame.copy()
        cv2.rectangle(
            overlay,
            (0, y_position),
            (self.frame_width, y_position + self.config.banner_height),
            caption.color,
            -1  # Filled rectangle
        )

        # Blend overlay with original frame
        cv2.addWeighted(
            overlay, self.config.opacity,
            frame, 1 - self.config.opacity,
            0, frame
        )

        # Format message text with icon
        text = f"{caption.icon} {caption.message}"

        # Truncate if exceeds max length
        if len(text) > self.config.max_message_length:
            text = text[:self.config.max_message_length - 3] + "..."

        # Calculate text position (baseline)
        text_x = self.config.text_padding_left
        text_y = y_position + self.config.text_baseline_offset

        # Draw text outline (for contrast)
        cv2.putText(
            frame, text,
            (text_x, text_y),
            self.config.font_face,
            self.config.font_scale,
            caption.outline_color,
            self.config.outline_thickness,
            cv2.LINE_AA
        )

        # Draw main text
        cv2.putText(
            frame, text,
            (text_x, text_y),
            self.config.font_face,
            self.config.font_scale,
            caption.text_color,
            self.config.font_thickness,
            cv2.LINE_AA
        )

    def get_stats(self) -> Dict:
        """
        Get statistics about caption rendering.

        Returns:
            Dictionary with caption statistics
        """
        total_captions = len(self.captions)
        by_type = {}
        by_tier = {tier: 0 for tier in MessageTier}

        for caption in self.captions:
            by_type[caption.caption_type] = by_type.get(caption.caption_type, 0) + 1
            by_tier[caption.tier] += 1

        return {
            'total_captions': total_captions,
            'by_type': by_type,
            'by_tier': {tier.value: count for tier, count in by_tier.items()},
            'max_banners': self.config.max_banners,
            'background_opacity': f"{int(self.config.opacity * 100)}%"
        }


if __name__ == "__main__":
    """
    Validation: Test 3-tier caption rendering with synthetic data.
    """
    import sys

    # Track validation failures
    all_validation_failures = []
    total_tests = 0

    print("=" * 80)
    print("VALIDATION: Debug Caption Renderer - 3-Tier Banner System")
    print("=" * 80)

    # Test 1: Initialization
    total_tests += 1
    print("\n[Test 1/7] Initializing 3-tier renderer...")
    try:
        renderer = DebugCaptionRenderer(frame_width=1280, frame_height=880)
        if renderer.config.max_banners != 3:
            all_validation_failures.append(
                f"Test 1: Expected 3 max banners, got {renderer.config.max_banners}"
            )
        elif renderer.config.banner_height != 42:
            all_validation_failures.append(
                f"Test 1: Expected 42px banner height, got {renderer.config.banner_height}"
            )
        else:
            print(f"✓ Renderer created: {renderer.frame_width}x{renderer.frame_height}")
            print(f"  Config: {renderer.config.max_banners} max banners, "
                  f"{renderer.config.banner_height}px height, "
                  f"{int(renderer.config.opacity * 100)}% opacity")
    except Exception as e:
        all_validation_failures.append(f"Test 1 (Initialization): {e}")

    # Test 2: Tier categorization
    total_tests += 1
    print("\n[Test 2/7] Testing tier categorization...")
    try:
        test_mappings = [
            ('preemptive_warning', MessageTier.CRITICAL),
            ('error_prevention', MessageTier.CRITICAL),
            ('next_step_hint', MessageTier.IMPORTANT),
            ('technique_highlight', MessageTier.IMPORTANT),
            ('progress_estimate', MessageTier.INFORMATIONAL),
            ('skill_indicator', MessageTier.INFORMATIONAL),
        ]

        categorization_failures = []
        for msg_type, expected_tier in test_mappings:
            actual_tier = VLMMessageCategorizer.categorize(msg_type)
            if actual_tier != expected_tier:
                categorization_failures.append(
                    f"{msg_type} -> {actual_tier.value} (expected {expected_tier.value})"
                )

        if categorization_failures:
            all_validation_failures.append(
                f"Test 2 (Tier categorization): {', '.join(categorization_failures)}"
            )
        else:
            print(f"✓ All 6 message types correctly categorized")
            print(f"  CRITICAL: preemptive_warning, error_prevention")
            print(f"  IMPORTANT: next_step_hint, technique_highlight")
            print(f"  INFORMATIONAL: progress_estimate, skill_indicator")
    except Exception as e:
        all_validation_failures.append(f"Test 2 (Tier categorization): {e}")

    # Test 3: ASCII icon system
    total_tests += 1
    print("\n[Test 3/7] Testing ASCII icon system...")
    try:
        icon_tests = [
            ('preemptive_warning', '[!]'),
            ('error_prevention', '[X]'),
            ('next_step_hint', '[>>]'),
            ('technique_highlight', '[*]'),
            ('progress_estimate', '[~]'),
            ('skill_indicator', '[=]'),
        ]

        icon_failures = []
        for msg_type, expected_icon in icon_tests:
            actual_icon = ASCIIIcons.get_icon(msg_type)
            if actual_icon != expected_icon:
                icon_failures.append(f"{msg_type} -> {actual_icon} (expected {expected_icon})")

        if icon_failures:
            all_validation_failures.append(f"Test 3 (ASCII icons): {', '.join(icon_failures)}")
        else:
            print(f"✓ All icons are ASCII-only (no Unicode)")
            for msg_type, expected_icon in icon_tests:
                print(f"  {msg_type}: {expected_icon}")
    except Exception as e:
        all_validation_failures.append(f"Test 3 (ASCII icons): {e}")

    # Test 4: Emoji stripping
    total_tests += 1
    print("\n[Test 4/7] Testing emoji stripping...")
    try:
        test_messages = [
            ("⚠️ Warning message", " Warning message"),
            ("Normal text without emojis", "Normal text without emojis"),
            ("🔥 Hot surface 🔥", " Hot surface "),
        ]

        emoji_failures = []
        for input_msg, expected_output in test_messages:
            actual_output = renderer._strip_emojis(input_msg)
            if actual_output != expected_output:
                emoji_failures.append(
                    f"'{input_msg}' -> '{actual_output}' (expected '{expected_output}')"
                )

        if emoji_failures:
            all_validation_failures.append(f"Test 4 (Emoji stripping): {', '.join(emoji_failures)}")
        else:
            print(f"✓ Emoji stripping works correctly")
            print(f"  Input: '⚠️ Warning' → Output: ' Warning'")
    except Exception as e:
        all_validation_failures.append(f"Test 4 (Emoji stripping): {e}")

    # Test 5: Adding captions across all tiers
    total_tests += 1
    print("\n[Test 5/7] Adding captions across all 3 tiers...")
    try:
        test_captions = [
            ("technique_highlight", "Keep your wrist straight for better control", 100, 250),
            ("preemptive_warning", "⚠️ Hot surface ahead - use protective gloves", 100, 250),
            ("next_step_hint", "Next: Apply pressure gradually", 100, 250),
            ("error_prevention", "Avoid common mistake: don't rush this step", 100, 250),
            ("progress_estimate", "Recipe progress: 42% complete", 100, 250),
            ("skill_indicator", "Difficulty: Advanced", 100, 250),
        ]

        for caption_type, message, start, duration in test_captions:
            renderer.add_caption(message, caption_type, start, duration, confidence=0.85)

        stats = renderer.get_stats()
        if stats['total_captions'] != 6:
            all_validation_failures.append(
                f"Test 5: Expected 6 captions, got {stats['total_captions']}"
            )
        elif stats['by_tier']['CRITICAL'] != 2:
            all_validation_failures.append(
                f"Test 5: Expected 2 CRITICAL captions, got {stats['by_tier']['CRITICAL']}"
            )
        elif stats['by_tier']['IMPORTANT'] != 2:
            all_validation_failures.append(
                f"Test 5: Expected 2 IMPORTANT captions, got {stats['by_tier']['IMPORTANT']}"
            )
        elif stats['by_tier']['INFORMATIONAL'] != 2:
            all_validation_failures.append(
                f"Test 5: Expected 2 INFORMATIONAL captions, got {stats['by_tier']['INFORMATIONAL']}"
            )
        else:
            print(f"✓ Added {stats['total_captions']} captions across 3 tiers")
            for tier_name, count in stats['by_tier'].items():
                print(f"  {tier_name}: {count} captions")
    except Exception as e:
        all_validation_failures.append(f"Test 5 (Adding captions): {e}")

    # Test 6: Message selection logic
    total_tests += 1
    print("\n[Test 6/7] Testing tier-based message selection...")
    try:
        # At frame 250, we should have messages from all 3 tiers active
        selected = renderer._select_display_messages(frame_idx=250)

        if len(selected) != 3:
            all_validation_failures.append(
                f"Test 6: Expected 3 tiers selected at frame 250, got {len(selected)}"
            )
        elif MessageTier.CRITICAL not in selected:
            all_validation_failures.append("Test 6: CRITICAL tier missing from selection")
        elif MessageTier.IMPORTANT not in selected:
            all_validation_failures.append("Test 6: IMPORTANT tier missing from selection")
        elif MessageTier.INFORMATIONAL not in selected:
            all_validation_failures.append("Test 6: INFORMATIONAL tier missing from selection")
        else:
            print(f"✓ Message selection correct at frame 250")
            print(f"  {len(selected)} tiers active:")
            for tier, caption in selected.items():
                print(f"    - {tier.value}: {caption.icon} {caption.message[:40]}...")
    except Exception as e:
        all_validation_failures.append(f"Test 6 (Message selection): {e}")

    # Test 7: Frame rendering with 3 banners
    total_tests += 1
    print("\n[Test 7/7] Testing 3-banner frame rendering...")
    try:
        # Create test frame (black image at 1280x880)
        test_frame = np.zeros((880, 1280, 3), dtype=np.uint8)

        # Render at frame 250 (should show 3 banners)
        result_frame = renderer.render_frame(test_frame.copy(), frame_idx=250)

        # Check that frame was modified
        if np.array_equal(test_frame, result_frame):
            all_validation_failures.append(
                "Test 7: Frame not modified (no banners rendered)"
            )
        else:
            print(f"✓ Frame rendering successful")
            print(f"  Frame shape: {result_frame.shape}")
            print(f"  Expected 3 banners rendered at frame 250")

            # Check non-zero pixels in bottom 200px (where banners should be)
            banner_region = result_frame[546:, :]  # From top banner position to bottom
            non_zero = np.count_nonzero(banner_region)
            print(f"  Non-zero pixels in banner region (Y=546-880): {non_zero:,}")

            if non_zero == 0:
                all_validation_failures.append(
                    "Test 7: No pixels modified in banner area"
                )

            # Save a sample frame for visual verification
            output_path = "/home/fiod/hoc_v3/test_3banner_sample.png"
            cv2.imwrite(output_path, result_frame)
            print(f"  Sample frame saved: {output_path}")
    except Exception as e:
        all_validation_failures.append(f"Test 7 (Frame rendering): {e}")

    # Final validation result
    print("\n" + "=" * 80)
    if all_validation_failures:
        print(f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:")
        for failure in all_validation_failures:
            print(f"  - {failure}")
        sys.exit(1)
    else:
        print(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        print("\n3-Tier Banner System Summary:")
        print(f"  • Banner dimensions: 42px × 1280px (3 banners = 130px total)")
        print(f"  • Color scheme: Red (critical) / Amber (important) / Blue (info)")
        print(f"  • Icons: ASCII-only [!], [X], [>>], [*], [~], [=]")
        print(f"  • Opacity: 94% for maximum readability")
        print(f"  • Message selection: Tier-based (max 1 per tier)")
        print("\nDebugCaptionRenderer is validated and ready for integration")
        sys.exit(0)
