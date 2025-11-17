"""
Iterative Refinement Orchestrator for 3-Pass VLM Analysis

This module orchestrates the 3-pass iterative refinement pipeline for video annotation:
- Pass 1: Discovery (zero-template task understanding)
- Pass 2: Self-Critique (review and refinement)
- Pass 3: Predictive (look-ahead analysis with adaptive difficulty)

Third-party packages:
- pydantic: https://docs.pydantic.dev/
- google-generativeai: https://ai.google.dev/gemini-api/docs/

Sample input: Video path or frames, GeminiClient instance
Expected output: RefinedAnnotations with approved/rejected splits
"""

import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger

from ..intelligence.task_discovery import TaskStructure, discover_task_structure


class DraftAnnotations(BaseModel):
    """Output from Pass 1: Discovery."""
    task_structure: TaskStructure = Field(..., description="Discovered task structure")
    pass_duration_seconds: float = Field(..., description="Pass 1 processing time")
    cost_estimate: float = Field(..., description="Estimated API cost for this pass")
    timestamp: str = Field(..., description="ISO timestamp when pass completed")


class PassImprovement(BaseModel):
    """Improvement made during Pass 2 critique."""
    category: str = Field(..., description="accuracy, completeness, quality, timing")
    description: str = Field(..., description="What was improved")
    before_value: Any = Field(None, description="Value before improvement")
    after_value: Any = Field(None, description="Value after improvement")


class RefinedAnnotations(BaseModel):
    """Output from Pass 2: Self-Critique."""
    revised_structure: TaskStructure = Field(..., description="Improved task structure")
    improvements: List[PassImprovement] = Field(default_factory=list, description="List of improvements made")
    confidence_adjustments: Dict[str, Any] = Field(default_factory=dict, description="Confidence score changes")
    pass_duration_seconds: float = Field(..., description="Pass 2 processing time")
    cost_estimate: float = Field(..., description="Estimated API cost for this pass")
    timestamp: str = Field(..., description="ISO timestamp when pass completed")


class PredictiveOverlay(BaseModel):
    """Predictive overlay from Pass 3. Supports multiple overlay types including technique_highlight."""
    type: str = Field(..., description="next_step_hint, preemptive_warning, error_prevention, progress_estimate, technique_highlight")
    trigger_frame: int = Field(..., description="Frame where overlay should appear")

    # Legacy fields (for next_step_hint, preemptive_warning, error_prevention)
    message: Optional[str] = Field(None, description="Overlay message text (legacy)")

    # New technique_highlight fields
    instruction: Optional[str] = Field(None, description="Technique coaching instruction text")
    practical_benefit: Optional[str] = Field(None, description="Practical outcome of this technique")
    professional_context: Optional[str] = Field(None, description="Professional benchmark or context")
    technique_type: Optional[str] = Field(None, description="hand_grip, tool_angle, body_posture, motion_pattern, multi_dimension")
    phase: Optional[str] = Field(None, description="setup, execution, completion")

    # Common fields
    confidence: float = Field(..., ge=0.0, le=1.0, description="Prediction confidence")
    style: Optional[str] = Field(None, description="Rendering style")
    duration_frames: Optional[int] = Field(None, description="How long to show overlay")
    duration: Optional[str] = Field(None, description="Duration descriptor (e.g., 'phase_based')")
    target_frame: Optional[int] = Field(None, description="Frame when predicted event occurs")


class AdaptiveStrategy(BaseModel):
    """Adaptive annotation strategy from Pass 3."""
    detected_skill_level: str = Field(..., description="beginner, intermediate, advanced")
    annotation_density: str = Field(..., description="high, medium, low")
    arrows_per_step: float = Field(..., description="Average arrows per step")
    callouts_per_minute: float = Field(..., description="Callouts per minute")
    show_all_safety_warnings: bool = Field(..., description="Whether to show all warnings")
    show_technique_highlights: bool = Field(..., description="Whether to show pro tips")
    label_style: str = Field(..., description="detailed, moderate, minimal")


class FinalAnnotations(BaseModel):
    """Output from Pass 3: Predictive Intelligence."""
    final_structure: TaskStructure = Field(..., description="Final task structure")
    predictive_overlays: List[PredictiveOverlay] = Field(default_factory=list, description="Predictive annotations")
    adaptive_strategy: AdaptiveStrategy = Field(..., description="Adaptive difficulty strategy")
    pass_duration_seconds: float = Field(..., description="Pass 3 processing time")
    cost_estimate: float = Field(..., description="Estimated API cost for this pass")
    timestamp: str = Field(..., description="ISO timestamp when pass completed")


