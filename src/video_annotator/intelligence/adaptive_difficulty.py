"""
Adaptive difficulty detection for skill-level based annotation density.

This module analyzes video characteristics to determine the target audience skill level
and adjusts annotation density accordingly (beginner = dense, advanced = minimal).

Third-party packages:
- pydantic: https://docs.pydantic.dev/latest/ (data validation)
- loguru: https://loguru.readthedocs.io/en/stable/ (logging)

Sample input:
    TaskStructure with steps, video_duration=300s, avg_step_duration=25s

Expected output:
    DifficultyProfile with overall_level="intermediate", annotation_density="medium"

Key Features:
- Video pace analysis (frames per action, step duration)
- Tool complexity scoring (basic utensils vs specialized equipment)
- Step granularity detection (many small steps = beginner, few broad steps = advanced)
- Technique sophistication analysis (basic methods vs pro techniques)
- Annotation density rules (arrows per step, callout frequency, warning levels)
"""

from typing import Dict, List, Literal, Optional
from pathlib import Path

from pydantic import BaseModel, Field
from loguru import logger

from .task_discovery import TaskStructure, DiscoveredStep


# Pydantic Models

class DifficultySignals(BaseModel):
    """Raw signals used for difficulty detection."""
    video_pace: float = Field(..., description="Seconds per step (higher = slower = beginner)")
    step_count: int = Field(..., description="Total number of steps")
    avg_step_duration: float = Field(..., description="Average step duration in seconds")
    tool_complexity_score: float = Field(..., ge=0.0, le=1.0, description="0-1 complexity score")
    technique_sophistication_score: float = Field(..., ge=0.0, le=1.0, description="0-1 sophistication score")
    step_granularity: Literal["fine", "medium", "coarse"] = Field(
        ..., description="Fine = many small steps, Coarse = few broad steps"
    )


class AnnotationStrategy(BaseModel):
    """Annotation density and style rules per skill level."""
    density: Literal["high", "medium", "low"] = Field(..., description="Overall annotation density")
    arrows_per_step: float = Field(..., ge=0.0, description="Average arrows per step")
    callouts_per_minute: float = Field(..., ge=0.0, description="Callout frequency")
    safety_warnings: Literal["all", "major_only", "critical_only"] = Field(
        ..., description="Which warnings to show"
    )
    show_technique_highlights: bool = Field(..., description="Show pro tips")
    label_verbosity: Literal["detailed", "moderate", "minimal"] = Field(
        ..., description="Label detail level"
    )


class DifficultyProfile(BaseModel):
    """Complete difficulty assessment with annotation strategy."""
    overall_level: Literal["beginner", "intermediate", "advanced"] = Field(
        ..., description="Detected skill level"
    )
    overall_difficulty_score: float = Field(..., ge=1.0, le=5.0, description="1-5 difficulty rating")
    step_difficulties: Dict[int, int] = Field(..., description="Per-step difficulty (1-5)")
    annotation_strategy: AnnotationStrategy = Field(..., description="Annotation density rules")
    signals: DifficultySignals = Field(..., description="Raw detection signals")
    reasoning: str = Field(..., description="Human-readable explanation of detection")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence in detection")


# Annotation Density Rules

DENSITY_RULES = {
    "beginner": {
        "arrows_per_step": 2.5,
        "callouts_per_minute": 5.0,
        "safety_warnings": "all",
        "technique_highlights": False,
        "label_verbosity": "detailed"
    },
    "intermediate": {
        "arrows_per_step": 1.5,
        "callouts_per_minute": 2.5,
        "safety_warnings": "major_only",
        "technique_highlights": True,
        "label_verbosity": "moderate"
    },
    "advanced": {
        "arrows_per_step": 0.5,
        "callouts_per_minute": 1.0,
        "safety_warnings": "critical_only",
        "technique_highlights": True,
        "label_verbosity": "minimal"
    }
}


# Core Functions

def analyze_video_pace(task_structure: TaskStructure, video_duration_seconds: float) -> float:
    """
    Calculate video pace (seconds per step).

    Higher pace = slower video = likely beginner-focused.
    Lower pace = faster video = likely advanced.

    Args:
        task_structure: Discovered task structure
        video_duration_seconds: Total video duration

    Returns:
        Seconds per step (higher = slower)
    """
    step_count = len(task_structure.steps)
    if step_count == 0:
        return 0.0

    pace = video_duration_seconds / step_count
    logger.debug(f"Video pace: {pace:.1f}s per step ({step_count} steps, {video_duration_seconds:.1f}s total)")
    return pace


