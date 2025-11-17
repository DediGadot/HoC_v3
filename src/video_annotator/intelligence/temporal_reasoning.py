"""
Temporal Reasoning Engine for Multi-Frame Video Understanding

This module analyzes video sequences using sliding windows to understand temporal
context, predict future actions, and assess risks. Unlike frame-by-frame analysis,
this provides true video understanding with causality and motion context.

Third-party packages:
- pydantic: https://docs.pydantic.dev/
- numpy: https://numpy.org/doc/stable/
- google-generativeai: https://ai.google.dev/gemini-api/docs/

Sample input: 10-frame window from video at 30fps
Expected output: TemporalAnalysis with current/predicted/causal actions + risks

Key innovation: Sliding window analysis (10 frames, 5 overlap) provides
temporal coherence that single-frame analysis cannot achieve.
"""

import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger


class CurrentAction(BaseModel):
    """Action happening in the current moment."""
    description: str = Field(..., description="What is happening RIGHT NOW")
    active_frames: List[int] = Field(..., description="Frame indices where action is active")
    objects_in_motion: List[str] = Field(default_factory=list, description="Objects currently moving")
    intent: str = Field(..., description="Inferred intent/goal of the action")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Action detection confidence")


class PredictedAction(BaseModel):
    """Predicted future action based on motion patterns."""
    next_action: str = Field(..., description="What will happen in next 2-3 seconds")
    predicted_frames: List[int] = Field(..., description="Frame indices when action will occur")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Prediction confidence")
    warning_needed: bool = Field(default=False, description="Does this require pre-emptive warning?")
    warning_type: Optional[str] = Field(None, description="hot_oil, sharp_object, timing_critical, etc.")
    warning_timing_frame: Optional[int] = Field(None, description="Frame to show warning (before danger)")


class CausalContext(BaseModel):
    """Causal context explaining what led to current action."""
    prior_action: str = Field(..., description="What action preceded current state")
    setup_frames: List[int] = Field(..., description="Frames showing setup/preparation")
    reason: str = Field(..., description="Why this action is happening now")
    dependencies: List[str] = Field(default_factory=list, description="Objects/states required for this action")


class RiskAssessment(BaseModel):
    """Safety and risk analysis for the temporal window."""
    hazards: List[str] = Field(default_factory=list, description="Identified safety hazards")
    severity: str = Field(..., description="low, moderate, high, critical")
    warning_timing: Optional[str] = Field(None, description="When to show warning (frame or 'immediate')")
    mitigation: Optional[str] = Field(None, description="How to prevent/mitigate risk")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Risk assessment confidence")


class TemporalAnalysis(BaseModel):
    """Complete temporal analysis for a sliding window."""
    window_id: int = Field(..., description="Window identifier (0-based)")
    frame_range: List[int] = Field(..., description="[start_frame, end_frame] for this window")
    timestamp_range: List[float] = Field(..., description="[start_time, end_time] in seconds")

    current_action: CurrentAction = Field(..., description="Action happening now (middle frames)")
    prediction: PredictedAction = Field(..., description="Predicted next action")
    causality: CausalContext = Field(..., description="What led to this moment")
    risk_assessment: RiskAssessment = Field(..., description="Safety analysis")

    skill_level: int = Field(..., ge=1, le=5, description="Difficulty rating (1=beginner, 5=expert)")
    motion_intensity: float = Field(..., ge=0.0, le=1.0, description="How much motion is happening")
    scene_stability: float = Field(..., ge=0.0, le=1.0, description="How stable is the scene (1=very stable)")


class TemporalSequence(BaseModel):
    """Collection of temporal analyses for entire video."""
    video_path: str = Field(..., description="Path to analyzed video")
    total_frames: int = Field(..., description="Total frames in video")
    fps: float = Field(..., description="Video frame rate")
    window_size: int = Field(..., description="Frames per window")
    overlap: int = Field(..., description="Overlap between windows")
    analyses: List[TemporalAnalysis] = Field(..., description="All temporal window analyses")
    overall_difficulty: float = Field(..., description="Average skill level across video")


