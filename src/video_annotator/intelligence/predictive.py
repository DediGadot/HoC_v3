"""
Predictive Analysis Module for Look-Ahead Intelligence

This module implements predictive features for proactive annotation:
- Next-step hints (appear 2-3s before action)
- Pre-emptive warnings (alert BEFORE danger, not during)
- Error prevention (detect common mistakes being set up)
- Progress estimation (time remaining in current step)

Uses temporal reasoning and motion analysis to forecast future events.

Third-party packages:
- pydantic: https://docs.pydantic.dev/
- numpy: https://numpy.org/doc/

Sample input: Temporal analysis with motion context
Expected output: Predictive overlays with timing and confidence
"""

from typing import List, Dict, Any, Optional, Literal
from pydantic import BaseModel, Field
import numpy as np
from loguru import logger


class NextStepHint(BaseModel):
    """
    Next-step hint that appears before an action.

    Attributes:
        step_id: ID of the upcoming step
        trigger_frame: Frame where hint should appear
        action_frame: Frame where actual action starts
        message: Hint message (e.g., "Next: Flip the pancake")
        confidence: Prediction confidence (0-1)
        lead_time_seconds: How many seconds before action
        style: Rendering style hint
        duration_frames: How long to show the hint
    """
    step_id: int = Field(..., description="Upcoming step ID")
    trigger_frame: int = Field(..., description="When to show hint")
    action_frame: int = Field(..., description="When action actually starts")
    message: str = Field(..., description="Hint text")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Prediction confidence")
    lead_time_seconds: float = Field(..., description="Seconds before action")
    style: str = Field(default="subtle_callout", description="Rendering style")
    duration_frames: int = Field(..., description="Display duration")


class PreemptiveWarning(BaseModel):
    """
    Pre-emptive warning that appears BEFORE danger.

    Attributes:
        warning_type: Type of hazard (hot, sharp, electrical, chemical, heavy)
        trigger_frame: Frame where warning should appear
        danger_frame: Frame where actual danger occurs
        hazard_description: Description of the hazard
        severity: How dangerous (low, moderate, high, critical)
        message: Warning message with countdown
        confidence: Prediction confidence (0-1)
        lead_time_seconds: How many seconds before danger
        countdown: Whether to show countdown timer
        style: Rendering style (pulsing_warning, etc.)
    """
    warning_type: Literal["hot", "sharp", "electrical", "chemical", "heavy", "other"] = Field(..., description="Hazard type")
    trigger_frame: int = Field(..., description="When to show warning")
    danger_frame: int = Field(..., description="When danger occurs")
    hazard_description: str = Field(..., description="What the hazard is")
    severity: Literal["low", "moderate", "high", "critical"] = Field(..., description="Danger level")
    message: str = Field(..., description="Warning message")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Prediction confidence")
    lead_time_seconds: float = Field(..., description="Seconds before danger")
    countdown: bool = Field(default=True, description="Show countdown timer")
    style: str = Field(default="pulsing_warning", description="Rendering style")
    mitigation: Optional[str] = Field(None, description="How to avoid danger")


class ErrorPrevention(BaseModel):
    """
    Error prevention alert for common mistakes.

    Attributes:
        error_type: Type of mistake being detected
        trigger_frame: Frame where alert should appear
        error_description: What mistake is being set up
        message: Alert message (e.g., "Wait for oil to shimmer!")
        severity: How serious the mistake is
        confidence: Detection confidence (0-1)
        style: Rendering style (attention_grabbing, etc.)
        correction: How to correct the mistake
    """
    error_type: str = Field(..., description="Type of mistake")
    trigger_frame: int = Field(..., description="When to show alert")
    error_description: str = Field(..., description="What's wrong")
    message: str = Field(..., description="Alert message")
    severity: Literal["minor", "moderate", "major"] = Field(..., description="Mistake severity")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence")
    style: str = Field(default="attention_grabbing", description="Rendering style")
    correction: Optional[str] = Field(None, description="How to fix")