def calculate_tool_complexity(task_structure: TaskStructure) -> float:
    """
    Score tool complexity (0-1).

    Basic tools (knife, bowl, spoon) = lower score.
    Specialized equipment (thermometer, mandoline, immersion blender) = higher score.

    Args:
        task_structure: Discovered task structure

    Returns:
        Complexity score 0-1 (0 = basic, 1 = highly specialized)
    """
    # Keywords indicating specialized tools
    specialized_keywords = [
        "thermometer", "scale", "timer", "machine", "processor", "blender",
        "mandoline", "peeler", "zester", "mortar", "pestle", "sieve", "strainer",
        "immersion", "stand mixer", "food processor", "probe", "gauge"
    ]

    basic_keywords = [
        "knife", "bowl", "spoon", "fork", "plate", "cup", "pan", "pot",
        "cutting board", "spatula", "whisk", "tongs", "ladle"
    ]

    # Count specialized vs basic tools
    specialized_count = 0
    basic_count = 0

    for step in task_structure.steps:
        for obj in step.key_objects:
            obj_lower = obj.lower()
            if any(kw in obj_lower for kw in specialized_keywords):
                specialized_count += 1
            elif any(kw in obj_lower for kw in basic_keywords):
                basic_count += 1

    total_tools = specialized_count + basic_count
    if total_tools == 0:
        return 0.3  # Default to slightly below intermediate

    complexity = specialized_count / total_tools
    logger.debug(f"Tool complexity: {complexity:.2f} ({specialized_count} specialized, {basic_count} basic)")
    return complexity


def calculate_technique_sophistication(task_structure: TaskStructure) -> float:
    """
    Score technique sophistication (0-1).

    Basic actions (stir, chop, pour) = lower score.
    Advanced techniques (julienne, deglaze, emulsify) = higher score.

    Args:
        task_structure: Discovered task structure

    Returns:
        Sophistication score 0-1 (0 = basic, 1 = highly advanced)
    """
    # Keywords indicating advanced techniques
    advanced_keywords = [
        "julienne", "brunoise", "chiffonade", "deglaze", "emulsify", "temper",
        "fold", "proof", "caramelize", "reduce", "flambé", "sous vide",
        "sear", "braise", "confit", "blanch", "poach", "parboil"
    ]

    basic_keywords = [
        "chop", "cut", "slice", "dice", "stir", "mix", "pour", "add",
        "remove", "place", "heat", "cook", "boil", "fry", "bake"
    ]

    # Count advanced vs basic actions
    advanced_count = 0
    basic_count = 0

    for step in task_structure.steps:
        for action in step.actions:
            action_lower = action.lower()
            if any(kw in action_lower for kw in advanced_keywords):
                advanced_count += 1
            elif any(kw in action_lower for kw in basic_keywords):
                basic_count += 1

    total_actions = advanced_count + basic_count
    if total_actions == 0:
        return 0.3  # Default

    sophistication = advanced_count / total_actions
    logger.debug(f"Technique sophistication: {sophistication:.2f} ({advanced_count} advanced, {basic_count} basic)")
    return sophistication


def determine_step_granularity(task_structure: TaskStructure, video_duration_seconds: float) -> Literal["fine", "medium", "coarse"]:
    """
    Determine step granularity.

    Fine = many small steps (beginner-friendly, detailed breakdown).
    Coarse = few broad steps (assumes prior knowledge).

    Args:
        task_structure: Discovered task structure
        video_duration_seconds: Total video duration

    Returns:
        Granularity level
    """
    step_count = len(task_structure.steps)
    avg_step_duration = video_duration_seconds / step_count if step_count > 0 else 0

    # Fine: < 15s per step (very detailed)
    # Medium: 15-30s per step
    # Coarse: > 30s per step (broad strokes)

    if avg_step_duration < 15:
        granularity = "fine"
    elif avg_step_duration < 30:
        granularity = "medium"
    else:
        granularity = "coarse"

    logger.debug(f"Step granularity: {granularity} ({step_count} steps, avg {avg_step_duration:.1f}s per step)")
    return granularity