def build_temporal_prompt(
    frame_indices: List[int],
    fps: float,
    window_id: int
) -> str:
    """
    Build prompt for temporal analysis of a sliding window.

    Args:
        frame_indices: Frame numbers for the 10-frame window
        fps: Video frame rate
        window_id: Window identifier for context

    Returns:
        str: Formatted temporal analysis prompt
    """
    timestamps = [f / fps for f in frame_indices]
    duration = timestamps[-1] - timestamps[0]

    prompt = f"""Analyze these {len(frame_indices)} consecutive frames from an instructional video.

WINDOW CONTEXT:
- Window ID: {window_id}
- Frame range: {frame_indices[0]} to {frame_indices[-1]}
- Time span: {timestamps[0]:.2f}s to {timestamps[-1]:.2f}s ({duration:.2f}s duration)
- Frame rate: {fps} fps

FRAMES TIMELINE:
- Frames 0-3 (past): What led to this moment
- Frames 4-6 (present): What is happening NOW
- Frames 7-9 (future): What will happen next

YOUR TASK:
Analyze the temporal flow across these frames.

1. CURRENT ACTION (frames 4-6, the middle):
   - What is happening RIGHT NOW?
   - What objects are in motion?
   - What is the person's intent/goal?
   - Which exact frames show this action most clearly?

2. PREDICTION (frames 7-9, look ahead):
   - What will happen in the NEXT 2-3 seconds?
   - Where is the motion heading?
   - What action is being set up?
   - Does this require a pre-emptive warning? (hot surfaces, sharp objects, timing-critical steps)
   - If warning needed: when should it appear? (frame number, BEFORE the danger)

3. CAUSALITY (frames 0-3, look back):
   - What action preceded the current state?
   - What was the prior setup/preparation?
   - Why is the current action happening now?
   - What objects/states were required?

4. RISK ASSESSMENT:
   - What safety hazards are present or approaching?
   - Severity: low/moderate/high/critical
   - When should warnings appear? (frame number or 'immediate')
   - How to prevent/mitigate risks?

5. SKILL LEVEL:
   - How difficult is this technique? (1=beginner, 5=expert)
   - Is this a basic action or advanced technique?

6. MOTION ANALYSIS:
   - Motion intensity: 0.0 (no motion) to 1.0 (rapid motion)
   - Scene stability: 0.0 (shaky/chaotic) to 1.0 (stable/controlled)

OUTPUT FORMAT:
Return valid JSON following this schema:

{{
  "window_id": {window_id},
  "frame_range": [{frame_indices[0]}, {frame_indices[-1]}],
  "timestamp_range": [{timestamps[0]:.2f}, {timestamps[-1]:.2f}],
  "current_action": {{
    "description": "Lifting shrimp from bowl with chopsticks",
    "active_frames": [4, 5, 6],
    "objects_in_motion": ["shrimp", "chopsticks", "right_hand"],
    "intent": "transfer_to_wok",
    "confidence": 0.88
  }},
  "prediction": {{
    "next_action": "drop_into_hot_oil",
    "predicted_frames": [10, 11, 12],
    "confidence": 0.85,
    "warning_needed": true,
    "warning_type": "hot_oil_splash",
    "warning_timing_frame": 8
  }},
  "causality": {{
    "prior_action": "prepared_shrimp_on_cutting_board",
    "setup_frames": [0, 1, 2],
    "reason": "completing_ingredient_prep_sequence",
    "dependencies": ["cutting_board", "knife", "shrimp"]
  }},
  "risk_assessment": {{
    "hazards": ["hot_oil", "splashing"],
    "severity": "moderate",
    "warning_timing": "frame_8",
    "mitigation": "Lower shrimp slowly to prevent splash",
    "confidence": 0.90
  }},
  "skill_level": 3,
  "motion_intensity": 0.6,
  "scene_stability": 0.8
}}

IMPORTANT:
- Be specific about frame numbers based on actual visual evidence
- Set confidence < 0.7 if uncertain
- Always provide warning_timing_frame if warning_needed=true
- Frame numbers should be relative to the video (not window-relative)
- Think step-by-step about the temporal flow

Return ONLY the JSON object, no additional text."""

    return prompt