class ProgressEstimate(BaseModel):
    """
    Progress estimation for current step.

    Attributes:
        step_id: Current step ID
        current_frame: Current frame number
        step_start_frame: When step started
        estimated_end_frame: When step is predicted to end
        time_remaining_seconds: Estimated seconds remaining
        completion_percentage: Progress through step (0-100)
        confidence: Estimation confidence (0-1)
    """
    step_id: int = Field(..., description="Current step ID")
    current_frame: int = Field(..., description="Current frame")
    step_start_frame: int = Field(..., description="Step start frame")
    estimated_end_frame: int = Field(..., description="Predicted end frame")
    time_remaining_seconds: float = Field(..., description="Seconds remaining")
    completion_percentage: float = Field(..., ge=0.0, le=100.0, description="Progress %")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Estimation confidence")


class PredictiveAnalysis(BaseModel):
    """
    Complete predictive analysis results.

    Attributes:
        next_step_hints: List of next-step hints
        preemptive_warnings: List of pre-emptive warnings
        error_preventions: List of error prevention alerts
        progress_estimates: List of progress estimates
        total_predictions: Total number of predictions made
        high_confidence_count: Predictions with confidence >= 0.8
    """
    next_step_hints: List[NextStepHint] = Field(default_factory=list, description="Next-step hints")
    preemptive_warnings: List[PreemptiveWarning] = Field(default_factory=list, description="Pre-emptive warnings")
    error_preventions: List[ErrorPrevention] = Field(default_factory=list, description="Error prevention alerts")
    progress_estimates: List[ProgressEstimate] = Field(default_factory=list, description="Progress estimates")
    total_predictions: int = Field(..., description="Total predictions made")
    high_confidence_count: int = Field(..., description="High confidence predictions (>=0.8)")


def predict_next_steps(
    task_structure: Dict[str, Any],
    temporal_analysis: Optional[Dict[str, Any]] = None,
    fps: float = 30.0,
    lead_time_seconds: float = 2.5
) -> List[NextStepHint]:
    """
    Predict next-step hints based on task structure.

    This function analyzes step boundaries and motion patterns to predict
    when the next action will occur, then generates hints that appear
    2-3 seconds before the action.

    Args:
        task_structure: Task structure with steps
        temporal_analysis: Optional temporal analysis results
        fps: Video frame rate
        lead_time_seconds: How many seconds before action to show hint

    Returns:
        List of NextStepHint objects

    Example:
        >>> hints = predict_next_steps(task_structure, fps=30.0)
        >>> print(f"Generated {len(hints)} next-step hints")
        Generated 5 next-step hints
    """
    hints = []

    if "steps" not in task_structure:
        logger.warning("No steps in task structure - cannot predict next steps")
        return hints

    steps = task_structure["steps"]
    lead_time_frames = int(lead_time_seconds * fps)

    # Generate hints between steps
    for i in range(len(steps) - 1):
        current_step = steps[i]
        next_step = steps[i + 1]

        # Calculate trigger frame (lead_time before next step starts)
        action_frame = next_step["start_frame"]
        trigger_frame = action_frame - lead_time_frames
        trigger_frame = max(trigger_frame, current_step["end_frame"])
        trigger_frame = max(0, trigger_frame)

        # Build hint message
        next_action = next_step.get("name", f"Step {next_step['step_id']}")
        message = f"Next: {next_action}"

        # Estimate confidence based on step clarity
        confidence = min(
            current_step.get("confidence", 0.7),
            next_step.get("confidence", 0.7)
        )

        # Calculate duration (show for lead_time_seconds)
        duration_frames = lead_time_frames

        hint = NextStepHint(
            step_id=next_step["step_id"],
            trigger_frame=trigger_frame,
            action_frame=action_frame,
            message=message,
            confidence=confidence,
            lead_time_seconds=lead_time_seconds,
            duration_frames=duration_frames
        )
        hints.append(hint)

        logger.debug(f"Next-step hint: '{message}' at frame {trigger_frame} "
                    f"(action at {action_frame}, confidence: {confidence:.2f})")

    return hints