class ApprovedAnnotations(BaseModel):
    """Final approved annotations after confidence filtering."""
    annotations: List[Any] = Field(..., description="Approved annotations (confidence >= threshold)")
    rejected_annotations: List[Dict[str, Any]] = Field(default_factory=list, description="Rejected annotations")
    rejected_count: int = Field(..., description="Number of rejected annotations")
    approval_rate: float = Field(..., description="Percentage of approved annotations")
    total_duration_seconds: float = Field(..., description="Total processing time (all 3 passes)")
    total_cost_estimate: float = Field(..., description="Total estimated cost")
    approved_step_ids: List[int] = Field(default_factory=list, description="Step IDs that passed filtering")
    approved_overlay_indices: List[int] = Field(default_factory=list, description="Indices of predictive overlays that passed filtering")
    confidence_threshold: float = Field(0.7, description="Confidence threshold that was applied")


class IterativeRefinementOrchestrator:
    """
    Orchestrates 3-pass VLM analysis with self-critique.

    This class manages the complete iterative refinement pipeline:
    1. Pass 1: Discovery - Zero-template task understanding
    2. Pass 2: Self-Critique - Review and refine Pass 1 output
    3. Pass 3: Predictive - Add look-ahead analysis and adaptive difficulty
    4. Confidence Filter - Approve/reject based on threshold

    Attributes:
        gemini_client: Initialized GeminiClient instance
        work_dir: Directory to save checkpoints
        pass1_output: Output from Pass 1 (after completion)
        pass2_output: Output from Pass 2 (after completion)
        pass3_output: Output from Pass 3 (after completion)

    Example:
        >>> client = GeminiClient()
        >>> orchestrator = IterativeRefinementOrchestrator(client, work_dir=Path("work"))
        >>> result = await orchestrator.analyze_video("video.mp4")
        >>> print(f"Approved: {len(result.annotations)}, Rejected: {result.rejected_count}")
    """

    def __init__(self, gemini_client: Any, work_dir: Optional[Path] = None, cache_enabled: bool = True):
        """
        Initialize orchestrator.

        Args:
            gemini_client: Initialized GeminiClient instance
            work_dir: Directory for checkpoints (default: current directory)
            cache_enabled: Whether to use caching (default: True)
        """
        self.client = gemini_client
        self.work_dir = work_dir or Path(".")
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.cache_enabled = cache_enabled

        # Initialize caches for each pass
        from ..utils.gemini_cache import GeminiCache
        self.pass1_cache = GeminiCache(cache_dir="work/cache", cache_type="pass1_discovery", enabled=cache_enabled)
        self.pass2_cache = GeminiCache(cache_dir="work/cache", cache_type="pass2_critique", enabled=cache_enabled)

        # Load prompt templates
        prompts_dir = Path(__file__).parent.parent / "prompts"
        self.pass1_prompt_template = self._load_prompt(prompts_dir / "discovery.txt")
        self.pass2_prompt_template = self._load_prompt(prompts_dir / "critique.txt")
        self.pass3_prompt_template = self._load_prompt(prompts_dir / "predictive.txt")

        # Storage for pass outputs
        self.pass1_output: Optional[DraftAnnotations] = None
        self.pass2_output: Optional[RefinedAnnotations] = None
        self.pass3_output: Optional[FinalAnnotations] = None

        logger.info("IterativeRefinementOrchestrator initialized")
        logger.info(f"  Work directory: {self.work_dir}")
        logger.info(f"  Cache: {'ENABLED' if cache_enabled else 'DISABLED'}")
        logger.info(f"  Prompts loaded: discovery ({len(self.pass1_prompt_template)} chars), "
                   f"critique ({len(self.pass2_prompt_template)} chars), "
                   f"predictive ({len(self.pass3_prompt_template)} chars)")

    def _load_prompt(self, prompt_path: Path) -> str:
        """Load prompt template from file."""
        if not prompt_path.exists():
            raise FileNotFoundError(f"Prompt template not found: {prompt_path}")

        with open(prompt_path, 'r') as f:
            prompt = f.read()

        logger.debug(f"Loaded prompt: {prompt_path.name} ({len(prompt)} characters)")
        return prompt

    def _save_checkpoint(self, filename: str, data: Any):
        """Save checkpoint to work directory."""
        checkpoint_path = self.work_dir / filename

        # Convert Pydantic models to dict if needed (Pydantic v2 compatible)
        if hasattr(data, 'model_dump'):
            # Pydantic v2
            data_dict = data.model_dump()
        elif hasattr(data, 'dict'):
            # Pydantic v1 (fallback)
            data_dict = data.dict()
        else:
            data_dict = data

        with open(checkpoint_path, 'w') as f:
            json.dump(data_dict, f, indent=2)

        logger.debug(f"Checkpoint saved: {checkpoint_path}")

    def _sample_frames(self, video_path: Path, fps: float) -> tuple:
        """
        Sample frames from video at specified fps.

        Args:
            video_path: Path to video file
            fps: Frames per second to sample

        Returns:
            tuple: (frames, frame_indices)
        """
        from ..utils.video_io import VideoReader

        logger.info(f"Sampling frames at {fps} fps from {video_path}")

        reader = VideoReader(str(video_path))
        sample_interval = max(1, int(reader.fps / fps))

        frames = []
        frame_indices = []

        for i, frame in enumerate(reader):
            if i % sample_interval == 0:
                frames.append(frame)
                frame_indices.append(i)

        reader.close()

        logger.success(f"Sampled {len(frames)} frames (interval: {sample_interval})")
        return frames, frame_indices

    async def analyze_video(self, video_path: Path, user_intent: Optional[str] = None) -> ApprovedAnnotations:
        """
        Execute 3-pass iterative refinement pipeline.

        Args:
            video_path: Path to video file
            user_intent: Optional user goal/intent to tailor analysis

        Returns:
            ApprovedAnnotations: Final approved annotations with metrics

        Raises:
            RuntimeError: If any pass fails
        """
        logger.info("=" * 70)
        logger.info("Starting 3-Pass Iterative Refinement Pipeline")
        if user_intent:
            logger.info(f"🎯 Goal-Aware Mode: \"{user_intent}\"")
        logger.info("=" * 70)

        start_time = time.time()

        # Pass 1: Discovery
        logger.info("\n[PASS 1] DISCOVERY - Zero-template task understanding")
        logger.info("-" * 70)
        draft = await self._pass1_discovery(video_path, user_intent=user_intent)
        self.pass1_output = draft

        # Pass 2: Self-Critique
        logger.info("\n[PASS 2] SELF-CRITIQUE - Review and refinement")
        logger.info("-" * 70)
        refined = await self._pass2_critique(video_path, draft, user_intent=user_intent)
        self.pass2_output = refined

        # Pass 3: Predictive
        logger.info("\n[PASS 3] PREDICTIVE - Look-ahead analysis")
        logger.info("-" * 70)
        final = await self._pass3_predictive(video_path, refined, user_intent=user_intent)
        self.pass3_output = final

        # Confidence Filtering
        logger.info("\n[FILTER] CONFIDENCE FILTERING")
        logger.info("-" * 70)
        approved = self._filter_by_confidence(final, threshold=0.7)

        total_duration = time.time() - start_time
        total_cost = draft.cost_estimate + refined.cost_estimate + final.cost_estimate

        # Add totals to approved annotations
        approved.total_duration_seconds = total_duration
        approved.total_cost_estimate = total_cost

        # Save final results
        self._save_checkpoint("approved_annotations.json", approved)

        logger.info("\n" + "=" * 70)
        logger.success("3-Pass Pipeline Complete")
        logger.info(f"  Total time: {total_duration:.1f}s")
        logger.info(f"  Total cost: ${total_cost:.3f}")
        logger.info(f"  Approval rate: {approved.approval_rate:.1%}")
        logger.info(f"  Approved: {len(approved.annotations)}, Rejected: {approved.rejected_count}")
        logger.info("=" * 70)

        return approved

    async def _pass1_discovery(self, video_path: Path, user_intent: Optional[str] = None) -> DraftAnnotations:
        """
        Pass 1: Initial video understanding without templates.

        Args:
            video_path: Path to video file
            user_intent: Optional user goal/intent to tailor analysis

        Returns:
            DraftAnnotations: Draft task structure
        """
        from ..utils.gemini_cache import compute_video_hash, compute_prompt_hash, compute_cache_key

        # Compute cache key (include user_intent in cache key if provided)
        video_hash = compute_video_hash(str(video_path))
        prompt_hash = compute_prompt_hash(self.pass1_prompt_template + (user_intent or ""))
        model_name = getattr(self.client, 'model_name', 'gemini-2.0-flash')

        cache_key = compute_cache_key(
            video_hash=video_hash,
            identifier="pass1" + ("_intent" if user_intent else ""),
            prompt_hash=prompt_hash,
            model_name=model_name,
            temperature=0.7
        )

        # Check cache
        cached_data = self.pass1_cache.get(cache_key)
        if cached_data:
            logger.info("✓ Cache HIT for Pass 1 - using cached discovery result")
            draft = DraftAnnotations(**cached_data)
            logger.success(f"Pass 1 loaded from cache (cost: ${draft.cost_estimate:.3f})")
            logger.info(f"  Task: {draft.task_structure.task.get('name', 'Unknown')}")
            logger.info(f"  Steps: {len(draft.task_structure.steps)}")
            logger.info(f"  Confidence: {draft.task_structure.overall_confidence:.2f}")
            return draft

        # Cache miss - run discovery
        logger.info("✗ Cache MISS for Pass 1 - running discovery...")
        start_time = time.time()

        # Sample frames at 5fps
        frames, frame_indices = self._sample_frames(video_path, fps=5.0)

        logger.info(f"Analyzing {len(frames)} frames with Gemini 2.5 thinking mode")

        # Use task discovery module with user_intent
        task_structure = discover_task_structure(frames, frame_indices, self.client, user_intent=user_intent)

        duration = time.time() - start_time

        # Estimate cost (rough: $0.20 for 5fps, 5-min video)
        cost_estimate = (len(frames) / 1500) * 0.20

        draft = DraftAnnotations(
            task_structure=task_structure,
            pass_duration_seconds=duration,
            cost_estimate=cost_estimate,
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S")
        )

        # Save checkpoint
        self._save_checkpoint("pass1_draft.json", draft)

        # Store in cache
        self.pass1_cache.set(cache_key, draft.model_dump())

        logger.success(f"Pass 1 complete in {duration:.1f}s (cost: ${cost_estimate:.3f})")
        logger.info(f"  Task: {task_structure.task.get('name', 'Unknown')}")
        logger.info(f"  Steps: {len(task_structure.steps)}")
        logger.info(f"  Confidence: {task_structure.overall_confidence:.2f}")

        return draft

    async def _pass2_critique(
        self,
        video_path: Path,
        draft: DraftAnnotations,
        user_intent: Optional[str] = None
    ) -> RefinedAnnotations:
        """
        Pass 2: Self-critique and refinement.

        Args:
            video_path: Path to video file
            draft: Draft annotations from Pass 1
            user_intent: Optional user goal/intent to tailor analysis

        Returns:
            RefinedAnnotations: Refined task structure with improvements
        """
        from ..utils.gemini_cache import compute_video_hash, compute_prompt_hash, compute_cache_key
        import hashlib

        # Compute cache key (includes draft output hash)
        video_hash = compute_video_hash(str(video_path))
        prompt_hash = compute_prompt_hash(self.pass2_prompt_template)

        # Include draft hash in cache key (critique depends on draft)
        draft_dict = draft.task_structure.model_dump() if hasattr(draft.task_structure, 'model_dump') else draft.task_structure.dict()
        draft_json = json.dumps(draft_dict, indent=2)
        draft_hash = hashlib.sha256(draft_json.encode()).hexdigest()[:12]

        model_name = getattr(self.client, 'model_name', 'gemini-2.0-flash')

        cache_key = compute_cache_key(
            video_hash=video_hash,
            identifier=f"pass2_draft{draft_hash}",
            prompt_hash=prompt_hash,
            model_name=model_name,
            temperature=0.3
        )

        # Check cache
        cached_data = self.pass2_cache.get(cache_key)
        if cached_data:
            logger.info("✓ Cache HIT for Pass 2 - using cached critique result")
            refined = RefinedAnnotations(**cached_data)
            logger.success(f"Pass 2 loaded from cache (cost: ${refined.cost_estimate:.3f})")
            logger.info(f"  Improvements: {len(refined.improvements)}")
            logger.info(f"  Confidence adjustments: {len(refined.confidence_adjustments)}")
            return refined

        # Cache miss - run critique
        logger.info("✗ Cache MISS for Pass 2 - running critique...")
        start_time = time.time()

        # Sample same frames for consistency
        frames, frame_indices = self._sample_frames(video_path, fps=5.0)

        # Build user_goal_section if intent provided
        user_goal_section = ""
        if user_intent:
            user_goal_section = f"""
User's stated intent: "{user_intent}"

When reviewing, ensure the analysis serves this specific goal.
"""

        # Build critique prompt with draft
        prompt = self.pass2_prompt_template.format(
            draft_json=draft_json,
            user_goal_section=user_goal_section
        )

        logger.info(f"Reviewing Pass 1 output with self-critique...")
        logger.debug(f"Critique prompt: {len(prompt)} characters")

        # Call Gemini with lower temperature for critical review
        response = self.client.analyze_multimodal(
            frames=frames,
            prompt=prompt,
            temperature=0.3
        )

        # Parse response (should include revised_structure, improvements, confidence_adjustments)
        draft_fallback = draft.task_structure.model_dump() if hasattr(draft.task_structure, 'model_dump') else draft.task_structure.dict()
        revised_structure = TaskStructure(**response.get('revised_structure', draft_fallback))
        improvements = [PassImprovement(**imp) for imp in response.get('improvements', [])]
        confidence_adjustments = response.get('confidence_adjustments', {})

        duration = time.time() - start_time
        cost_estimate = (len(frames) / 1500) * 0.15

        refined = RefinedAnnotations(
            revised_structure=revised_structure,
            improvements=improvements,
            confidence_adjustments=confidence_adjustments,
            pass_duration_seconds=duration,
            cost_estimate=cost_estimate,
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S")
        )

        # Save checkpoints
        self._save_checkpoint("pass2_refined.json", refined)

        # Compare passes
        improvements_summary = self._compare_passes(draft.task_structure, revised_structure)
        self._save_checkpoint("pass2_improvements.json", improvements_summary)

        # Store in cache
        self.pass2_cache.set(cache_key, refined.model_dump())

        logger.success(f"Pass 2 complete in {duration:.1f}s (cost: ${cost_estimate:.3f})")
        logger.info(f"  Improvements: {len(improvements)}")
        logger.info(f"  Confidence adjustments: {len(confidence_adjustments)}")

        return refined

    async def _pass3_predictive(
        self,
        video_path: Path,
        refined: RefinedAnnotations,
        user_intent: Optional[str] = None
    ) -> FinalAnnotations:
        """
        Pass 3: Add predictive intelligence and adaptive difficulty.

        This pass now includes temporal reasoning analysis to understand
        motion patterns, predict future actions, and generate pre-emptive warnings.

        Args:
            video_path: Path to video file
            refined: Refined annotations from Pass 2
            user_intent: Optional user goal/intent to tailor analysis

        Returns:
            FinalAnnotations: Final annotations with predictive overlays
        """
        start_time = time.time()

        # TEMPORAL REASONING: Analyze video with sliding windows
        logger.info("Running temporal reasoning analysis...")
        from ..intelligence.temporal_reasoning import analyze_video_temporal_sequence

        try:
            temporal_sequence = analyze_video_temporal_sequence(
                video_path=video_path,
                gemini_client=self.client,
                window_size=10,
                overlap=5,
                sampling_fps=10.0,
                cache_enabled=self.cache_enabled
            )

            # Extract motion context summary
            motion_context = self._summarize_temporal_sequence(temporal_sequence)
            logger.success(f"Temporal analysis complete: {len(temporal_sequence.analyses)} windows analyzed")

            # Save temporal analysis checkpoint
            self._save_checkpoint("pass3_temporal_analysis.json", temporal_sequence)

        except Exception as e:
            logger.warning(f"Temporal analysis failed: {e}, continuing without motion context")
            motion_context = {"error": str(e), "status": "temporal_analysis_unavailable"}

        # Dense sampling for prediction (10fps) - reuse frames if needed
        frames, frame_indices = self._sample_frames(video_path, fps=10.0)

        # Build user_goal_section if intent provided
        user_goal_section = ""
        if user_intent:
            user_goal_section = f"""
User's stated intent: "{user_intent}"

Apply TASK 7: ALIGN WITH USER GOAL framework to all overlays and annotations.
Prioritize elements that directly support their specific outcome.
"""

        # Build predictive prompt with motion context
        motion_context_str = json.dumps(motion_context, indent=2)
        refined_dict = refined.revised_structure.model_dump() if hasattr(refined.revised_structure, 'model_dump') else refined.revised_structure.dict()
        prompt = self.pass3_prompt_template.format(
            refined_json=json.dumps(refined_dict, indent=2),
            motion_context=motion_context_str,
            user_goal_section=user_goal_section
        )

        logger.info(f"Analyzing {len(frames)} frames for predictive intelligence...")
        logger.debug(f"Predictive prompt: {len(prompt)} characters")
        logger.debug(f"Motion context included: {len(motion_context_str)} characters")

        # Call Gemini for final pass
        response = self.client.analyze_multimodal(
            frames=frames,
            prompt=prompt,
            temperature=0.4
        )

        # Parse response
        refined_fallback = refined.revised_structure.model_dump() if hasattr(refined.revised_structure, 'model_dump') else refined.revised_structure.dict()
        final_structure = TaskStructure(**response.get('final_structure', refined_fallback))
        predictive_overlays = [PredictiveOverlay(**po) for po in response.get('predictive_overlays', [])]

        # ADAPTIVE DIFFICULTY: Detect skill level and adjust annotation density
        logger.info("Detecting video difficulty level for adaptive annotation...")
        from ..intelligence.adaptive_difficulty import detect_difficulty_level

        try:
            # Get video duration from frame count
            import cv2
            cap = cv2.VideoCapture(str(video_path))
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            video_duration_seconds = frame_count / fps if fps > 0 else 0
            cap.release()

            # Detect difficulty profile
            difficulty_profile = detect_difficulty_level(final_structure, video_duration_seconds)

            # Convert to AdaptiveStrategy format
            adaptive_strategy = AdaptiveStrategy(
                detected_skill_level=difficulty_profile.overall_level,
                annotation_density=difficulty_profile.annotation_strategy.density,
                arrows_per_step=difficulty_profile.annotation_strategy.arrows_per_step,
                callouts_per_minute=difficulty_profile.annotation_strategy.callouts_per_minute,
                show_all_safety_warnings=(difficulty_profile.annotation_strategy.safety_warnings == "all"),
                show_technique_highlights=difficulty_profile.annotation_strategy.show_technique_highlights,
                label_style=difficulty_profile.annotation_strategy.label_verbosity
            )

            logger.success(f"Difficulty detected: {difficulty_profile.overall_level} (score: {difficulty_profile.overall_difficulty_score:.2f}/5.0, confidence: {difficulty_profile.confidence:.2f})")
            logger.info(f"  Annotation strategy: {difficulty_profile.annotation_strategy.density} density")
            logger.info(f"  Reasoning: {difficulty_profile.reasoning}")

        except Exception as e:
            logger.warning(f"Difficulty detection failed: {e}, using default strategy")
            adaptive_strategy = AdaptiveStrategy(
                detected_skill_level='intermediate',
                annotation_density='medium',
                arrows_per_step=1.5,
                callouts_per_minute=2.5,
                show_all_safety_warnings=False,
                show_technique_highlights=True,
                label_style='moderate'
            )

        duration = time.time() - start_time
        cost_estimate = (len(frames) / 3000) * 0.20

        final = FinalAnnotations(
            final_structure=final_structure,
            predictive_overlays=predictive_overlays,
            adaptive_strategy=adaptive_strategy,
            pass_duration_seconds=duration,
            cost_estimate=cost_estimate,
            timestamp=time.strftime("%Y-%m-%dT%H:%M:%S")
        )

        # Add confidence scores
        final = self._add_confidence_scores(final)

        # Save checkpoint
        self._save_checkpoint("pass3_final.json", final)

        logger.success(f"Pass 3 complete in {duration:.1f}s (cost: ${cost_estimate:.3f})")
        logger.info(f"  Predictive overlays: {len(predictive_overlays)}")
        logger.info(f"  Skill level: {adaptive_strategy.detected_skill_level}")
        logger.info(f"  Annotation density: {adaptive_strategy.annotation_density}")

        return final

    def _summarize_temporal_sequence(self, sequence: Any) -> Dict[str, Any]:
        """
        Summarize temporal sequence analysis for prompt inclusion.
        Enhanced to provide rich context for technique coaching.

        Args:
            sequence: TemporalSequence with all window analyses

        Returns:
            dict: Enriched motion context summary with technique coaching data
        """
        warnings_by_frame = {}
        high_risk_windows = []
        skill_progression = []
        motion_examples = []
        causality_chains = []

        for idx, analysis in enumerate(sequence.analyses):
            # Collect warnings
            if analysis.prediction.warning_needed:
                frame = analysis.prediction.warning_timing_frame
                if frame:
                    warnings_by_frame[frame] = {
                        "type": analysis.prediction.warning_type,
                        "action": analysis.prediction.next_action,
                        "severity": analysis.risk_assessment.severity
                    }

            # Track high-risk windows
            if analysis.risk_assessment.severity in ['high', 'critical']:
                high_risk_windows.append({
                    "window_id": analysis.window_id,
                    "frames": analysis.frame_range,
                    "hazards": analysis.risk_assessment.hazards,
                    "severity": analysis.risk_assessment.severity
                })

            # Track skill progression
            skill_progression.append({
                "window_id": analysis.window_id,
                "skill_level": analysis.skill_level,
                "motion_intensity": analysis.motion_intensity
            })

            # NEW: Collect example motion sequences (first, middle, last, plus any high-skill or high-intensity)
            if idx == 0 or idx == len(sequence.analyses) // 2 or idx == len(sequence.analyses) - 1 or \
               analysis.skill_level >= 4 or analysis.motion_intensity > 0.7:
                motion_examples.append({
                    "window_id": analysis.window_id,
                    "frames": analysis.frame_range,
                    "current_action": analysis.current_action.description if hasattr(analysis, 'current_action') else "N/A",
                    "objects_in_motion": analysis.current_action.objects_in_motion if hasattr(analysis, 'current_action') and hasattr(analysis.current_action, 'objects_in_motion') else [],
                    "intent": analysis.current_action.intent if hasattr(analysis, 'current_action') and hasattr(analysis.current_action, 'intent') else "N/A",
                    "predicted_next": analysis.prediction.next_action if hasattr(analysis, 'prediction') else "N/A",
                    "skill_level": analysis.skill_level,
                    "motion_intensity": analysis.motion_intensity,
                    "note": "start" if idx == 0 else "middle" if idx == len(sequence.analyses) // 2 else "end" if idx == len(sequence.analyses) - 1 else "high_complexity"
                })

            # NEW: Capture causality chains (prior → current → predicted)
            if hasattr(analysis, 'causality') and analysis.causality:
                causality_chains.append({
                    "window_id": analysis.window_id,
                    "frames": analysis.frame_range,
                    "prior_action": analysis.causality.prior_action if hasattr(analysis.causality, 'prior_action') else "N/A",
                    "current_action": analysis.current_action.description if hasattr(analysis, 'current_action') else "N/A",
                    "predicted_next": analysis.prediction.next_action if hasattr(analysis, 'prediction') else "N/A",
                    "reason": analysis.causality.reason if hasattr(analysis.causality, 'reason') else "N/A"
                })

        summary = {
            "total_windows_analyzed": len(sequence.analyses),
            "overall_difficulty": sequence.overall_difficulty,
            "warnings_needed": len(warnings_by_frame),
            "high_risk_windows": len(high_risk_windows),
            "warning_frames": list(warnings_by_frame.keys()),
            "detailed_warnings": warnings_by_frame,
            "high_risk_details": high_risk_windows[:5],  # Top 5 riskiest
            "skill_progression_summary": {
                "min_skill": min(s["skill_level"] for s in skill_progression),
                "max_skill": max(s["skill_level"] for s in skill_progression),
                "avg_skill": sum(s["skill_level"] for s in skill_progression) / len(skill_progression),
                "avg_motion_intensity": sum(s["motion_intensity"] for s in skill_progression) / len(skill_progression)
            },
            # NEW: Example motion sequences showing actual actions and objects
            "motion_sequence_examples": motion_examples[:5],  # Top 5 most interesting windows
            # NEW: Causality chains showing intent → action → outcome flow
            "causality_examples": causality_chains[:3],  # Top 3 causal chains
            # NEW: Motion pattern insights for technique coaching
            "technique_coaching_context": {
                "rushed_windows": [w for w in skill_progression if w["motion_intensity"] > 0.7],
                "low_skill_windows": [w for w in skill_progression if w["skill_level"] <= 2],
                "coaching_opportunities": f"Detected {len([w for w in skill_progression if w['motion_intensity'] > 0.7])} rushed movements and {len([w for w in skill_progression if w['skill_level'] <= 2])} low-skill segments - provide detailed technique guidance for these areas",
                "motion_intensity_range": f"{min(s['motion_intensity'] for s in skill_progression):.2f} to {max(s['motion_intensity'] for s in skill_progression):.2f}",
                "skill_level_range": f"{min(s['skill_level'] for s in skill_progression)} to {max(s['skill_level'] for s in skill_progression)}"
            }
        }

        logger.debug(f"Motion context summary: {len(warnings_by_frame)} warnings, "
                    f"{len(high_risk_windows)} high-risk windows, "
                    f"{len(motion_examples)} motion examples, "
                    f"{len(causality_chains)} causality chains")

        return summary

    def _compare_passes(
        self,
        draft_structure: TaskStructure,
        refined_structure: TaskStructure
    ) -> Dict[str, Any]:
        """
        Compare Pass 1 and Pass 2 to track improvements.

        Args:
            draft_structure: Task structure from Pass 1
            refined_structure: Task structure from Pass 2

        Returns:
            dict: Summary of improvements
        """
        improvements = {
            "step_count_changed": len(draft_structure.steps) != len(refined_structure.steps),
            "step_count_before": len(draft_structure.steps),
            "step_count_after": len(refined_structure.steps),
            "confidence_changed": draft_structure.overall_confidence != refined_structure.overall_confidence,
            "confidence_before": draft_structure.overall_confidence,
            "confidence_after": refined_structure.overall_confidence,
            "objects_count_before": len(draft_structure.objects),
            "objects_count_after": len(refined_structure.objects),
            "annotations_count_before": len(draft_structure.recommended_annotations),
            "annotations_count_after": len(refined_structure.recommended_annotations)
        }

        logger.debug(f"Pass comparison: {improvements}")
        return improvements

    def _add_confidence_scores(self, final: FinalAnnotations) -> FinalAnnotations:
        """
        Add confidence scores to final annotations.

        Args:
            final: Final annotations from Pass 3

        Returns:
            FinalAnnotations: Updated with confidence scores

        Note:
            This is a placeholder. Real implementation would use multi-factor
            confidence scoring (VLM + YOLO detection + temporal consistency).
        """
        # Placeholder: confidence already in task_structure.steps
        logger.debug("Confidence scores already present in task structure")
        return final

    def _filter_by_confidence(
        self,
        final: FinalAnnotations,
        threshold: float = 0.7
    ) -> ApprovedAnnotations:
        """
        Filter annotations by confidence threshold.

        Args:
            final: Final annotations from Pass 3
            threshold: Minimum confidence (0.0-1.0)

        Returns:
            ApprovedAnnotations: Approved and rejected splits
        """
        logger.info(f"Filtering annotations with threshold: {threshold}")

        approved = []
        rejected = []
        approved_step_ids: List[int] = []
        approved_overlay_indices: List[int] = []

        # Filter steps by confidence
        for step in final.final_structure.steps:
            step_dict = step.model_dump() if hasattr(step, 'model_dump') else step.dict()
            if step.confidence >= threshold:
                approved.append(step_dict)
                approved_step_ids.append(step.step_id)
            else:
                rejected.append({
                    "annotation": step_dict,
                    "reason": "low_confidence",
                    "confidence": step.confidence,
                    "threshold": threshold
                })

        # Filter predictive overlays by confidence
        for idx, overlay in enumerate(final.predictive_overlays):
            overlay_dict = overlay.model_dump() if hasattr(overlay, 'model_dump') else overlay.dict()
            if overlay.confidence >= threshold:
                approved.append(overlay_dict)
                approved_overlay_indices.append(idx)
            else:
                rejected.append({
                    "annotation": overlay_dict,
                    "reason": "low_confidence",
                    "confidence": overlay.confidence,
                    "threshold": threshold
                })

        total_annotations = len(final.final_structure.steps) + len(final.predictive_overlays)
        approval_rate = len(approved) / total_annotations if total_annotations > 0 else 0.0

        logger.info(f"Approved: {len(approved)}, Rejected: {len(rejected)}")
        logger.info(f"Approval rate: {approval_rate:.1%}")

        # Save rejected for human review
        if rejected:
            self._save_checkpoint("rejected_annotations.json", rejected)
            logger.warning(f"⚠ {len(rejected)} annotations rejected - saved for human review")

        return ApprovedAnnotations(
            annotations=approved,
            rejected_annotations=rejected,
            rejected_count=len(rejected),
            approval_rate=approval_rate,
            total_duration_seconds=0.0,  # Will be updated by caller
            total_cost_estimate=0.0,  # Will be updated by caller
            approved_step_ids=approved_step_ids,
            approved_overlay_indices=approved_overlay_indices,
            confidence_threshold=threshold
        )