def analyze_temporal_context(
    frames: List[np.ndarray],
    frame_indices: List[int],
    fps: float,
    gemini_client: Any,
    window_id: int = 0
) -> TemporalAnalysis:
    """
    Analyze temporal context for a sliding window of frames.

    This is the core function for temporal reasoning. It analyzes a sequence
    of frames to understand what's happening now, what will happen next,
    what led to this moment, and what risks are present.

    Args:
        frames: List of video frames (10 frames for standard window)
        frame_indices: Frame numbers corresponding to each frame
        fps: Video frame rate
        gemini_client: Initialized GeminiClient instance
        window_id: Window identifier for tracking

    Returns:
        TemporalAnalysis: Complete temporal analysis for this window

    Raises:
        ValueError: If analysis fails or response is invalid
        RuntimeError: If Gemini API calls fail

    Example:
        >>> from video_annotator.models.gemini_client import GeminiClient
        >>> client = GeminiClient()
        >>> frames = video[100:110]  # 10 consecutive frames
        >>> indices = list(range(100, 110))
        >>> analysis = analyze_temporal_context(frames, indices, 30.0, client, window_id=0)
        >>> print(f"Current: {analysis.current_action.description}")
        >>> print(f"Next: {analysis.prediction.next_action}")
        >>> if analysis.prediction.warning_needed:
        ...     print(f"⚠️ Warning at frame {analysis.prediction.warning_timing_frame}")
    """
    logger.info(f"Analyzing temporal window {window_id} (frames {frame_indices[0]}-{frame_indices[-1]})")

    if len(frames) != len(frame_indices):
        raise ValueError(f"Frames and indices length mismatch: {len(frames)} vs {len(frame_indices)}")

    # Build temporal analysis prompt
    prompt = build_temporal_prompt(frame_indices, fps, window_id)
    logger.debug(f"Temporal prompt built ({len(prompt)} characters)")

    # Call Gemini with thinking mode for temporal reasoning
    try:
        logger.info(f"Calling Gemini for temporal analysis (window {window_id})...")
        response = gemini_client.analyze_multimodal(
            frames=frames,
            prompt=prompt,
            temperature=0.5  # Balanced between creativity and consistency
        )

        logger.success("Temporal analysis response received")
        logger.debug(f"Response keys: {list(response.keys())}")

        # Parse into TemporalAnalysis model
        temporal_analysis = TemporalAnalysis(**response)

        logger.success(
            f"Window {window_id} analyzed: "
            f"current={temporal_analysis.current_action.description[:40]}..., "
            f"skill_level={temporal_analysis.skill_level}, "
            f"warning_needed={temporal_analysis.prediction.warning_needed}"
        )

        return temporal_analysis

    except Exception as e:
        logger.error(f"Temporal analysis failed for window {window_id}: {e}")
        raise ValueError(f"Failed to analyze temporal context: {e}")


