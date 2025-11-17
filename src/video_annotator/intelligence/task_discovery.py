"""
Zero-Template Task Discovery Module

This module automatically discovers task structure from video frames without
requiring pre-defined templates. It uses Gemini 2.5's reasoning capabilities
to identify goals, steps, objects, and hazards from visual analysis alone.

Third-party packages:
- pydantic: https://docs.pydantic.dev/
- google-generativeai: https://ai.google.dev/gemini-api/docs/

Sample input: List of video frames sampled at 5fps
Expected output: TaskStructure with discovered steps, objects, difficulty

Chain-of-Thought Prompting Strategy:
1. IDENTIFY THE TASK: What is being taught? What's the goal?
2. DECOMPOSE INTO STEPS: Break into 5-12 logical phases
3. ANALYZE DIFFICULTY: Assess skill level required
4. SUGGEST ANNOTATIONS: Where would overlays help?
"""

import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger


class DiscoveredObject(BaseModel):
    """An object identified in the video."""
    name: str = Field(..., description="Object name (e.g., 'rice noodles', 'wok')")
    detected_in_frames: List[int] = Field(default_factory=list, description="Frame indices where object appears")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Detection confidence")


class DiscoveredStep(BaseModel):
    """A step identified in the video."""
    step_id: int = Field(..., description="Step number (1-based)")
    name: str = Field(..., description="Step title")
    start_frame: int = Field(..., description="Starting frame number")
    end_frame: int = Field(..., description="Ending frame number")
    duration_seconds: float = Field(..., description="Estimated duration")
    key_objects: List[str] = Field(default_factory=list, description="Objects used in this step")
    actions: List[str] = Field(default_factory=list, description="Actions performed")
    difficulty: int = Field(..., ge=1, le=5, description="Difficulty rating (1-5)")
    hazards: List[str] = Field(default_factory=list, description="Safety hazards")
    common_mistakes: List[str] = Field(default_factory=list, description="Common errors")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Step identification confidence")


class RecommendedAnnotation(BaseModel):
    """A recommended overlay annotation."""
    type: str = Field(..., description="Overlay type: arrow, callout, warning, etc.")
    target_object: Optional[str] = Field(None, description="Object to annotate (None for general annotations like step counters)")
    timing: List[int] = Field(..., description="[start_frame, end_frame]")
    label: str = Field(..., description="Annotation text")
    priority: str = Field(..., description="Priority: high, medium, low")


class TaskStructure(BaseModel):
    """Complete task structure discovered from video."""
    task: Dict[str, Any] = Field(..., description="Task metadata")
    steps: List[DiscoveredStep] = Field(..., description="Identified steps")
    objects: List[DiscoveredObject] = Field(default_factory=list, description="All detected objects")
    recommended_annotations: List[RecommendedAnnotation] = Field(default_factory=list, description="Suggested overlays")
    overall_confidence: float = Field(..., ge=0.0, le=1.0, description="Overall analysis confidence")
    user_intent: Optional[str] = Field(None, description="User's stated goal or intent for learning this task")


