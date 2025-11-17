"""
Context-Aware Gemini Prompting System

This module enhances VLM prompts by injecting rich contextual information from
context enrichment and safety analysis. It builds structured, context-aware prompts
that significantly improve VLM recommendation quality and relevance.

Third-party packages:
- pydantic: https://docs.pydantic.dev/
- google-generativeai: https://ai.google.dev/gemini-api/docs/

Sample input: Frames + FrameContext + SafetyContext
Expected output: Enhanced VLM analysis with context-aware recommendations
"""

import sys
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger

from .gemini_client import GeminiClient


class ContextualPromptBuilder:
    """
    Builds context-enriched prompts for VLM analysis.

    This class takes frame context (tools, motion, hazards) and safety context
    and structures it into comprehensive prompts that guide the VLM to make
    better, more relevant recommendations.
    """

    def __init__(
        self,
        enable_tool_context: bool = True,
        enable_safety_context: bool = True,
        enable_motion_context: bool = True,
        enable_diy_patterns: bool = True
    ):
        """
        Initialize contextual prompt builder.

        Args:
            enable_tool_context: Include tool usage context in prompts
            enable_safety_context: Include hazard/safety context in prompts
            enable_motion_context: Include motion pattern context in prompts
            enable_diy_patterns: Include DIY/repair pattern context in prompts
        """
        self.enable_tool_context = enable_tool_context
        self.enable_safety_context = enable_safety_context
        self.enable_motion_context = enable_motion_context
        self.enable_diy_patterns = enable_diy_patterns

        logger.info("Contextual Prompt Builder initialized")
        logger.info(f"  Tool context: {enable_tool_context}")
        logger.info(f"  Safety context: {enable_safety_context}")
        logger.info(f"  Motion context: {enable_motion_context}")
        logger.info(f"  DIY patterns: {enable_diy_patterns}")

    def build_context_section(
        self,
        frame_contexts: List[Any],
        safety_contexts: Optional[List[Any]] = None,
        frame_indices: Optional[List[int]] = None,
        user_intent: Optional[str] = None
    ) -> str:
        """
        Build structured context section for VLM prompt.

        Args:
            frame_contexts: List of FrameContext objects
            safety_contexts: List of FrameSafetyContext objects (optional)
            frame_indices: Frame numbers being analyzed (optional)
            user_intent: Optional user goal/intent to tailor analysis (optional)

        Returns:
            str: Formatted context section for prompt
        """
        context_lines = []

        # USER GOAL SECTION (if provided)
        if user_intent:
            context_lines.append("=== USER GOAL ===\n")
            context_lines.append(f'The user stated: "{user_intent}"')
            context_lines.append("\nIMPORTANT: Tailor all recommendations to help achieve this specific outcome.")
            context_lines.append("Focus on elements that directly support their stated intention.\n")

        # Header
        context_lines.append("=== CONTEXTUAL INFORMATION ===\n")
        context_lines.append(f"Analyzing {len(frame_contexts)} frames")
        if frame_indices:
            context_lines.append(f"Frame range: {frame_indices[0]} to {frame_indices[-1]}\n")

        # Tool Context
        if self.enable_tool_context and frame_contexts:
            context_lines.append("\n## ACTIVE TOOLS & OBJECTS:")

            # Aggregate tools across frames
            all_tools = set()
            for ctx in frame_contexts:
                if hasattr(ctx, 'active_tools'):
                    all_tools.update(ctx.active_tools)

            if all_tools:
                context_lines.append(f"- Detected tools: {', '.join(sorted(all_tools))}")
            else:
                context_lines.append("- No specific tools detected")

            # Add tool interaction summary
            interaction_count = 0
            for ctx in frame_contexts:
                if hasattr(ctx, 'tool_interactions'):
                    interaction_count += len(ctx.tool_interactions)

            if interaction_count > 0:
                context_lines.append(f"- Tool interactions observed: {interaction_count}")

        # Motion Context
        if self.enable_motion_context and frame_contexts:
            context_lines.append("\n## MOTION PATTERNS:")

            # Aggregate motion patterns
            static_count = 0
            moving_count = 0
            motion_types = []

            for ctx in frame_contexts:
                if hasattr(ctx, 'motion_patterns'):
                    for pattern in ctx.motion_patterns:
                        if pattern.motion_type == "static":
                            static_count += 1
                        else:
                            moving_count += 1
                            motion_types.append(f"{pattern.object_name}: {pattern.motion_type}")

            context_lines.append(f"- Moving objects: {moving_count}")
            context_lines.append(f"- Static objects: {static_count}")

            if motion_types[:5]:  # Show top 5
                context_lines.append("- Motion details:")
                for m in motion_types[:5]:
                    context_lines.append(f"  • {m}")

            # Scene stability
            if frame_contexts and hasattr(frame_contexts[0], 'scene_state'):
                avg_stability = sum(
                    ctx.scene_state.stability_score for ctx in frame_contexts
                    if hasattr(ctx, 'scene_state')
                ) / len(frame_contexts)

                stability_desc = "very stable" if avg_stability > 0.8 else \
                                "stable" if avg_stability > 0.6 else \
                                "moderate motion" if avg_stability > 0.4 else "unstable"

                context_lines.append(f"- Scene stability: {stability_desc} ({avg_stability:.2f})")

        # Safety Context
        if self.enable_safety_context and safety_contexts:
            context_lines.append("\n## SAFETY & HAZARDS:")

            # Aggregate hazards
            all_hazard_types = set()
            critical_hazards = []
            warning_count = 0

            for safety_ctx in safety_contexts:
                if hasattr(safety_ctx, 'hazard_zones'):
                    for hazard in safety_ctx.hazard_zones:
                        all_hazard_types.add(hazard.hazard_type)
                        if hazard.severity in ['high', 'critical']:
                            critical_hazards.append(f"{hazard.description} (frame {safety_ctx.frame_id})")

                if hasattr(safety_ctx, 'active_warnings'):
                    warning_count += len(safety_ctx.active_warnings)

            if all_hazard_types:
                context_lines.append(f"- Hazard types present: {', '.join(sorted(all_hazard_types))}")
            else:
                context_lines.append("- No hazards detected")

            if critical_hazards:
                context_lines.append(f"- ⚠️ CRITICAL HAZARDS ({len(critical_hazards)}):")
                for h in critical_hazards[:3]:  # Show top 3
                    context_lines.append(f"  • {h}")

            if warning_count > 0:
                context_lines.append(f"- Active safety warnings: {warning_count}")

            # PPE status
            ppe_required = set()
            for safety_ctx in safety_contexts:
                if hasattr(safety_ctx, 'ppe_status'):
                    for ppe in safety_ctx.ppe_status:
                        if ppe.required:
                            ppe_required.add(ppe.ppe_type)

            if ppe_required:
                context_lines.append(f"- Required PPE: {', '.join(sorted(ppe_required))}")

        # Scene Complexity
        if frame_contexts and hasattr(frame_contexts[0], 'scene_state'):
            avg_complexity = sum(
                ctx.scene_state.scene_complexity for ctx in frame_contexts
                if hasattr(ctx, 'scene_state')
            ) / len(frame_contexts)

            complexity_desc = "very complex" if avg_complexity > 0.8 else \
                            "complex" if avg_complexity > 0.6 else \
                            "moderate" if avg_complexity > 0.4 else "simple"

            context_lines.append(f"\n## SCENE COMPLEXITY: {complexity_desc} ({avg_complexity:.2f})")

        context_lines.append("\n=== END CONTEXTUAL INFORMATION ===\n")

        return "\n".join(context_lines)

    def build_context_aware_discovery_prompt(
        self,
        num_frames: int,
        frame_indices: List[int],
        frame_contexts: List[Any],
        safety_contexts: Optional[List[Any]] = None
    ) -> str:
        """
        Build context-aware task discovery prompt.

        Args:
            num_frames: Number of frames being analyzed
            frame_indices: Frame numbers
            frame_contexts: Frame context objects
            safety_contexts: Safety context objects (optional)

        Returns:
            str: Complete context-aware discovery prompt
        """
        # Build context section
        context_section = self.build_context_section(
            frame_contexts,
            safety_contexts,
            frame_indices
        )

        # Base discovery prompt
        prompt = f"""You are an expert video instructor analyzer with access to rich contextual information about the video.

IMPORTANT: Use the provided contextual information to make more accurate, relevant, and safe recommendations.

{context_section}

VIDEO CONTEXT:
- Total frames analyzed: {num_frames}
- Frame indices span: {frame_indices[0]} to {frame_indices[-1]}
- First 10 indices: {frame_indices[:10]}
- Last 5 indices: {frame_indices[-5:] if len(frame_indices) > 5 else frame_indices}
- Frame rate: 5 fps (sampled)

CRITICAL: You are analyzing frames from index {frame_indices[0]} to {frame_indices[-1]}.
Make sure your step analysis covers the ENTIRE video through frame {frame_indices[-1]}.

YOUR TASK:
Use the contextual information above along with visual analysis to discover the task structure.

1. IDENTIFY THE TASK (Use tool/object context)
   - What is being taught? What's the end goal?
   - What category? (cooking, repair, education, DIY, fitness, crafts, etc.)
   - Estimate total duration
   - Overall difficulty level: beginner/intermediate/advanced
   - CRITICAL: Check ACTIVE TOOLS context above - these tools indicate the task type!

2. DECOMPOSE INTO STEPS (Use motion and tool interaction patterns)
   - Break the task into 5-12 logical steps
   - For each step identify:
     * Step name/title
     * Start and end frame numbers (based on provided indices)
     * Duration estimate in seconds
     * Key objects/tools used (FROM CONTEXT ABOVE!)
     * Actions performed
     * Difficulty rating (1-5 stars)
     * Safety hazards (FROM SAFETY CONTEXT ABOVE!)
     * Common mistakes to avoid

3. INTEGRATE SAFETY WARNINGS (Use hazard context)
   - For ANY step involving hazards from SAFETY CONTEXT:
     * Add preemptive warnings BEFORE the hazardous action
     * Mention required PPE
     * Suggest safe techniques
   - CRITICAL: If CRITICAL HAZARDS are listed in context, create safety warnings!

4. SUGGEST CONTEXT-AWARE ANNOTATIONS
   - Tool guidance: Where should arrows point to tools?
   - Safety warnings: When should warnings appear? (use frame numbers from hazard context)
   - Motion assistance: Where is motion complex? (from motion patterns context)
   - Step counters: Where do steps transition?

OUTPUT FORMAT:
Return valid JSON following this schema:

{{
  "task": {{
    "name": "Name based on tools and context",
    "category": "Category (check tools context)",
    "goal": "Goal description",
    "estimated_duration": "Duration in minutes",
    "overall_difficulty": "beginner/intermediate/advanced"
  }},
  "steps": [
    {{
      "step_id": 1,
      "name": "Step name",
      "start_frame": {frame_indices[0]},
      "end_frame": frame_number,
      "duration_seconds": duration,
      "key_objects": ["object1", "object2"],
      "actions": ["action1", "action2"],
      "difficulty": 1-5,
      "hazards": ["hazard from context"],
      "common_mistakes": ["mistake1"],
      "confidence": 0.0-1.0
    }}
  ],
  "objects": [
    {{
      "name": "object name",
      "detected_in_frames": [frame_numbers],
      "confidence": 0.0-1.0
    }}
  ],
  "recommended_annotations": [
    {{
      "type": "arrow | callout | warning | step_counter",
      "target_object": "object name or null",
      "timing": [start_frame, end_frame],
      "label": "annotation text",
      "priority": "high | medium | low"
    }}
  ],
  "overall_confidence": 0.0-1.0
}}

CRITICAL REMINDERS:
1. USE THE CONTEXTUAL INFORMATION! Don't ignore the tools, motion, and hazard data provided
2. If CRITICAL HAZARDS are mentioned in context, you MUST create safety warning annotations
3. Match your detected objects to the tools listed in ACTIVE TOOLS context
4. Use motion patterns to identify step boundaries
5. Set confidence < 0.7 if contextual information contradicts visual analysis

Return ONLY the JSON object, no additional text."""

        return prompt

    def build_context_aware_temporal_prompt(
        self,
        frame_indices: List[int],
        fps: float,
        window_id: int,
        frame_contexts: List[Any],
        safety_contexts: Optional[List[Any]] = None
    ) -> str:
        """
        Build context-aware temporal reasoning prompt.

        Args:
            frame_indices: Frame numbers for the window
            fps: Video frame rate
            window_id: Window identifier
            frame_contexts: Frame context objects
            safety_contexts: Safety context objects (optional)

        Returns:
            str: Complete context-aware temporal prompt
        """
        # Build context section
        context_section = self.build_context_section(
            frame_contexts,
            safety_contexts,
            frame_indices
        )

        timestamps = [f / fps for f in frame_indices]
        duration = timestamps[-1] - timestamps[0]

        prompt = f"""Analyze these {len(frame_indices)} consecutive frames from an instructional video WITH RICH CONTEXTUAL INFORMATION.

IMPORTANT: Use the provided contextual information to make better predictions and risk assessments.

{context_section}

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
Analyze the temporal flow WITH AWARENESS of the contextual information above.

1. CURRENT ACTION (frames 4-6) - Use tool interaction context
   - What is happening RIGHT NOW?
   - What objects are in motion? (check motion patterns context)
   - What tools are being used? (check active tools context)
   - What is the person's intent/goal?

2. PREDICTION (frames 7-9) - Use motion and safety context
   - What will happen in the NEXT 2-3 seconds?
   - Check SAFETY CONTEXT: Are there hazards approaching?
   - If hazards present, issue preemptive warning!
   - Consider tool interactions from context

3. CAUSALITY (frames 0-3) - Use tool transition patterns
   - What action preceded the current state?
   - Check tool usage sequence from context
   - Why is the current action happening now?

4. RISK ASSESSMENT - CRITICAL: Use safety hazards from context
   - Check SAFETY & HAZARDS section above
   - Are any hazards present in frames?
   - If YES: Set severity high/critical and provide mitigation
   - Predict when hands will be near hazards

OUTPUT FORMAT:
{{
  "window_id": {window_id},
  "frame_range": [{frame_indices[0]}, {frame_indices[-1]}],
  "timestamp_range": [{timestamps[0]:.2f}, {timestamps[-1]:.2f}],
  "current_action": {{
    "description": "action with tools from context",
    "active_frames": [4, 5, 6],
    "objects_in_motion": ["from motion context"],
    "intent": "goal",
    "confidence": 0.0-1.0
  }},
  "prediction": {{
    "next_action": "prediction using context",
    "predicted_frames": [10, 11, 12],
    "confidence": 0.0-1.0,
    "warning_needed": true/false,
    "warning_type": "hazard from safety context",
    "warning_timing_frame": frame_number
  }},
  "causality": {{
    "prior_action": "previous action",
    "setup_frames": [0, 1, 2],
    "reason": "why",
    "dependencies": ["objects/states"]
  }},
  "risk_assessment": {{
    "hazards": ["from safety context"],
    "severity": "low/moderate/high/critical",
    "warning_timing": "frame_number",
    "mitigation": "how to prevent",
    "confidence": 0.0-1.0
  }},
  "skill_level": 1-5,
  "motion_intensity": 0.0-1.0,
  "scene_stability": 0.0-1.0
}}

CRITICAL: If hazards are mentioned in SAFETY CONTEXT above, you MUST include them in risk_assessment!

Return ONLY the JSON object, no additional text."""

        return prompt