def detect_difficulty_level(
    task_structure: TaskStructure,
    video_duration_seconds: float
) -> DifficultyProfile:
    """
    Detect video difficulty level and generate annotation strategy.

    Analyzes multiple signals:
    - Video pace (seconds per step)
    - Tool complexity (basic vs specialized)
    - Technique sophistication (basic vs advanced)
    - Step granularity (detailed vs broad)

    Args:
        task_structure: Discovered task structure from Pass 1
        video_duration_seconds: Total video duration

    Returns:
        Complete difficulty profile with annotation strategy
    """
    logger.info("Analyzing video difficulty level...")

    # 1. Gather signals
    video_pace = analyze_video_pace(task_structure, video_duration_seconds)
    tool_complexity = calculate_tool_complexity(task_structure)
    technique_sophistication = calculate_technique_sophistication(task_structure)
    step_granularity = determine_step_granularity(task_structure, video_duration_seconds)

    signals = DifficultySignals(
        video_pace=video_pace,
        step_count=len(task_structure.steps),
        avg_step_duration=video_pace,
        tool_complexity_score=tool_complexity,
        technique_sophistication_score=technique_sophistication,
        step_granularity=step_granularity
    )

    # 2. Calculate overall difficulty score (1-5)
    # Factors: granularity (most important), complexity, sophistication, pace

    # Granularity is the PRIMARY signal for difficulty
    # Fine steps = beginner (many detailed steps)
    # Coarse steps = advanced (assumes prior knowledge)
    granularity_score = 1.0 if step_granularity == "fine" else (3.0 if step_granularity == "medium" else 5.0)

    # Tool and technique complexity
    tool_score = 1.0 + (tool_complexity * 4.0)  # 1-5 range
    technique_score = 1.0 + (technique_sophistication * 4.0)  # 1-5 range

    # Pace is less important (can be fast-paced beginner with many small steps)
    # Slow pace (>30s/step) suggests beginner, fast pace (<15s/step) suggests advanced
    pace_score = 1.5 if video_pace > 25 else (3.0 if video_pace > 12 else 4.5)

    # Weighted average (granularity matters MOST)
    overall_score = (
        granularity_score * 0.4 +  # Primary signal
        tool_score * 0.25 +         # Secondary signal
        technique_score * 0.25 +    # Secondary signal
        pace_score * 0.1            # Tertiary signal
    )

    # 3. Map to skill level
    if overall_score < 2.0:
        level = "beginner"
    elif overall_score < 3.5:
        level = "intermediate"
    else:
        level = "advanced"

    logger.info(f"Detected difficulty: {level} (score: {overall_score:.2f}/5.0)")

    # 4. Build annotation strategy
    rules = DENSITY_RULES[level]
    annotation_strategy = AnnotationStrategy(
        density="high" if level == "beginner" else ("medium" if level == "intermediate" else "low"),
        arrows_per_step=rules["arrows_per_step"],
        callouts_per_minute=rules["callouts_per_minute"],
        safety_warnings=rules["safety_warnings"],
        show_technique_highlights=rules["technique_highlights"],
        label_verbosity=rules["label_verbosity"]
    )

    # 5. Per-step difficulties (use existing step.difficulty if available)
    step_difficulties = {}
    for step in task_structure.steps:
        step_difficulties[step.step_id] = step.difficulty

    # 6. Build reasoning
    reasoning_parts = []
    reasoning_parts.append(f"Video pace: {video_pace:.1f}s/step ({'slow' if video_pace > 30 else ('moderate' if video_pace > 15 else 'fast')})")
    reasoning_parts.append(f"Step granularity: {step_granularity} ({len(task_structure.steps)} steps)")
    reasoning_parts.append(f"Tool complexity: {tool_complexity:.2f} ({'basic' if tool_complexity < 0.3 else ('intermediate' if tool_complexity < 0.6 else 'specialized')})")
    reasoning_parts.append(f"Technique sophistication: {technique_sophistication:.2f} ({'basic' if technique_sophistication < 0.3 else ('intermediate' if technique_sophistication < 0.6 else 'advanced')})")
    reasoning_parts.append(f"Overall assessment: {level} level video")

    reasoning = " | ".join(reasoning_parts)

    # 7. Confidence calculation
    # High confidence if signals agree, low if mixed
    signal_agreement = 0

    # Pace signals
    if (level == "beginner" and video_pace > 25) or \
       (level == "intermediate" and 15 < video_pace < 35) or \
       (level == "advanced" and video_pace < 20):
        signal_agreement += 1

    # Granularity signals
    if (level == "beginner" and step_granularity == "fine") or \
       (level == "intermediate" and step_granularity == "medium") or \
       (level == "advanced" and step_granularity == "coarse"):
        signal_agreement += 1

    # Complexity signals
    if (level == "beginner" and tool_complexity < 0.4) or \
       (level == "intermediate" and 0.3 < tool_complexity < 0.7) or \
       (level == "advanced" and tool_complexity > 0.6):
        signal_agreement += 1

    # Sophistication signals
    if (level == "beginner" and technique_sophistication < 0.4) or \
       (level == "intermediate" and 0.3 < technique_sophistication < 0.7) or \
       (level == "advanced" and technique_sophistication > 0.6):
        signal_agreement += 1

    confidence = signal_agreement / 4.0
    logger.info(f"Detection confidence: {confidence:.2f} ({signal_agreement}/4 signals agree)")

    # 8. Return complete profile
    return DifficultyProfile(
        overall_level=level,
        overall_difficulty_score=overall_score,
        step_difficulties=step_difficulties,
        annotation_strategy=annotation_strategy,
        signals=signals,
        reasoning=reasoning,
        confidence=confidence
    )