def build_discovery_prompt(num_frames: int, frame_indices: List[int], user_intent: Optional[str] = None) -> str:
    """
    Build chain-of-thought prompt for zero-template task discovery.

    Args:
        num_frames: Number of frames being analyzed
        frame_indices: Frame numbers for provided frames
        user_intent: Optional user goal/intent to tailor analysis

    Returns:
        str: Formatted discovery prompt

    Note:
        Uses chain-of-thought reasoning to guide VLM through discovery process.
        If user_intent is provided, analysis is tailored to help achieve that specific goal.
    """
    # Build USER GOAL section if intent provided
    user_goal_section = ""
    if user_intent:
        user_goal_section = f"""
=== USER GOAL ===
The user stated: "{user_intent}"

IMPORTANT: Tailor your entire analysis to help the user achieve this specific outcome.
- Focus on elements that directly support their stated intention
- Prioritize steps and techniques that are critical to their goal
- Highlight quality indicators or success criteria relevant to their objective
- Adjust difficulty assessment and recommendations based on their goal sophistication

"""

    prompt = f"""You are an expert video instructor analyzer. Analyze this instructional video WITHOUT any predefined templates.
{user_goal_section}
VIDEO CONTEXT:
- Total frames analyzed: {num_frames}
- Frame indices span: {frame_indices[0]} to {frame_indices[-1]}
- First 10 indices: {frame_indices[:10]}
- Last 5 indices: {frame_indices[-5:] if len(frame_indices) > 5 else frame_indices}
- Frame rate: 5 fps (sampled)

CRITICAL: You are analyzing frames from index {frame_indices[0]} to {frame_indices[-1]}.
Make sure your step analysis covers the ENTIRE video through frame {frame_indices[-1]}.
Do NOT stop analysis early - examine ALL {num_frames} frames provided.

YOUR TASK:
Use chain-of-thought reasoning to discover the task structure.

1. IDENTIFY THE TASK
   - What is being taught? What's the end goal?
   - What category? (cooking, repair, education, DIY, fitness, crafts, etc.)
   - Estimate total duration
   - Overall difficulty level: beginner/intermediate/advanced

2. DECOMPOSE INTO STEPS
   - Break the task into 5-12 logical steps
   - For each step identify:
     * Step name/title
     * Start and end frame numbers (based on provided indices)
     * Duration estimate in seconds
     * Key objects/tools used
     * Actions performed
     * Difficulty rating (1-5 stars)
     * Safety hazards (if any)
     * Common mistakes to avoid

3. IDENTIFY KEY OBJECTS
   - List all important objects/tools visible
   - Note which frames each object appears in
   - Estimate confidence for each object detection

4. SUGGEST ANNOTATIONS
   - Where should arrows point?
   - Which steps need callout explanations?
   - Where are safety warnings needed?
   - What step counters should show?

OUTPUT FORMAT:
Return valid JSON following this schema:

{{
  "task": {{
    "name": "Cooking Pad Thai",
    "category": "cooking",
    "goal": "Prepare authentic Thai stir-fried noodles",
    "estimated_duration": "18 minutes",
    "overall_difficulty": "intermediate"
  }},
  "steps": [
    {{
      "step_id": 1,
      "name": "Prepare ingredients",
      "start_frame": 0,
      "end_frame": {frame_indices[-1]},
      "duration_seconds": 90,
      "key_objects": ["rice noodles", "shrimp", "cutting board"],
      "actions": ["soak", "devein", "chop"],
      "difficulty": 2,
      "hazards": ["knife handling"],
      "common_mistakes": ["Over-soaking noodles"],
      "confidence": 0.95
    }}
  ],
  "objects": [
    {{
      "name": "rice noodles",
      "detected_in_frames": [0, 30, 60, 90],
      "confidence": 0.92
    }}
  ],
  "recommended_annotations": [
    {{
      "type": "arrow",
      "target_object": "rice noodles",
      "timing": [0, {frame_indices[-1]}],
      "label": "Soak in warm water for 10 minutes",
      "priority": "high"
    }},
    {{
      "type": "step_counter",
      "target_object": null,
      "timing": [0, {frame_indices[-1]}],
      "label": "Step 1/5",
      "priority": "medium"
    }}
  ],
  "overall_confidence": 0.88
}}

IMPORTANT:
- Be specific about frame ranges based on actual visual evidence
- Set confidence < 0.7 if you're uncertain about any analysis
- Identify ALL visible objects, not just a few
- Suggest annotations where they would genuinely help viewers
- Think step-by-step, show your reasoning

Return ONLY the JSON object, no additional text."""

    return prompt


def discover_task_structure(
    frames: List[np.ndarray],
    frame_indices: List[int],
    gemini_client: Any,
    user_intent: Optional[str] = None
) -> TaskStructure:
    """
    Automatically discover task structure from video frames without templates.

    This is the core function for zero-template task understanding. It uses
    Gemini 2.5 with chain-of-thought prompting to analyze video frames and
    identify the task being performed, its steps, objects, and difficulty.

    Args:
        frames: List of video frames as numpy arrays (RGB)
        frame_indices: Frame numbers corresponding to each frame
        gemini_client: Initialized GeminiClient instance
        user_intent: Optional user goal/intent to tailor analysis

    Returns:
        TaskStructure: Discovered task with steps, objects, and annotations

    Raises:
        ValueError: If discovery fails or response is invalid
        RuntimeError: If Gemini API calls fail

    Example:
        >>> from video_annotator.models.gemini_client import GeminiClient
        >>> client = GeminiClient()
        >>> frames = sample_frames_at_5fps(video_path)
        >>> indices = list(range(0, len(frames) * 30, 30))  # Assuming 30fps
        >>> task = discover_task_structure(frames, indices, client)
        >>> print(f"Discovered: {task.task['name']}")
        >>> print(f"Steps: {len(task.steps)}")
    """
    logger.info(f"Discovering task structure from {len(frames)} frames")
    logger.info(f"Frame range: {frame_indices[0]} to {frame_indices[-1]}")
    if user_intent:
        logger.info(f"🎯 User intent: \"{user_intent}\"")

    # Build discovery prompt with user intent
    prompt = build_discovery_prompt(len(frames), frame_indices, user_intent=user_intent)
    logger.debug(f"Prompt built ({len(prompt)} characters)")

    # Call Gemini 2.5 with thinking mode for complex reasoning
    try:
        logger.info("Calling Gemini 2.5 for task discovery...")
        response = gemini_client.analyze_multimodal(
            frames=frames,
            prompt=prompt,
            temperature=0.3  # Reduced from 0.7 for more consistent step counts (professional mode requirement)
        )

        logger.success("Task discovery response received")
        logger.debug(f"Response keys: {list(response.keys())}")

        # Parse into TaskStructure model
        task_structure = TaskStructure(**response)

        # Add user_intent to the task structure if provided
        if user_intent:
            task_structure.user_intent = user_intent

        logger.success(
            f"Task discovered: {task_structure.task.get('name', 'Unknown')} "
            f"({len(task_structure.steps)} steps, "
            f"confidence={task_structure.overall_confidence:.2f})"
        )

        return task_structure

    except Exception as e:
        logger.error(f"Task discovery failed: {e}")
        raise ValueError(f"Failed to discover task structure: {e}")