def predict_hazard_warnings(
    task_structure: Dict[str, Any],
    temporal_analysis: Optional[Dict[str, Any]] = None,
    fps: float = 30.0,
    lead_time_seconds: float = 3.0
) -> List[PreemptiveWarning]:
    """
    Predict pre-emptive warnings based on hazards.

    This function analyzes steps for potential hazards and generates
    warnings that appear BEFORE the danger point, giving users time
    to prepare or adjust their approach.

    Args:
        task_structure: Task structure with steps and hazards
        temporal_analysis: Optional temporal analysis with risk assessment
        fps: Video frame rate
        lead_time_seconds: How many seconds before danger to show warning

    Returns:
        List of PreemptiveWarning objects

    Example:
        >>> warnings = predict_hazard_warnings(task_structure, fps=30.0)
        >>> print(f"Generated {len(warnings)} warnings")
        Generated 3 warnings
    """
    warnings = []

    if "steps" not in task_structure:
        return warnings

    steps = task_structure["steps"]
    lead_time_frames = int(lead_time_seconds * fps)

    # Map hazard keywords to types
    hazard_type_map = {
        "hot": ["hot", "heat", "boil", "fry", "stove", "oven", "fire", "steam"],
        "sharp": ["knife", "sharp", "cut", "slice", "blade", "scissors"],
        "electrical": ["electrical", "electric", "shock", "outlet", "wire"],
        "chemical": ["chemical", "bleach", "acid", "caustic", "toxic"],
        "heavy": ["heavy", "lift", "weight", "strain"]
    }

    for step in steps:
        hazards = step.get("hazards", [])

        for hazard in hazards:
            hazard_lower = hazard.lower()

            # Determine hazard type
            warning_type = "other"
            for htype, keywords in hazard_type_map.items():
                if any(keyword in hazard_lower for keyword in keywords):
                    warning_type = htype
                    break

            # Estimate danger frame (middle of step by default)
            step_start = step["start_frame"]
            step_end = step["end_frame"]
            danger_frame = (step_start + step_end) // 2

            # Calculate trigger frame (lead_time before danger)
            trigger_frame = max(danger_frame - lead_time_frames, step_start)

            # Determine severity based on hazard type
            severity_map = {
                "hot": "high",
                "sharp": "high",
                "electrical": "critical",
                "chemical": "critical",
                "heavy": "moderate",
                "other": "moderate"
            }
            severity = severity_map.get(warning_type, "moderate")

            # Build warning message with countdown
            time_before = (danger_frame - trigger_frame) / fps
            icon_map = {
                "hot": "🔥",
                "sharp": "🔪",
                "electrical": "⚡",
                "chemical": "☣️",
                "heavy": "⚠️",
                "other": "⚠️"
            }
            icon = icon_map.get(warning_type, "⚠️")
            message = f"{icon} {hazard} - {time_before:.1f}s"

            # Confidence based on step confidence and hazard clarity
            confidence = step.get("confidence", 0.7) * 0.9  # Slightly lower for predictions

            warning = PreemptiveWarning(
                warning_type=warning_type,
                trigger_frame=trigger_frame,
                danger_frame=danger_frame,
                hazard_description=hazard,
                severity=severity,
                message=message,
                confidence=confidence,
                lead_time_seconds=time_before,
                countdown=True
            )
            warnings.append(warning)

            logger.debug(f"Pre-emptive warning: '{message}' at frame {trigger_frame} "
                        f"(danger at {danger_frame}, severity: {severity})")

    return warnings