def apply_difficulty_filter(
    annotations: List[Dict],
    difficulty_profile: DifficultyProfile
) -> List[Dict]:
    """
    Filter annotations based on difficulty profile.

    Removes excessive annotations for advanced users,
    ensures sufficient annotations for beginners.

    Args:
        annotations: List of annotation dicts
        difficulty_profile: Detected difficulty profile

    Returns:
        Filtered annotation list
    """
    level = difficulty_profile.overall_level
    strategy = difficulty_profile.annotation_strategy

    logger.info(f"Applying difficulty filter ({level} level, {strategy.density} density)...")

    filtered = []

    for ann in annotations:
        # Keep all high-priority annotations
        if ann.get("priority") == "high":
            filtered.append(ann)
            continue

        # Filter by annotation type and skill level
        ann_type = ann.get("type", "")

        # Safety warnings
        if "warning" in ann_type.lower():
            if strategy.safety_warnings == "all":
                filtered.append(ann)
            elif strategy.safety_warnings == "major_only" and ann.get("severity") in ["moderate", "high", "critical"]:
                filtered.append(ann)
            elif strategy.safety_warnings == "critical_only" and ann.get("severity") == "critical":
                filtered.append(ann)
            continue

        # Technique highlights (pro tips)
        if "technique" in ann_type.lower() or "tip" in ann_type.lower():
            if strategy.show_technique_highlights:
                filtered.append(ann)
            continue

        # Default: keep annotation
        filtered.append(ann)

    logger.info(f"Filtered: {len(annotations)} → {len(filtered)} annotations ({len(annotations) - len(filtered)} removed)")
    return filtered


# Validation