if __name__ == "__main__":
    """
    Validation: Test task discovery with synthetic data.
    """
    from ..utils.log_config import setup_logging
    from ..models.gemini_client import GeminiClient

    # Setup logging
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Task Discovery Module Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Validate Pydantic models
        total_tests += 1
        logger.info("\n[Test 1] Validating Pydantic models...")

        try:
            # Test DiscoveredObject
            obj = DiscoveredObject(
                name="test_object",
                detected_in_frames=[0, 10, 20],
                confidence=0.95
            )

            # Test DiscoveredStep
            step = DiscoveredStep(
                step_id=1,
                name="Test Step",
                start_frame=0,
                end_frame=100,
                duration_seconds=3.33,
                key_objects=["test_object"],
                actions=["test_action"],
                difficulty=3,
                hazards=[],
                common_mistakes=[],
                confidence=0.90
            )

            # Test TaskStructure
            task = TaskStructure(
                task={"name": "Test Task", "category": "test"},
                steps=[step],
                objects=[obj],
                recommended_annotations=[],
                overall_confidence=0.85
            )

            logger.success("✓ Pydantic models validated successfully")
        except Exception as e:
            all_validation_failures.append(f"Test 1: Model validation failed: {e}")

        # Test 2: Test prompt building
        total_tests += 1
        logger.info("\n[Test 2] Testing prompt building...")

        try:
            prompt = build_discovery_prompt(num_frames=10, frame_indices=list(range(0, 300, 30)))

            if "chain-of-thought" not in prompt.lower():
                all_validation_failures.append("Test 2: Prompt missing chain-of-thought instructions")
            elif "IDENTIFY THE TASK" not in prompt:
                all_validation_failures.append("Test 2: Prompt missing task identification section")
            elif "DECOMPOSE INTO STEPS" not in prompt:
                all_validation_failures.append("Test 2: Prompt missing step decomposition section")
            elif len(prompt) < 500:
                all_validation_failures.append(f"Test 2: Prompt too short ({len(prompt)} chars)")
            else:
                logger.success(f"✓ Prompt built successfully ({len(prompt)} characters)")
        except Exception as e:
            all_validation_failures.append(f"Test 2: Prompt building failed: {e}")

        # Test 3: Check for Gemini client availability
        total_tests += 1
        logger.info("\n[Test 3] Checking Gemini client availability...")

        import os
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            logger.warning("⚠ GEMINI_API_KEY not set - skipping live discovery test")
        else:
            logger.success("✓ GEMINI_API_KEY is set")

        # Test 4: Test discover_task_structure signature
        total_tests += 1
        logger.info("\n[Test 4] Testing discover_task_structure signature...")

        try:
            import inspect
            sig = inspect.signature(discover_task_structure)
            params = list(sig.parameters.keys())

            if 'frames' not in params:
                all_validation_failures.append("Test 4: Missing 'frames' parameter")
            elif 'frame_indices' not in params:
                all_validation_failures.append("Test 4: Missing 'frame_indices' parameter")
            elif 'gemini_client' not in params:
                all_validation_failures.append("Test 4: Missing 'gemini_client' parameter")
            else:
                logger.success("✓ Function signature validated")
        except Exception as e:
            all_validation_failures.append(f"Test 4: Signature validation failed: {e}")

        # Note: Live API test skipped to avoid costs
        logger.info("\n" + "=" * 70)
        logger.info("NOTE: Live task discovery test skipped to avoid API costs")
        logger.info("To test with real video:")
        logger.info("  from video_annotator.intelligence.task_discovery import discover_task_structure")
        logger.info("  from video_annotator.models.gemini_client import GeminiClient")
        logger.info("  client = GeminiClient()")
        logger.info("  frames = sample_frames_at_5fps('video.mp4')")
        logger.info("  task = discover_task_structure(frames, frame_indices, client)")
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
        logger.success("Task discovery module is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