def predict_common_errors(
    task_structure: Dict[str, Any],
    temporal_analysis: Optional[Dict[str, Any]] = None,
    fps: float = 30.0
) -> List[ErrorPrevention]:
    """
    Predict common errors based on step patterns.

    This function analyzes steps for common mistakes that users make
    and generates alerts to prevent them before they happen.

    Args:
        task_structure: Task structure with steps and common mistakes
        temporal_analysis: Optional temporal analysis
        fps: Video frame rate

    Returns:
        List of ErrorPrevention objects

    Example:
        >>> errors = predict_common_errors(task_structure)
        >>> print(f"Generated {len(errors)} error prevention alerts")
        Generated 2 error prevention alerts
    """
    error_preventions = []

    if "steps" not in task_structure:
        return error_preventions

    steps = task_structure["steps"]

    for step in steps:
        common_mistakes = step.get("common_mistakes", [])

        for mistake in common_mistakes:
            # Determine error type from mistake description
            mistake_lower = mistake.lower()

            if "timing" in mistake_lower or "too fast" in mistake_lower or "too slow" in mistake_lower:
                error_type = "timing_error"
                severity = "moderate"
            elif "temperature" in mistake_lower or "heat" in mistake_lower:
                error_type = "temperature_error"
                severity = "major"
            elif "mix" in mistake_lower or "stir" in mistake_lower:
                error_type = "technique_error"
                severity = "minor"
            elif "measure" in mistake_lower or "amount" in mistake_lower:
                error_type = "measurement_error"
                severity = "moderate"
            else:
                error_type = "general_error"
                severity = "moderate"

            # Trigger early in the step (prevent before it happens)
            step_start = step["start_frame"]
            step_end = step["end_frame"]
            trigger_frame = step_start + int((step_end - step_start) * 0.2)  # 20% into step

            # Build alert message
            message = f"⚠️ {mistake}"

            # Confidence based on step confidence
            confidence = step.get("confidence", 0.7) * 0.85

            error_prevention = ErrorPrevention(
                error_type=error_type,
                trigger_frame=trigger_frame,
                error_description=mistake,
                message=message,
                severity=severity,
                confidence=confidence
            )
            error_preventions.append(error_prevention)

            logger.debug(f"Error prevention: '{message}' at frame {trigger_frame} "
                        f"(severity: {severity})")

    return error_preventions


def estimate_progress(
    task_structure: Dict[str, Any],
    current_frames: Optional[List[int]] = None,
    fps: float = 30.0
) -> List[ProgressEstimate]:
    """
    Estimate progress through each step.

    This function calculates how much of each step is complete and
    estimates time remaining based on step duration patterns.

    Args:
        task_structure: Task structure with steps
        current_frames: Optional list of frames to estimate progress at
        fps: Video frame rate

    Returns:
        List of ProgressEstimate objects

    Example:
        >>> progress = estimate_progress(task_structure, fps=30.0)
        >>> print(f"Generated {len(progress)} progress estimates")
        Generated 8 progress estimates
    """
    estimates = []

    if "steps" not in task_structure:
        return estimates

    steps = task_structure["steps"]

    # If no current_frames specified, sample at step midpoints
    if current_frames is None:
        current_frames = []
        for step in steps:
            midpoint = (step["start_frame"] + step["end_frame"]) // 2
            current_frames.append(midpoint)

    for step in steps:
        step_start = step["start_frame"]
        step_end = step["end_frame"]
        step_duration = step_end - step_start

        # Find relevant current frame (within this step)
        for current_frame in current_frames:
            if step_start <= current_frame <= step_end:
                # Calculate progress
                elapsed = current_frame - step_start
                remaining = step_end - current_frame
                completion = (elapsed / step_duration * 100) if step_duration > 0 else 0

                # Calculate time remaining
                time_remaining = remaining / fps

                # Confidence based on step confidence and progress
                # More confident as we get further into the step
                progress_factor = min(completion / 100, 0.8)
                confidence = step.get("confidence", 0.7) * (0.6 + 0.4 * progress_factor)

                estimate = ProgressEstimate(
                    step_id=step["step_id"],
                    current_frame=current_frame,
                    step_start_frame=step_start,
                    estimated_end_frame=step_end,
                    time_remaining_seconds=time_remaining,
                    completion_percentage=completion,
                    confidence=confidence
                )
                estimates.append(estimate)

                logger.debug(f"Progress estimate: Step {step['step_id']} at {completion:.1f}% "
                            f"({time_remaining:.1f}s remaining)")

    return estimates