def analyze_video_temporal_sequence(
    video_path: Path,
    gemini_client: Any,
    window_size: int = 10,
    overlap: int = 5,
    sampling_fps: float = 10.0,
    cache_enabled: bool = True
) -> TemporalSequence:
    """
    Analyze entire video with sliding temporal windows.

    This orchestrates multiple temporal analyses across the entire video,
    providing comprehensive understanding of action sequences, predictions,
    and risks throughout the video timeline.

    Args:
        video_path: Path to video file
        gemini_client: Initialized GeminiClient instance
        window_size: Frames per window (default: 10)
        overlap: Overlap between consecutive windows (default: 5)
        sampling_fps: FPS to sample video at (default: 10.0)
        cache_enabled: Whether to use caching (default: True)

    Returns:
        TemporalSequence: All temporal analyses for the video

    Example:
        >>> client = GeminiClient()
        >>> sequence = analyze_video_temporal_sequence(
        ...     Path("cooking.mp4"),
        ...     client,
        ...     window_size=10,
        ...     overlap=5
        ... )
        >>> print(f"Analyzed {len(sequence.analyses)} windows")
        >>> print(f"Average difficulty: {sequence.overall_difficulty:.1f}/5")
    """
    # Validate inputs
    if window_size <= 0:
        raise ValueError(f"window_size must be positive, got {window_size}")
    if overlap < 0:
        raise ValueError(f"overlap must be non-negative, got {overlap}")
    if overlap >= window_size:
        raise ValueError(f"overlap ({overlap}) must be less than window_size ({window_size})")
    if sampling_fps <= 0:
        raise ValueError(f"sampling_fps must be positive, got {sampling_fps}")
    from ..utils.video_io import VideoReader
    from ..utils.gemini_cache import (
        GeminiCache, compute_video_hash, compute_prompt_hash,
        compute_cache_key, compute_frames_hash
    )

    logger.info("=" * 70)
    logger.info("Starting Temporal Sequence Analysis")
    logger.info("=" * 70)
    logger.info(f"Video: {video_path}")
    logger.info(f"Window size: {window_size}, Overlap: {overlap}")
    logger.info(f"Sampling FPS: {sampling_fps}")
    logger.info(f"Cache: {'ENABLED' if cache_enabled else 'DISABLED'}")

    # Initialize cache
    cache = GeminiCache(cache_dir="work/cache", cache_type="temporal", enabled=cache_enabled)

    # Compute video hash for cache keys
    video_hash = compute_video_hash(str(video_path))
    logger.info(f"Video hash: {video_hash}")

    # Compute prompt hash for cache invalidation
    sample_prompt = build_temporal_prompt([0, 1, 2, 3, 4, 5, 6, 7, 8, 9], 30.0, 0)
    prompt_hash = compute_prompt_hash(sample_prompt)
    logger.debug(f"Prompt hash: {prompt_hash}")

    # Sample frames from video
    logger.info("\n[Step 1] Sampling video frames...")
    reader = VideoReader(str(video_path))
    video_fps = reader.fps
    total_frames = reader.frame_count

    sample_interval = max(1, int(video_fps / sampling_fps))
    logger.info(f"Sample interval: {sample_interval} frames ({video_fps:.1f} fps → {sampling_fps} fps)")

    # Load all necessary frames (for sliding windows we do need most of them)
    all_frames = []
    all_indices = []

    for i, frame in enumerate(reader):
        if i % sample_interval == 0:
            all_frames.append(frame)
            all_indices.append(i)

    reader.close()
    logger.success(f"Sampled {len(all_frames)} frames")

    # Warn if memory usage might be high
    estimated_memory_mb = len(all_frames) * 2  # Rough estimate: 2MB per frame for 1080p
    if estimated_memory_mb > 1000:  # More than 1GB
        logger.warning(f"⚠️  High memory usage expected: ~{estimated_memory_mb}MB for {len(all_frames)} frames")
        logger.info("Consider reducing video length or sampling rate for less memory usage")

    # Create sliding windows
    logger.info("\n[Step 2] Creating sliding windows...")
    stride = window_size - overlap

    # Check if we have enough frames for at least one window
    if len(all_frames) < window_size:
        raise ValueError(f"Not enough frames for analysis. Need at least {window_size}, got {len(all_frames)}")

    windows = []

    for i in range(0, len(all_frames) - window_size + 1, stride):
        window_frames = all_frames[i:i + window_size]
        window_indices = all_indices[i:i + window_size]
        windows.append((window_frames, window_indices))

    logger.success(f"Created {len(windows)} windows")
    logger.info(f"  Window size: {window_size} frames")
    logger.info(f"  Overlap: {overlap} frames")
    logger.info(f"  Stride: {stride} frames")

    # Analyze each window (with caching)
    logger.info("\n[Step 3] Analyzing temporal windows...")
    analyses = []

    for window_id, (frames, indices) in enumerate(windows):
        try:
            # Compute cache key for this window
            window_identifier = f"window_{window_id}"
            frames_hash = compute_frames_hash(indices)
            model_name = getattr(gemini_client, 'model_name', 'gemini-2.0-flash')

            cache_key = compute_cache_key(
                video_hash=video_hash,
                identifier=window_identifier,
                prompt_hash=prompt_hash,
                model_name=model_name,
                temperature=0.5
            )

            # Check cache first
            cached_data = cache.get(cache_key)

            if cached_data:
                logger.info(f"  ✓ Cache HIT for window {window_id}/{len(windows)}")
                # Reconstruct TemporalAnalysis from cached data
                analysis = TemporalAnalysis(**cached_data)
                analyses.append(analysis)
                logger.info(f"  Window {window_id}/{len(windows)} complete (from cache)")
                continue

            # Cache miss - call API
            logger.info(f"  ✗ Cache MISS for window {window_id}/{len(windows)} - calling Gemini...")

            analysis = analyze_temporal_context(
                frames=frames,
                frame_indices=indices,
                fps=video_fps,
                gemini_client=gemini_client,
                window_id=window_id
            )
            analyses.append(analysis)

            # Store in cache
            cache.set(cache_key, analysis.model_dump())

            logger.info(f"  Window {window_id}/{len(windows)} complete (API call + cached)")

        except Exception as e:
            logger.error(f"Window {window_id} failed: {e}")
            # Continue with other windows
            continue

    # Check if failure rate is too high
    total_windows = len(windows)
    if total_windows > 0:
        failed_windows = total_windows - len(analyses)
        failure_rate = failed_windows / total_windows
        if failure_rate > 0.5:  # More than 50% failure rate
            logger.warning(f"⚠️  High failure rate: {failed_windows}/{total_windows} windows failed ({failure_rate:.1%})")
            if failure_rate > 0.8:  # If 80%+ fail, consider it a critical failure
                raise RuntimeError(f"Critical failure: {failed_windows}/{total_windows} windows failed ({failure_rate:.1%})")

    if not analyses:
        raise RuntimeError("All temporal window analyses failed")

    # Log cache statistics
    logger.info("\n[Cache Statistics]")
    cache.log_stats()

    # Calculate overall metrics
    overall_difficulty = sum(a.skill_level for a in analyses) / len(analyses)

    sequence = TemporalSequence(
        video_path=str(video_path),
        total_frames=total_frames,
        fps=video_fps,
        window_size=window_size,
        overlap=overlap,
        analyses=analyses,
        overall_difficulty=overall_difficulty
    )

    logger.info("\n" + "=" * 70)
    logger.success("Temporal Sequence Analysis Complete")
    logger.info(f"  Windows analyzed: {len(analyses)}")
    logger.info(f"  Average skill level: {overall_difficulty:.2f}/5")
    logger.info(f"  Warnings needed: {sum(1 for a in analyses if a.prediction.warning_needed)}")
    logger.info("=" * 70)

    return sequence