if __name__ == "__main__":
    """
    Validation: Test orchestrator with synthetic data.
    """
    import sys
    import asyncio
    from ..utils.log_config import setup_logging
    from .gemini_client import GeminiClient

    # Setup logging
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Iterative Refinement Orchestrator Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Check imports
        total_tests += 1
        logger.info("\n[Test 1] Checking imports and model definitions...")

        try:
            # Verify Pydantic models
            test_improvement = PassImprovement(
                category="accuracy",
                description="Test improvement",
                before_value=0.5,
                after_value=0.8
            )

            logger.success("✓ Data models validated")
        except Exception as e:
            all_validation_failures.append(f"Test 1: Model validation failed: {e}")

        # Test 2: Check for prompts
        total_tests += 1
        logger.info("\n[Test 2] Checking for prompt templates...")

        prompts_dir = Path(__file__).parent.parent / "prompts"
        required_prompts = ["discovery.txt", "critique.txt", "predictive.txt"]

        for prompt_file in required_prompts:
            prompt_path = prompts_dir / prompt_file
            if not prompt_path.exists():
                all_validation_failures.append(f"Test 2: Missing prompt: {prompt_file}")
            else:
                logger.info(f"  ✓ Found: {prompt_file}")

        if not any(f"Test 2" in failure for failure in all_validation_failures):
            logger.success("✓ All prompt templates found")

        # Test 3: Initialize orchestrator (requires API key)
        total_tests += 1
        logger.info("\n[Test 3] Testing orchestrator initialization...")

        import os
        api_key = os.getenv("GEMINI_API_KEY")

        if not api_key:
            logger.warning("⚠ GEMINI_API_KEY not set - skipping orchestrator init")
        else:
            try:
                client = GeminiClient(api_key=api_key)
                orchestrator = IterativeRefinementOrchestrator(
                    gemini_client=client,
                    work_dir=Path("test_work")
                )

                logger.success("✓ Orchestrator initialized")
                logger.info(f"  Prompts loaded: {len(orchestrator.pass1_prompt_template)} chars (discovery)")

                # Cleanup test work dir
                import shutil
                if Path("test_work").exists():
                    shutil.rmtree("test_work")

            except Exception as e:
                all_validation_failures.append(f"Test 3: Orchestrator init failed: {e}")

        # Test 4: Verify method signatures
        total_tests += 1
        logger.info("\n[Test 4] Verifying method signatures...")

        try:
            import inspect

            # Check analyze_video signature
            sig = inspect.signature(IterativeRefinementOrchestrator.analyze_video)
            params = list(sig.parameters.keys())

            if 'self' not in params or 'video_path' not in params:
                all_validation_failures.append("Test 4: analyze_video missing required parameters")
            else:
                logger.success("✓ analyze_video signature correct")

            # Check pass methods exist
            methods = ['_pass1_discovery', '_pass2_critique', '_pass3_predictive', '_filter_by_confidence']
            for method_name in methods:
                if not hasattr(IterativeRefinementOrchestrator, method_name):
                    all_validation_failures.append(f"Test 4: Missing method: {method_name}")

            if not any("Test 4" in f for f in all_validation_failures):
                logger.success("✓ All required methods present")

        except Exception as e:
            all_validation_failures.append(f"Test 4: Method verification failed: {e}")

        # Note: Live 3-pass test skipped to avoid API costs
        logger.info("\n" + "=" * 70)
        logger.info("NOTE: Live 3-pass test skipped to avoid API costs")
        logger.info("To test full pipeline:")
        logger.info("  export GEMINI_API_KEY='your_key'")
        logger.info("  python -m video_annotator.models.gemini_iterative")
        logger.info("  # Or use the CLI with --use-nextgen flag (once integrated)")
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
        logger.success("Iterative refinement orchestrator is validated and ready for integration")
        logger.info("=" * 70)
        sys.exit(0)