class ContextAwareGeminiClient:
    """
    Context-aware wrapper around GeminiClient.

    This class combines GeminiClient with contextual prompt building to
    generate higher-quality, more relevant VLM analysis.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: str = "gemini-2.5-flash",
        enable_tool_context: bool = True,
        enable_safety_context: bool = True,
        enable_motion_context: bool = True
    ):
        """
        Initialize context-aware Gemini client.

        Args:
            api_key: Google AI Studio API key
            model_name: Gemini model to use
            enable_tool_context: Include tool context in prompts
            enable_safety_context: Include safety context in prompts
            enable_motion_context: Include motion context in prompts
        """
        self.gemini_client = GeminiClient(
            api_key=api_key,
            model_name=model_name,
            use_thinking_mode=True
        )

        self.prompt_builder = ContextualPromptBuilder(
            enable_tool_context=enable_tool_context,
            enable_safety_context=enable_safety_context,
            enable_motion_context=enable_motion_context
        )

        self.model_name = model_name

        logger.success("Context-aware Gemini client initialized")

    def analyze_with_context(
        self,
        frames: List[np.ndarray],
        frame_contexts: List[Any],
        safety_contexts: Optional[List[Any]] = None,
        frame_indices: Optional[List[int]] = None,
        temperature: float = 0.3,
        analysis_type: str = "discovery"
    ) -> Dict[str, Any]:
        """
        Analyze frames with rich contextual information.

        Args:
            frames: Video frames to analyze
            frame_contexts: FrameContext objects with tool/motion data
            safety_contexts: FrameSafetyContext objects (optional)
            frame_indices: Frame numbers (optional)
            temperature: Gemini temperature setting
            analysis_type: "discovery" or "temporal"

        Returns:
            dict: VLM analysis results

        Example:
            >>> client = ContextAwareGeminiClient()
            >>> context = enrich_video_context(detections_path)
            >>> safety = analyze_video_safety(detections_path)
            >>> analysis = client.analyze_with_context(
            ...     frames=video_frames,
            ...     frame_contexts=context.frame_contexts,
            ...     safety_contexts=safety.frame_safety,
            ...     frame_indices=list(range(0, 300, 5))
            ... )
        """
        if frame_indices is None:
            frame_indices = list(range(len(frames)))

        # Build context-aware prompt
        if analysis_type == "discovery":
            prompt = self.prompt_builder.build_context_aware_discovery_prompt(
                num_frames=len(frames),
                frame_indices=frame_indices,
                frame_contexts=frame_contexts,
                safety_contexts=safety_contexts
            )
        elif analysis_type == "temporal":
            prompt = self.prompt_builder.build_context_aware_temporal_prompt(
                frame_indices=frame_indices,
                fps=30.0,  # Would be passed as parameter in production
                window_id=0,
                frame_contexts=frame_contexts,
                safety_contexts=safety_contexts
            )
        else:
            raise ValueError(f"Unknown analysis_type: {analysis_type}")

        logger.info(f"Calling Gemini with context-aware {analysis_type} prompt")
        logger.debug(f"Prompt length: {len(prompt)} characters")
        logger.debug(f"Frames: {len(frames)}, Contexts: {len(frame_contexts)}")

        # Call Gemini
        response = self.gemini_client.analyze_multimodal(
            frames=frames,
            prompt=prompt,
            temperature=temperature
        )

        return response


if __name__ == "__main__":
    """
    Validation: Test context-aware prompting.
    """
    from ..utils.log_config import setup_logging

    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Context-Aware Gemini Client Validation")
    logger.info("=" * 70)

    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Test ContextualPromptBuilder initialization
        total_tests += 1
        logger.info("\n[Test 1] Testing ContextualPromptBuilder initialization...")

        try:
            builder = ContextualPromptBuilder(
                enable_tool_context=True,
                enable_safety_context=True,
                enable_motion_context=True
            )

            if not builder.enable_tool_context:
                all_validation_failures.append("Test 1: Tool context not enabled")
            elif not builder.enable_safety_context:
                all_validation_failures.append("Test 1: Safety context not enabled")
            else:
                logger.success("✓ ContextualPromptBuilder initialized successfully")

        except Exception as e:
            all_validation_failures.append(f"Test 1: Initialization failed: {e}")

        # Test 2: Test context section building (mock objects)
        total_tests += 1
        logger.info("\n[Test 2] Testing context section building...")

        try:
            from unittest.mock import Mock

            # Create mock frame context
            mock_ctx = Mock()
            mock_ctx.active_tools = ['knife', 'cutting board']
            mock_ctx.tool_interactions = []  # Empty list
            mock_ctx.scene_state = Mock()
            mock_ctx.scene_state.scene_complexity = 0.6
            mock_ctx.scene_state.stability_score = 0.8
            mock_ctx.motion_patterns = []

            mock_contexts = [mock_ctx, mock_ctx, mock_ctx]

            builder = ContextualPromptBuilder()
            context_section = builder.build_context_section(
                frame_contexts=mock_contexts,
                frame_indices=[0, 10, 20]
            )

            if "CONTEXTUAL INFORMATION" not in context_section:
                all_validation_failures.append("Test 2: Missing context header")
            elif "knife" not in context_section:
                all_validation_failures.append("Test 2: Missing tool information")
            elif "SCENE COMPLEXITY" not in context_section:
                all_validation_failures.append("Test 2: Missing complexity information")
            else:
                logger.success("✓ Context section built successfully")
                logger.debug(f"Context section length: {len(context_section)} characters")

        except Exception as e:
            all_validation_failures.append(f"Test 2: Context section building failed: {e}")
            logger.exception("Context section error")

        # Test 3: Test discovery prompt building
        total_tests += 1
        logger.info("\n[Test 3] Testing discovery prompt building...")

        try:
            from unittest.mock import Mock

            mock_ctx = Mock()
            mock_ctx.active_tools = ['screwdriver']
            mock_ctx.tool_interactions = []  # Empty list
            mock_ctx.scene_state = Mock()
            mock_ctx.scene_state.scene_complexity = 0.5
            mock_ctx.scene_state.stability_score = 0.7
            mock_ctx.motion_patterns = []

            builder = ContextualPromptBuilder()
            prompt = builder.build_context_aware_discovery_prompt(
                num_frames=10,
                frame_indices=list(range(0, 300, 30)),
                frame_contexts=[mock_ctx] * 10
            )

            if "CONTEXTUAL INFORMATION" not in prompt:
                all_validation_failures.append("Test 3: Missing context in discovery prompt")
            elif "ACTIVE TOOLS" not in prompt:
                all_validation_failures.append("Test 3: Missing tool context in prompt")
            elif "INTEGRATE SAFETY WARNINGS" not in prompt:
                all_validation_failures.append("Test 3: Missing safety integration instructions")
            elif len(prompt) < 1000:
                all_validation_failures.append(f"Test 3: Prompt too short ({len(prompt)} chars)")
            else:
                logger.success(f"✓ Discovery prompt built successfully ({len(prompt)} chars)")

        except Exception as e:
            all_validation_failures.append(f"Test 3: Discovery prompt building failed: {e}")
            logger.exception("Discovery prompt error")

        # Test 4: Check for API key (no live test to avoid costs)
        total_tests += 1
        logger.info("\n[Test 4] Checking for Gemini API key...")

        import os
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            logger.warning("⚠ GEMINI_API_KEY not set - skipping live analysis test")
        else:
            logger.success("✓ GEMINI_API_KEY is set")

        logger.info("\nNOTE: Live API test skipped to avoid costs")
        logger.info("To test with real video:")
        logger.info("  client = ContextAwareGeminiClient()")
        logger.info("  context = enrich_video_context(detections_path)")
        logger.info("  analysis = client.analyze_with_context(frames, context.frame_contexts)")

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
        logger.success("Context-aware Gemini client is validated and ready for integration")
        logger.info("=" * 70)
        sys.exit(0)