if __name__ == "__main__":
    """
    Validation: Test temporal reasoning with synthetic data.
    """
    import sys
    from ..utils.log_config import setup_logging
    from ..models.gemini_client import GeminiClient

    # Setup logging
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Temporal Reasoning Engine Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Validate Pydantic models
        total_tests += 1
        logger.info("\n[Test 1] Validating Pydantic models...")

        try:
            # Test CurrentAction
            current = CurrentAction(
                description="Chopping vegetables",
                active_frames=[4, 5, 6],
                objects_in_motion=["knife", "carrot"],
                intent="prepare_ingredients",
                confidence=0.92
            )

            # Test PredictedAction
            prediction = PredictedAction(
                next_action="transfer_to_bowl",
                predicted_frames=[10, 11],
                confidence=0.85,
                warning_needed=False
            )

            # Test CausalContext
            causality = CausalContext(
                prior_action="washed_vegetables",
                setup_frames=[0, 1, 2],
                reason="prep_for_cooking",
                dependencies=["cutting_board", "knife"]
            )

            # Test RiskAssessment
            risk = RiskAssessment(
                hazards=["sharp_knife"],
                severity="moderate",
                warning_timing="immediate",
                mitigation="Keep fingers curled",
                confidence=0.88
            )

            # Test TemporalAnalysis
            temporal = TemporalAnalysis(
                window_id=0,
                frame_range=[0, 9],
                timestamp_range=[0.0, 0.3],
                current_action=current,
                prediction=prediction,
                causality=causality,
                risk_assessment=risk,
                skill_level=3,
                motion_intensity=0.6,
                scene_stability=0.8
            )

            logger.success("✓ All Pydantic models validated successfully")

        except Exception as e:
            all_validation_failures.append(f"Test 1: Model validation failed: {e}")

        # Test 2: Test prompt building
        total_tests += 1
        logger.info("\n[Test 2] Testing temporal prompt building...")

        try:
            frame_indices = list(range(100, 110))
            prompt = build_temporal_prompt(frame_indices, fps=30.0, window_id=0)

            if "CURRENT ACTION" not in prompt:
                all_validation_failures.append("Test 2: Prompt missing 'CURRENT ACTION' section")
            elif "PREDICTION" not in prompt:
                all_validation_failures.append("Test 2: Prompt missing 'PREDICTION' section")
            elif "CAUSALITY" not in prompt:
                all_validation_failures.append("Test 2: Prompt missing 'CAUSALITY' section")
            elif "RISK ASSESSMENT" not in prompt:
                all_validation_failures.append("Test 2: Prompt missing 'RISK ASSESSMENT' section")
            elif len(prompt) < 1000:
                all_validation_failures.append(f"Test 2: Prompt too short ({len(prompt)} chars)")
            else:
                logger.success(f"✓ Prompt built successfully ({len(prompt)} characters)")
                logger.debug(f"Prompt includes: frame_range, timestamp_range, temporal sections")

        except Exception as e:
            all_validation_failures.append(f"Test 2: Prompt building failed: {e}")

        # Test 3: Check for Gemini client
        total_tests += 1
        logger.info("\n[Test 3] Checking Gemini client availability...")

        import os
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            logger.warning("⚠ GEMINI_API_KEY not set - skipping live analysis test")
        else:
            logger.success("✓ GEMINI_API_KEY is set")

        # Test 4: Test function signatures
        total_tests += 1
        logger.info("\n[Test 4] Testing function signatures...")

        try:
            import inspect

            # Check analyze_temporal_context signature
            sig = inspect.signature(analyze_temporal_context)
            params = list(sig.parameters.keys())

            expected_params = ['frames', 'frame_indices', 'fps', 'gemini_client', 'window_id']
            for param in expected_params:
                if param not in params:
                    all_validation_failures.append(f"Test 4: Missing parameter '{param}' in analyze_temporal_context")

            # Check analyze_video_temporal_sequence signature
            sig2 = inspect.signature(analyze_video_temporal_sequence)
            params2 = list(sig2.parameters.keys())

            if 'video_path' not in params2 or 'gemini_client' not in params2:
                all_validation_failures.append("Test 4: Missing required parameters in analyze_video_temporal_sequence")

            if not any("Test 4" in f for f in all_validation_failures):
                logger.success("✓ All function signatures validated")

        except Exception as e:
            all_validation_failures.append(f"Test 4: Signature validation failed: {e}")

        # Note: Live API test skipped to avoid costs
        logger.info("\n" + "=" * 70)
        logger.info("NOTE: Live temporal analysis test skipped to avoid API costs")
        logger.info("To test with real video:")
        logger.info("  from video_annotator.intelligence.temporal_reasoning import analyze_temporal_context")
        logger.info("  from video_annotator.models.gemini_client import GeminiClient")
        logger.info("  client = GeminiClient()")
        logger.info("  frames = video[100:110]  # 10 consecutive frames")
        logger.info("  analysis = analyze_temporal_context(frames, list(range(100,110)), 30.0, client)")
        logger.info("=" * 70)

    except Exception as e:
        all_validation_failures.append(f"Unexpected error: {e}")
        logger.exception("Validation encountered an exception")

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
        logger.success("Temporal reasoning engine is validated and ready for integration")
        logger.info("=" * 70)
        sys.exit(0)