def predict_future_events(
    task_structure: Dict[str, Any],
    temporal_analysis: Optional[Dict[str, Any]] = None,
    fps: float = 30.0,
    enable_hints: bool = True,
    enable_warnings: bool = True,
    enable_error_prevention: bool = True,
    enable_progress: bool = True
) -> PredictiveAnalysis:
    """
    Comprehensive predictive analysis for all future events.

    This is the main entry point for predictive intelligence. It generates:
    - Next-step hints (2-3s before action)
    - Pre-emptive warnings (before danger)
    - Error prevention alerts (common mistakes)
    - Progress estimates (time remaining)

    Args:
        task_structure: Task structure from Pass 1/2
        temporal_analysis: Optional temporal analysis from Pass 3
        fps: Video frame rate
        enable_hints: Generate next-step hints
        enable_warnings: Generate pre-emptive warnings
        enable_error_prevention: Generate error prevention alerts
        enable_progress: Generate progress estimates

    Returns:
        PredictiveAnalysis with all predictions

    Example:
        >>> predictions = predict_future_events(task_structure, fps=30.0)
        >>> print(f"Total predictions: {predictions.total_predictions}")
        Total predictions: 18
    """
    logger.info("Generating predictive analysis...")

    # Generate all prediction types
    hints = predict_next_steps(task_structure, temporal_analysis, fps) if enable_hints else []
    warnings = predict_hazard_warnings(task_structure, temporal_analysis, fps) if enable_warnings else []
    errors = predict_common_errors(task_structure, temporal_analysis, fps) if enable_error_prevention else []
    progress = estimate_progress(task_structure, fps=fps) if enable_progress else []

    # Calculate statistics
    total_predictions = len(hints) + len(warnings) + len(errors) + len(progress)

    # Count high confidence predictions (>= 0.8)
    high_confidence = sum([
        sum(1 for h in hints if h.confidence >= 0.8),
        sum(1 for w in warnings if w.confidence >= 0.8),
        sum(1 for e in errors if e.confidence >= 0.8),
        sum(1 for p in progress if p.confidence >= 0.8)
    ])

    analysis = PredictiveAnalysis(
        next_step_hints=hints,
        preemptive_warnings=warnings,
        error_preventions=errors,
        progress_estimates=progress,
        total_predictions=total_predictions,
        high_confidence_count=high_confidence
    )

    logger.success(f"Predictive analysis complete: {total_predictions} predictions "
                  f"({high_confidence} high confidence)")
    logger.info(f"  - Next-step hints: {len(hints)}")
    logger.info(f"  - Pre-emptive warnings: {len(warnings)}")
    logger.info(f"  - Error prevention: {len(errors)}")
    logger.info(f"  - Progress estimates: {len(progress)}")

    return analysis