if __name__ == "__main__":
    import sys

    logger.info("Validating Adaptive Difficulty Module...")

    all_validation_failures = []
    total_tests = 0

    # Test 1: Beginner video (slow pace, basic tools, fine granularity)
    total_tests += 1
    logger.info("\n--- Test 1: Beginner video detection ---")

    beginner_task = TaskStructure(
        task={
            "name": "Making Scrambled Eggs",
            "category": "cooking",
            "goal": "Cook simple scrambled eggs",
            "estimated_duration": "120 seconds",
            "overall_difficulty": "beginner"
        },
        steps=[
            DiscoveredStep(
                step_id=1, name="Gather ingredients", start_frame=0, end_frame=100,
                duration_seconds=10, key_objects=["eggs", "bowl", "whisk"], actions=["gather", "place"],
                difficulty=1, hazards=[], common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=2, name="Crack eggs", start_frame=100, end_frame=200,
                duration_seconds=10, key_objects=["eggs", "bowl"], actions=["crack", "break"],
                difficulty=1, hazards=[], common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=3, name="Whisk eggs", start_frame=200, end_frame=300,
                duration_seconds=10, key_objects=["whisk", "bowl"], actions=["whisk", "mix"],
                difficulty=1, hazards=[], common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=4, name="Turn on stove", start_frame=300, end_frame=400,
                duration_seconds=10, key_objects=["stove"], actions=["turn on", "adjust"],
                difficulty=1, hazards=["hot surface"], common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=5, name="Heat pan", start_frame=400, end_frame=500,
                duration_seconds=10, key_objects=["pan", "stove"], actions=["heat", "warm"],
                difficulty=1, hazards=["hot surface"], common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=6, name="Add butter", start_frame=500, end_frame=600,
                duration_seconds=10, key_objects=["butter", "pan"], actions=["add", "melt"],
                difficulty=1, hazards=["hot surface"], common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=7, name="Pour eggs", start_frame=600, end_frame=700,
                duration_seconds=10, key_objects=["bowl", "pan"], actions=["pour"],
                difficulty=1, hazards=["hot surface"], common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=8, name="Stir slowly", start_frame=700, end_frame=800,
                duration_seconds=10, key_objects=["spatula", "pan"], actions=["stir", "fold"],
                difficulty=2, hazards=["hot surface"], common_mistakes=["stirring too fast"], confidence=0.9
            ),
            DiscoveredStep(
                step_id=9, name="Continue stirring", start_frame=800, end_frame=900,
                duration_seconds=10, key_objects=["spatula", "pan"], actions=["stir", "cook"],
                difficulty=2, hazards=["hot surface"], common_mistakes=["overcooking"], confidence=0.9
            ),
            DiscoveredStep(
                step_id=10, name="Remove from heat", start_frame=900, end_frame=1000,
                duration_seconds=10, key_objects=["pan"], actions=["remove", "turn off"],
                difficulty=1, hazards=["hot surface"], common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=11, name="Plate and season", start_frame=1000, end_frame=1100,
                duration_seconds=10, key_objects=["plate", "salt", "pepper"], actions=["plate", "season"],
                difficulty=1, hazards=[], common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=12, name="Serve", start_frame=1100, end_frame=1200,
                duration_seconds=10, key_objects=["plate"], actions=["serve", "present"],
                difficulty=1, hazards=[], common_mistakes=[], confidence=0.9
            )
        ],
        overall_confidence=0.9
    )

    beginner_profile = detect_difficulty_level(beginner_task, video_duration_seconds=120)

    if beginner_profile.overall_level != "beginner":
        all_validation_failures.append(f"Test 1: Expected beginner, got {beginner_profile.overall_level}")
    if beginner_profile.annotation_strategy.density != "high":
        all_validation_failures.append(f"Test 1: Expected high density, got {beginner_profile.annotation_strategy.density}")
    if beginner_profile.annotation_strategy.arrows_per_step < 2.0:
        all_validation_failures.append(f"Test 1: Expected ≥2 arrows/step, got {beginner_profile.annotation_strategy.arrows_per_step}")

    logger.info(f"✓ Beginner profile: level={beginner_profile.overall_level}, score={beginner_profile.overall_difficulty_score:.2f}, density={beginner_profile.annotation_strategy.density}")

    # Test 2: Advanced video (fast pace, specialized tools, coarse granularity)
    total_tests += 1
    logger.info("\n--- Test 2: Advanced video detection ---")

    advanced_task = TaskStructure(
        task={
            "name": "Sous Vide Duck Breast with Port Reduction",
            "category": "cooking",
            "goal": "Prepare restaurant-quality duck breast",
            "estimated_duration": "240 seconds",
            "overall_difficulty": "advanced"
        },
        steps=[
            DiscoveredStep(
                step_id=1, name="Prep and vacuum seal", start_frame=0, end_frame=300,
                duration_seconds=60, key_objects=["duck breast", "vacuum sealer", "thermometer"],
                actions=["score", "season", "seal"], difficulty=4, hazards=["sharp knife"],
                common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=2, name="Sous vide cook", start_frame=300, end_frame=900,
                duration_seconds=120, key_objects=["sous vide machine", "probe"],
                actions=["sous vide", "monitor"], difficulty=5, hazards=["hot water"],
                common_mistakes=["wrong temperature"], confidence=0.9
            ),
            DiscoveredStep(
                step_id=3, name="Sear and deglaze", start_frame=900, end_frame=1200,
                duration_seconds=60, key_objects=["cast iron", "port wine"],
                actions=["sear", "deglaze", "reduce"], difficulty=5, hazards=["hot pan", "flame"],
                common_mistakes=["oversearing"], confidence=0.9
            )
        ],
        overall_confidence=0.9
    )

    advanced_profile = detect_difficulty_level(advanced_task, video_duration_seconds=240)

    if advanced_profile.overall_level != "advanced":
        all_validation_failures.append(f"Test 2: Expected advanced, got {advanced_profile.overall_level}")
    if advanced_profile.annotation_strategy.density != "low":
        all_validation_failures.append(f"Test 2: Expected low density, got {advanced_profile.annotation_strategy.density}")
    if not advanced_profile.annotation_strategy.show_technique_highlights:
        all_validation_failures.append(f"Test 2: Expected technique highlights enabled")

    logger.info(f"✓ Advanced profile: level={advanced_profile.overall_level}, score={advanced_profile.overall_difficulty_score:.2f}, density={advanced_profile.annotation_strategy.density}")

    # Test 3: Intermediate video
    total_tests += 1
    logger.info("\n--- Test 3: Intermediate video detection ---")

    intermediate_task = TaskStructure(
        task={
            "name": "Homemade Pasta with Marinara",
            "category": "cooking",
            "goal": "Make fresh pasta from scratch",
            "estimated_duration": "180 seconds",
            "overall_difficulty": "intermediate"
        },
        steps=[
            DiscoveredStep(
                step_id=1, name="Make dough", start_frame=0, end_frame=450,
                duration_seconds=30, key_objects=["flour", "eggs", "bowl"],
                actions=["mix", "knead"], difficulty=3, hazards=[],
                common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=2, name="Rest dough", start_frame=450, end_frame=900,
                duration_seconds=30, key_objects=["dough", "plastic wrap"],
                actions=["cover", "rest"], difficulty=2, hazards=[],
                common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=3, name="Roll pasta", start_frame=900, end_frame=1350,
                duration_seconds=30, key_objects=["pasta machine", "dough"],
                actions=["roll", "fold"], difficulty=4, hazards=[],
                common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=4, name="Cut noodles", start_frame=1350, end_frame=1800,
                duration_seconds=30, key_objects=["knife", "pasta"],
                actions=["cut", "shape"], difficulty=3, hazards=["sharp knife"],
                common_mistakes=[], confidence=0.9
            ),
            DiscoveredStep(
                step_id=5, name="Cook pasta", start_frame=1800, end_frame=2250,
                duration_seconds=30, key_objects=["pot", "water", "pasta"],
                actions=["boil", "stir"], difficulty=2, hazards=["hot water"],
                common_mistakes=["overcooking"], confidence=0.9
            ),
            DiscoveredStep(
                step_id=6, name="Make sauce", start_frame=2250, end_frame=2700,
                duration_seconds=30, key_objects=["pan", "tomatoes", "garlic"],
                actions=["sauté", "simmer"], difficulty=3, hazards=["hot pan"],
                common_mistakes=[], confidence=0.9
            )
        ],
        overall_confidence=0.9
    )

    intermediate_profile = detect_difficulty_level(intermediate_task, video_duration_seconds=180)

    if intermediate_profile.overall_level != "intermediate":
        all_validation_failures.append(f"Test 3: Expected intermediate, got {intermediate_profile.overall_level}")
    if intermediate_profile.annotation_strategy.density != "medium":
        all_validation_failures.append(f"Test 3: Expected medium density, got {intermediate_profile.annotation_strategy.density}")

    logger.info(f"✓ Intermediate profile: level={intermediate_profile.overall_level}, score={intermediate_profile.overall_difficulty_score:.2f}, density={intermediate_profile.annotation_strategy.density}")

    # Test 4: Annotation filtering
    total_tests += 1
    logger.info("\n--- Test 4: Annotation filtering ---")

    sample_annotations = [
        {"type": "arrow", "priority": "high"},
        {"type": "warning", "severity": "critical", "priority": "medium"},
        {"type": "warning", "severity": "low", "priority": "low"},
        {"type": "technique_tip", "text": "Pro tip"},
        {"type": "callout", "priority": "medium"}
    ]

    # Filter for beginner (keep all)
    beginner_filtered = apply_difficulty_filter(sample_annotations, beginner_profile)
    if len(beginner_filtered) < len(sample_annotations) - 1:  # Should keep most
        all_validation_failures.append(f"Test 4: Beginner filter too aggressive ({len(beginner_filtered)}/{len(sample_annotations)})")

    # Filter for advanced (remove low-priority warnings, keep technique tips)
    advanced_filtered = apply_difficulty_filter(sample_annotations, advanced_profile)
    if len(advanced_filtered) >= len(sample_annotations):  # Should remove some
        all_validation_failures.append(f"Test 4: Advanced filter not removing enough ({len(advanced_filtered)}/{len(sample_annotations)})")

    logger.info(f"✓ Filtering: beginner={len(beginner_filtered)}/{len(sample_annotations)}, advanced={len(advanced_filtered)}/{len(sample_annotations)}")

    # Final validation result
    if all_validation_failures:
        logger.error(f"❌ VALIDATION FAILED - {len(all_validation_failures)} of {total_tests} tests failed:")
        for failure in all_validation_failures:
            logger.error(f"  - {failure}")
        sys.exit(1)
    else:
        logger.success(f"✅ VALIDATION PASSED - All {total_tests} tests produced expected results")
        logger.info("Adaptive difficulty module is validated and ready for integration")
        sys.exit(0)