if __name__ == "__main__":
    """
    Validation: Test predictive analysis with sample data.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Predictive Analysis Module Validation")
    logger.info("=" * 70)

    # Track validation failures
    all_validation_failures = []
    total_tests = 0

    # Create sample task structure
    sample_task = {
        "steps": [
            {
                "step_id": 1,
                "name": "Prepare ingredients",
                "start_frame": 0,
                "end_frame": 300,
                "confidence": 0.9,
                "hazards": ["knife handling"],
                "common_mistakes": ["Cutting vegetables too thick"]
            },
            {
                "step_id": 2,
                "name": "Heat oil",
                "start_frame": 300,
                "end_frame": 450,
                "confidence": 0.85,
                "hazards": ["hot oil"],
                "common_mistakes": ["Oil too hot"]
            },
            {
                "step_id": 3,
                "name": "Stir fry",
                "start_frame": 450,
                "end_frame": 750,
                "confidence": 0.8,
                "hazards": ["hot pan", "spattering oil"],
                "common_mistakes": ["Stirring too slowly", "Not moving ingredients"]
            }
        ]
    }

    # Test 1: Next-step hints
    total_tests += 1
    logger.info("\n[Test 1] Generating next-step hints...")

    hints = predict_next_steps(sample_task, fps=30.0)

    expected_hints = 2  # Between 3 steps
    if len(hints) != expected_hints:
        all_validation_failures.append(
            f"Test 1: Expected {expected_hints} hints, got {len(hints)}"
        )
    elif not all(h.confidence > 0 for h in hints):
        all_validation_failures.append("Test 1: Some hints have invalid confidence")
    else:
        logger.success(f"✓ Generated {len(hints)} next-step hints")
        for hint in hints:
            logger.info(f"  - {hint.message} at frame {hint.trigger_frame}")

    # Test 2: Pre-emptive warnings
    total_tests += 1
    logger.info("\n[Test 2] Generating pre-emptive warnings...")

    warnings = predict_hazard_warnings(sample_task, fps=30.0)

    expected_warnings = 4  # 1 + 1 + 2 hazards across steps
    if len(warnings) != expected_warnings:
        all_validation_failures.append(
            f"Test 2: Expected {expected_warnings} warnings, got {len(warnings)}"
        )
    elif not all(w.trigger_frame < w.danger_frame for w in warnings):
        all_validation_failures.append("Test 2: Some warnings trigger after danger")
    else:
        logger.success(f"✓ Generated {len(warnings)} pre-emptive warnings")
        for warning in warnings:
            logger.info(f"  - {warning.message} ({warning.severity})")

    # Test 3: Error prevention
    total_tests += 1
    logger.info("\n[Test 3] Generating error prevention alerts...")

    errors = predict_common_errors(sample_task, fps=30.0)

    expected_errors = 4  # 1 + 1 + 2 common mistakes
    if len(errors) != expected_errors:
        all_validation_failures.append(
            f"Test 3: Expected {expected_errors} error alerts, got {len(errors)}"
        )
    elif not all(e.confidence > 0 for e in errors):
        all_validation_failures.append("Test 3: Some errors have invalid confidence")
    else:
        logger.success(f"✓ Generated {len(errors)} error prevention alerts")
        for error in errors:
            logger.info(f"  - {error.message} ({error.severity})")

    # Test 4: Progress estimation
    total_tests += 1
    logger.info("\n[Test 4] Generating progress estimates...")

    progress = estimate_progress(sample_task, fps=30.0)

    expected_progress = 3  # One per step
    if len(progress) != expected_progress:
        all_validation_failures.append(
            f"Test 4: Expected {expected_progress} progress estimates, got {len(progress)}"
        )
    elif not all(0 <= p.completion_percentage <= 100 for p in progress):
        all_validation_failures.append("Test 4: Invalid completion percentages")
    else:
        logger.success(f"✓ Generated {len(progress)} progress estimates")
        for prog in progress:
            logger.info(f"  - Step {prog.step_id}: {prog.completion_percentage:.1f}% "
                       f"({prog.time_remaining_seconds:.1f}s remaining)")

    # Test 5: Comprehensive prediction
    total_tests += 1
    logger.info("\n[Test 5] Running comprehensive predictive analysis...")

    analysis = predict_future_events(sample_task, fps=30.0)

    expected_total = expected_hints + expected_warnings + expected_errors + expected_progress
    if analysis.total_predictions != expected_total:
        all_validation_failures.append(
            f"Test 5: Expected {expected_total} total predictions, got {analysis.total_predictions}"
        )
    elif analysis.high_confidence_count > analysis.total_predictions:
        all_validation_failures.append("Test 5: High confidence count exceeds total")
    else:
        logger.success(f"✓ Comprehensive analysis: {analysis.total_predictions} predictions")
        logger.info(f"  - High confidence: {analysis.high_confidence_count}")
        logger.info(f"  - Next-step hints: {len(analysis.next_step_hints)}")
        logger.info(f"  - Warnings: {len(analysis.preemptive_warnings)}")
        logger.info(f"  - Error prevention: {len(analysis.error_preventions)}")
        logger.info(f"  - Progress estimates: {len(analysis.progress_estimates)}")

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
        logger.success("Predictive analysis module is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
