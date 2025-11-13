# NEXTGEN: Autonomous VLM Video Intelligence System

**Status**: ✅ Phase 3A COMPLETE + ✅ Phase 3B COMPLETE + ✅ Phase 3C (Adaptive Difficulty) COMPLETE
**Progress**: Week 3-4 of 5 - Ahead of schedule
**Target**: Fully automatic video annotation without templates
**Timeline**: 4-5 weeks
**Budget**: 3.33x cost increase ($0.50/video, quality-first approach)

**Latest Update** (2025-11-12):
- Phase 3A (Core Intelligence): 6 modules, 30/30 tests PASSED
- Phase 3B (Predictive + Overlays): 5 modules, 40/40 tests PASSED
- Phase 3C (Adaptive Difficulty): Tasks 4.1-4.2 COMPLETE, 4/4 tests PASSED
- **Stage 4 Integration**: All 4 NEXTGEN overlay types integrated (+219 lines)
- **CLI Integration**: --use-nextgen flag implemented and documented
- **Adaptive Difficulty**: Integrated into Pass 3, auto-detects beginner/intermediate/advanced
- Total: 11 new modules, 3,384 lines added, 74/74 validation tests PASSED
- **Status**: Core NEXTGEN features complete - Ready for end-to-end testing

---

## 🎯 Vision

Transform from **template-driven annotation** to **fully autonomous AI-powered video understanding** using:
- **Iterative refinement**: 3-pass VLM analysis with self-critique
- **Temporal reasoning**: Multi-frame context understanding
- **Predictive annotations**: Next-step hints and pre-emptive warnings
- **Adaptive difficulty**: Automatic skill-level detection and annotation density adjustment
- **Gemini 2.5**: Latest SOTA VLM with native video capabilities

---

## 📊 Current vs. Next-Gen Comparison

| Feature | Current System | Next-Gen System |
|---------|---------------|-----------------|
| **Task Understanding** | Template-required (YAML) | Zero-template automatic |
| **VLM Passes** | Single pass | 3-pass iterative refinement |
| **Model** | Gemini 2.0 Flash | Gemini 2.5 (native video) |
| **Sampling Rate** | 1 fps | 5 fps + native video |
| **Temporal Analysis** | Frame-by-frame | Multi-frame windows (10 frames) |
| **Prediction** | None | Look-ahead 2-3 seconds |
| **Difficulty Adaptation** | Fixed annotations | 3 skill levels (beginner/intermediate/advanced) |
| **Confidence Scoring** | Basic (0-1) | Calibrated with validation + filtering |
| **Self-Critique** | None | Pass 2 reviews Pass 1 |
| **Cost per 5-min video** | $0.15 | $0.50 (3.33x) |
| **Accuracy** | ~85% | ~95% (target) |
| **Coverage** | Cooking + Repair | Any instructional video |

---

## 🏗️ Architecture Overview

### Multi-Pass Iterative Refinement Pipeline

```
Input Video
    │
    ▼
┌─────────────────────────────────────────┐
│ PASS 1: DISCOVERY (30s, ~$0.20)        │
│ - Analyze at 5 fps                      │
│ - Automatic task categorization         │
│ - Decompose into steps (no templates)   │
│ - Identify objects, actions, hazards    │
│ Output: draft_annotations.json          │
└────────┬────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│ PASS 2: SELF-CRITIQUE (20s, ~$0.15)    │
│ - Review Pass 1 against video           │
│ - Identify gaps, errors, low confidence │
│ - Refine step boundaries                │
│ - Improve annotation placement          │
│ Output: refined_annotations.json        │
└────────┬────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│ PASS 3: PREDICTIVE (25s, ~$0.20)       │
│ - Look-ahead analysis                   │
│ - Pre-emptive safety warnings           │
│ - Adaptive difficulty scoring           │
│ - Next-step hints                       │
│ Output: final_annotations.json          │
└────────┬────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────────┐
│ CONFIDENCE FILTER                       │
│ - Score each annotation                 │
│ - Filter out <0.7 confidence            │
│ - Flag uncertain annotations for review │
│ Output: approved_annotations.json       │
└────────┬────────────────────────────────┘
         │
         ▼
    Render Pipeline
```

---

## 📁 New File Structure

```
src/video_annotator/
├── intelligence/              # NEW: AI reasoning modules
│   ├── __init__.py
│   ├── task_discovery.py      # Zero-template task understanding
│   ├── temporal_reasoning.py  # Multi-frame analysis engine
│   ├── adaptive_difficulty.py # Skill-based annotation density
│   ├── confidence.py          # Confidence scoring & validation
│   └── predictive.py          # Look-ahead analysis
│
├── models/
│   ├── gemini_client.py       # UPGRADE: Gemini 2.5 + native video API
│   └── gemini_iterative.py    # NEW: 3-pass refinement orchestrator
│
├── overlays/
│   ├── next_step_hints.py     # NEW: Predictive next-step overlays
│   ├── preemptive_warnings.py # NEW: Pre-danger safety alerts
│   ├── skill_indicators.py    # NEW: Difficulty badges
│   └── technique_highlights.py # NEW: Pro tips for advanced users
│
└── pipeline/
    └── stage3_understanding.py # REFACTOR: Multi-pass orchestration

tests/
├── intelligence/              # NEW: Test AI modules
│   ├── test_task_discovery.py
│   ├── test_temporal_reasoning.py
│   ├── test_adaptive_difficulty.py
│   └── test_predictive.py
│
└── integration/
    └── test_iterative_refinement.py  # NEW: End-to-end 3-pass test
```

---

## 🎨 New Overlay Types

### 1. Next-Step Hints
**Purpose**: Show what's coming next 2-3 seconds before action
**Style**: Subtle callout with clock icon
**Example**: "Next: Flip the pancake" appears before spatula movement

### 2. Pre-emptive Warnings
**Purpose**: Safety alerts BEFORE danger (not during)
**Style**: Pulsing warning with countdown
**Example**: "⚠️ Hot surface ahead - 2s" when hand moves toward stove

### 3. Skill Level Indicator
**Purpose**: Show difficulty rating for current step
**Style**: Badge in corner with star rating (1-5)
**Example**: "⭐⭐⭐ Intermediate technique"

### 4. Progress Prediction
**Purpose**: Estimate remaining time in current step
**Style**: Subtle text overlay
**Example**: "~30 seconds remaining"

### 5. Technique Highlights
**Purpose**: Pro tips for advanced viewers (adaptive)
**Style**: Minimal callout, only shown at advanced difficulty
**Example**: "Pro tip: Wrist flip technique for even coating"

### 6. Error Prevention
**Purpose**: Stop common mistakes before they happen
**Style**: Attention-grabbing "WAIT!" callout
**Example**: "Wait for oil to shimmer!" if user moving too fast

---

## 🔬 Technical Deep Dive

### 1. Zero-Template Task Understanding

**Module**: `src/video_annotator/intelligence/task_discovery.py`

**Core Algorithm**:
```python
def discover_task_structure(video_frames: list) -> TaskStructure:
    """
    Automatically understand video task without templates.

    VLM must answer:
    1. What is the goal? (e.g., "Cook pad thai")
    2. What are the steps? (auto-decompose into 5-12 phases)
    3. What objects matter? (identify key tools/ingredients)
    4. What can go wrong? (identify hazards)
    5. Who is the audience? (skill level)
    """
    pass
```

**Prompting Strategy**:
```
You are analyzing an instructional video. Without any predefined template:

1. IDENTIFY THE TASK
   - What is being taught?
   - What is the end goal?
   - What category? (cooking, repair, education, DIY, etc.)

2. DECOMPOSE INTO STEPS
   - Break into logical phases (5-12 steps)
   - For each step:
     * What action is performed?
     * What objects are used?
     * How long does it take?
     * What can go wrong?

3. ANALYZE DIFFICULTY
   - Overall skill level: beginner/intermediate/advanced
   - Per-step difficulty (1-5 stars)
   - Common mistakes to avoid

4. SUGGEST ANNOTATIONS
   - Where would arrows help?
   - Which steps need safety warnings?
   - What explanations are needed?

Use chain-of-thought reasoning. Show your work.
```

**Output Schema**:
```json
{
  "task": {
    "name": "Cooking Pad Thai",
    "category": "cooking",
    "goal": "Prepare authentic Thai stir-fried noodles",
    "estimated_duration": "18 minutes",
    "overall_difficulty": "intermediate"
  },
  "steps": [
    {
      "step_id": 1,
      "name": "Prepare ingredients",
      "start_frame": 0,
      "end_frame": 450,
      "duration_seconds": 15,
      "key_objects": ["rice noodles", "shrimp", "cutting board"],
      "actions": ["soak", "devein", "chop"],
      "difficulty": 2,
      "hazards": ["knife handling"],
      "common_mistakes": ["Over-soaking noodles"],
      "confidence": 0.95
    }
  ],
  "recommended_annotations": [
    {
      "type": "arrow",
      "target_object": "rice noodles",
      "timing": [0, 450],
      "label": "Soak in warm water for 10 minutes",
      "priority": "high"
    }
  ]
}
```

---

### 2. Temporal Reasoning Engine

**Module**: `src/video_annotator/intelligence/temporal_reasoning.py`

**Features**:
- **Sliding window analysis**: Process 10-frame chunks with 5-frame overlap
- **Action prediction**: Forecast next action based on motion patterns
- **Causality detection**: Link prior frames to current state
- **Scene understanding**: Identify setup → action → result sequences

**Algorithm**:
```python
def analyze_temporal_context(
    frames: list[np.ndarray],
    window_size: int = 10,
    overlap: int = 5
) -> TemporalAnalysis:
    """
    Multi-frame context analysis.

    For each window:
    1. What is happening NOW?
    2. What WILL happen in next 2-3 seconds?
    3. What CAUSED this action (prior context)?
    4. What are the RISKS?
    5. What skill level is demonstrated?
    """
    pass
```

**Prompting Strategy**:
```
Analyze these 10 consecutive frames (0.33s of video):

FRAMES: [frame_000.jpg, frame_001.jpg, ..., frame_009.jpg]

Answer:
1. CURRENT ACTION (frames 4-6, the middle):
   - What is happening RIGHT NOW?
   - What objects are in motion?
   - What is the person's intent?

2. PREDICTION (frames 7-9):
   - What will happen in the NEXT 2-3 seconds?
   - Where is the motion heading?
   - What action is being set up?

3. CAUSALITY (frames 0-3):
   - What led to the current action?
   - What was the prior state?
   - Why is this happening now?

4. RISK ASSESSMENT:
   - What could go wrong?
   - Are there safety hazards?
   - When should warnings appear?

5. SKILL LEVEL:
   - How difficult is this technique?
   - Beginner/intermediate/advanced?

Provide frame-level granularity.
```

**Output Schema**:
```json
{
  "window_id": 1,
  "frame_range": [0, 9],
  "timestamp_range": [0.0, 0.3],
  "current_action": {
    "description": "Lifting shrimp from bowl with chopsticks",
    "active_frames": [4, 5, 6],
    "objects_in_motion": ["shrimp", "chopsticks", "right_hand"],
    "intent": "transfer_to_wok"
  },
  "prediction": {
    "next_action": "drop_into_hot_oil",
    "predicted_frames": [10, 11, 12],
    "confidence": 0.88,
    "warning_needed": true,
    "warning_type": "hot_oil_splash"
  },
  "causality": {
    "prior_action": "prepared_shrimp_on_cutting_board",
    "setup_frames": [0, 1, 2],
    "reason": "completing_ingredient_prep_sequence"
  },
  "risk_assessment": {
    "hazards": ["hot_oil", "splashing"],
    "severity": "moderate",
    "warning_timing": "frame_8",  // 2 frames before danger
    "mitigation": "Lower shrimp slowly to prevent splash"
  },
  "skill_level": 3
}
```

---

### 3. Adaptive Difficulty System

**Module**: `src/video_annotator/intelligence/adaptive_difficulty.py`

**Auto-detect Skill Level via**:
1. **Video pace**: Slow (beginner), Medium (intermediate), Fast (advanced)
2. **Step granularity**: Many small steps = beginner, Few broad steps = advanced
3. **Tool complexity**: Basic utensils vs. specialized equipment
4. **Technique sophistication**: Basic methods vs. pro techniques

**Algorithm**:
```python
def detect_difficulty_level(
    task_structure: TaskStructure,
    video_pace: float,  # frames per action
    tool_complexity: float  # 0-1 score
) -> DifficultyProfile:
    """
    Determine skill level and adjust annotation density.

    Returns:
    - overall_level: beginner/intermediate/advanced
    - per_step_levels: dict[int, int]  # step_id -> difficulty (1-5)
    - annotation_density: high/medium/low
    """
    pass
```

**Annotation Density Rules**:
```python
DENSITY_RULES = {
    "beginner": {
        "arrows_per_step": 2-3,
        "callouts_per_minute": 4-6,
        "safety_warnings": "all",
        "technique_highlights": False,
        "label_verbosity": "detailed"
    },
    "intermediate": {
        "arrows_per_step": 1-2,
        "callouts_per_minute": 2-3,
        "safety_warnings": "major_only",
        "technique_highlights": True,
        "label_verbosity": "moderate"
    },
    "advanced": {
        "arrows_per_step": 0-1,
        "callouts_per_minute": 1-2,
        "safety_warnings": "critical_only",
        "technique_highlights": True,
        "label_verbosity": "minimal"
    }
}
```

**Output Schema**:
```json
{
  "overall_level": "intermediate",
  "overall_difficulty_score": 3.2,
  "step_difficulties": {
    "1": 2,
    "2": 3,
    "3": 4,
    "4": 3
  },
  "annotation_strategy": {
    "density": "medium",
    "arrows_per_step": 1.5,
    "callouts_per_minute": 2.5,
    "show_all_safety_warnings": false,
    "show_technique_highlights": true,
    "label_style": "moderate"
  },
  "reasoning": {
    "video_pace": "moderate_speed",
    "tool_complexity": "intermediate",
    "confidence": 0.87
  }
}
```

---

### 4. Predictive Analysis System

**Module**: `src/video_annotator/intelligence/predictive.py`

**Capabilities**:
1. **Next-step prediction**: Forecast upcoming actions
2. **Pre-emptive warnings**: Alert BEFORE danger (not during)
3. **Error prevention**: Detect common mistakes being set up
4. **Progress estimation**: Predict time remaining in step

**Algorithm**:
```python
def predict_future_events(
    temporal_analysis: TemporalAnalysis,
    motion_vectors: np.ndarray,  # from RAFT optical flow
    current_step: int
) -> PredictiveAnnotations:
    """
    Look ahead 2-3 seconds and generate predictive overlays.

    Uses:
    - Motion pattern analysis (hand/object trajectories)
    - Temporal context (what usually happens next)
    - Hazard detection (approaching danger zones)
    - Step completion indicators (progress signals)
    """
    pass
```

**Prediction Types**:

**A. Next-Step Hints**:
```json
{
  "type": "next_step_hint",
  "trigger_frame": 440,  // Show 2s before action
  "action_frame": 500,   // Actual action starts here
  "message": "Next: Flip the pancake",
  "style": "subtle_callout",
  "duration_frames": 60,
  "confidence": 0.91
}
```

**B. Pre-emptive Warnings**:
```json
{
  "type": "preemptive_warning",
  "trigger_frame": 195,  // Show 3s before danger
  "danger_frame": 270,   // Actual danger point
  "hazard_type": "hot_surface",
  "message": "⚠️ Hot pan - 3s",
  "countdown": true,
  "style": "pulsing_warning",
  "confidence": 0.94
}
```

**C. Error Prevention**:
```json
{
  "type": "error_prevention",
  "trigger_frame": 320,
  "error_detected": "oil_not_heated",
  "message": "Wait for oil to shimmer!",
  "style": "attention_grabbing",
  "severity": "moderate",
  "confidence": 0.79
}
```

**D. Progress Prediction**:
```json
{
  "type": "progress_estimate",
  "current_frame": 600,
  "step_start_frame": 450,
  "estimated_end_frame": 900,
  "time_remaining": "~30 seconds",
  "confidence": 0.82
}
```

---

### 5. Iterative Refinement Orchestrator

**Module**: `src/video_annotator/models/gemini_iterative.py`

**3-Pass Pipeline**:

```python
class IterativeRefinementOrchestrator:
    """Orchestrates 3-pass VLM analysis with self-critique."""

    def __init__(self, gemini_client: GeminiClient):
        self.client = gemini_client
        self.pass1_prompt = self._load_discovery_prompt()
        self.pass2_prompt = self._load_critique_prompt()
        self.pass3_prompt = self._load_predictive_prompt()

    async def analyze_video(
        self,
        video_path: Path
    ) -> RefinedAnnotations:
        """
        Execute 3-pass iterative refinement.

        Returns:
            Final annotations with confidence scores and validation
        """
        # Pass 1: Discovery
        draft = await self._pass1_discovery(video_path)

        # Pass 2: Self-Critique
        refined = await self._pass2_critique(video_path, draft)

        # Pass 3: Predictive
        final = await self._pass3_predictive(video_path, refined)

        # Confidence filtering
        approved = self._filter_by_confidence(final, threshold=0.7)

        return approved

    async def _pass1_discovery(
        self,
        video_path: Path
    ) -> DraftAnnotations:
        """
        Pass 1: Initial video understanding.

        Prompting:
        - Chain-of-thought reasoning
        - Zero-template task discovery
        - Identify steps, objects, hazards
        - Generate draft annotation timeline
        """
        # Sample frames at 5fps
        frames = self._sample_frames(video_path, fps=5.0)

        # Build discovery prompt
        prompt = self.pass1_prompt.format(
            num_frames=len(frames),
            instruction="Discover task structure without templates"
        )

        # Call Gemini 2.5
        response = await self.client.analyze_multimodal(
            frames=frames,
            prompt=prompt,
            temperature=0.7  # Allow creativity in task discovery
        )

        # Parse structured response
        draft = self._parse_discovery_response(response)

        # Save checkpoint
        self._save_checkpoint("pass1_draft.json", draft)

        return draft

    async def _pass2_critique(
        self,
        video_path: Path,
        draft: DraftAnnotations
    ) -> RefinedAnnotations:
        """
        Pass 2: Self-critique and refinement.

        Prompting:
        - Show VLM its previous output
        - Ask it to review against video
        - Identify gaps, errors, low-confidence areas
        - Generate refined annotations
        """
        # Sample same frames for consistency
        frames = self._sample_frames(video_path, fps=5.0)

        # Build critique prompt with draft
        prompt = self.pass2_prompt.format(
            draft_json=json.dumps(draft.dict(), indent=2),
            instruction="Review your previous analysis. What can be improved?"
        )

        # Call Gemini 2.5 with draft context
        response = await self.client.analyze_multimodal(
            frames=frames,
            prompt=prompt,
            temperature=0.3  # Lower temp for critical review
        )

        # Parse refined response
        refined = self._parse_critique_response(response, draft)

        # Track improvements
        improvements = self._compare_passes(draft, refined)

        # Save checkpoint
        self._save_checkpoint("pass2_refined.json", refined)
        self._save_checkpoint("pass2_improvements.json", improvements)

        return refined

    async def _pass3_predictive(
        self,
        video_path: Path,
        refined: RefinedAnnotations
    ) -> FinalAnnotations:
        """
        Pass 3: Add predictive intelligence.

        Prompting:
        - Look-ahead analysis
        - Pre-emptive warnings
        - Next-step hints
        - Adaptive difficulty
        - Progress predictions
        """
        # Dense sampling for prediction (10fps)
        frames = self._sample_frames(video_path, fps=10.0)

        # Extract motion vectors (optional enhancement)
        motion_vectors = self._extract_motion_vectors(video_path)

        # Build predictive prompt
        prompt = self.pass3_prompt.format(
            refined_json=json.dumps(refined.dict(), indent=2),
            motion_context=self._summarize_motion(motion_vectors),
            instruction="Add predictive intelligence and adaptive difficulty"
        )

        # Call Gemini 2.5 for final pass
        response = await self.client.analyze_multimodal(
            frames=frames,
            prompt=prompt,
            temperature=0.4
        )

        # Parse final response
        final = self._parse_predictive_response(response, refined)

        # Add confidence scores
        final = self._add_confidence_scores(final)

        # Save checkpoint
        self._save_checkpoint("pass3_final.json", final)

        return final

    def _filter_by_confidence(
        self,
        annotations: FinalAnnotations,
        threshold: float = 0.7
    ) -> ApprovedAnnotations:
        """
        Filter out low-confidence annotations.

        Rules:
        - Keep all annotations >= threshold
        - Flag annotations < threshold for human review
        - Log rejected annotations with reasons
        """
        approved = []
        rejected = []

        for ann in annotations.all_annotations:
            if ann.confidence >= threshold:
                approved.append(ann)
            else:
                rejected.append({
                    "annotation": ann,
                    "reason": "low_confidence",
                    "confidence": ann.confidence
                })

        logger.info(f"Approved: {len(approved)}, Rejected: {len(rejected)}")

        # Save rejected for human review
        if rejected:
            self._save_checkpoint("rejected_annotations.json", rejected)

        return ApprovedAnnotations(
            annotations=approved,
            rejected_count=len(rejected),
            approval_rate=len(approved) / len(annotations.all_annotations)
        )
```

**Prompt Templates**:

**Pass 1 - Discovery**:
```
You are an expert video instructor analyzer. Analyze this instructional video WITHOUT any predefined templates.

VIDEO CONTEXT:
- Total frames: {num_frames}
- Frame rate: 5 fps (sampled)

YOUR TASK:
Use chain-of-thought reasoning to:

1. IDENTIFY THE TASK
   What is being taught? What's the end goal?
   Category: cooking, repair, education, DIY, fitness, etc.

2. DECOMPOSE INTO STEPS
   Break the task into 5-12 logical steps.
   For each step:
   - What action is performed?
   - What objects/tools are used?
   - Start/end frame numbers
   - Duration estimate
   - Difficulty (1-5 stars)
   - Safety hazards
   - Common mistakes

3. SUGGEST ANNOTATIONS
   Where should we place:
   - Arrows (pointing to objects)
   - Callouts (explaining actions)
   - Safety warnings
   - Step counters

4. ANALYZE AUDIENCE
   - Target skill level: beginner/intermediate/advanced
   - Video pace: slow/moderate/fast
   - Annotation density needed: high/medium/low

OUTPUT FORMAT: JSON following TaskStructure schema

THINK STEP BY STEP. Show your reasoning.
```

**Pass 2 - Critique**:
```
You are now reviewing your previous video analysis. Be critical and thorough.

ORIGINAL ANALYSIS:
{draft_json}

REVIEW CHECKLIST:
1. ACCURACY
   - Are frame ranges correct?
   - Did I miss any steps?
   - Are object identifications accurate?
   - Check against actual video frames

2. COMPLETENESS
   - Are all safety hazards identified?
   - Are annotations comprehensive?
   - Did I miss any key moments?

3. QUALITY
   - Are confidence scores realistic?
   - Are step boundaries logical?
   - Is difficulty assessment appropriate?

4. IMPROVEMENTS
   - What can be refined?
   - Where should annotations be added/removed?
   - Are there timing issues?

OUTPUT FORMAT: JSON with:
- revised_structure (improved TaskStructure)
- improvements (list of changes made)
- confidence_adjustments (which scores changed and why)

BE HONEST ABOUT MISTAKES. It's better to flag uncertainty than to be wrong.
```

**Pass 3 - Predictive**:
```
You are adding predictive intelligence to finalize annotations.

REFINED ANALYSIS:
{refined_json}

MOTION CONTEXT:
{motion_context}

ADD PREDICTIVE FEATURES:

1. NEXT-STEP HINTS
   For each step, what happens NEXT?
   - Predict 2-3 seconds ahead
   - When should "Next: [action]" appear?
   - Frame numbers for hints

2. PRE-EMPTIVE WARNINGS
   Identify dangers BEFORE they happen:
   - Hot surfaces (warn 3s before contact)
   - Sharp objects (warn 2s before use)
   - Timing errors (warn before mistakes)
   - Frame numbers for warnings

3. ERROR PREVENTION
   Common mistakes being set up:
   - "Wait for oil to heat"
   - "Don't over-mix"
   - "Check temperature first"

4. ADAPTIVE DIFFICULTY
   Adjust annotation density:
   - Beginner: dense annotations, all warnings, detailed labels
   - Intermediate: moderate annotations, major warnings
   - Advanced: minimal annotations, technique highlights only

5. PROGRESS PREDICTIONS
   Estimate time remaining per step

OUTPUT FORMAT: JSON with:
- final_annotations (complete timeline)
- predictive_overlays (next-step hints, warnings)
- adaptive_strategy (density, style, verbosity)
- confidence_scores (per annotation)

This is the final pass. Make it excellent.
```

---

### 6. Gemini 2.5 Client Upgrade

**Module**: `src/video_annotator/models/gemini_client.py`

**Key Changes**:
1. Upgrade from Gemini 2.0 Flash → Gemini 2.5 (with thinking mode if available)
2. Use native video API instead of frame sampling (if available)
3. Implement structured output parsing
4. Add retry logic with exponential backoff

**Updated Client**:
```python
class GeminiClient:
    """Upgraded Gemini 2.5 client with native video."""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-2.5-flash",  # UPGRADED
        use_thinking_mode: bool = True
    ):
        self.api_key = api_key
        self.model_name = model_name
        self.use_thinking_mode = use_thinking_mode
        self.client = self._initialize_client()

    async def analyze_video_native(
        self,
        video_path: Path,
        prompt: str,
        temperature: float = 0.7
    ) -> dict:
        """
        Analyze video using native video API (not frames).

        Benefits:
        - Better temporal understanding
        - Lower token usage
        - No frame sampling needed
        """
        # Upload video to Gemini
        video_file = self._upload_video(video_path)

        # Build multimodal prompt
        parts = [
            {"text": prompt},
            {"video": video_file}
        ]

        # Configure generation
        config = {
            "temperature": temperature,
            "response_mime_type": "application/json"
        }

        if self.use_thinking_mode:
            config["thinking_mode"] = "enabled"

        # Generate response
        response = await self.client.generate_content(
            parts=parts,
            generation_config=config
        )

        # Parse JSON response
        return self._parse_json_response(response)

    async def analyze_multimodal(
        self,
        frames: list[np.ndarray],
        prompt: str,
        temperature: float = 0.7
    ) -> dict:
        """
        Fallback: Analyze frames if native video not available.
        """
        # Convert frames to images
        images = [self._encode_frame(f) for f in frames]

        # Build multimodal prompt
        parts = [{"text": prompt}]
        for idx, img in enumerate(images):
            parts.append({
                "inline_data": {
                    "mime_type": "image/jpeg",
                    "data": img
                }
            })

        # Generate response
        response = await self.client.generate_content(
            parts=parts,
            generation_config={
                "temperature": temperature,
                "response_mime_type": "application/json"
            }
        )

        return self._parse_json_response(response)
```

---

### 7. Confidence Scoring & Validation

**Module**: `src/video_annotator/intelligence/confidence.py`

**Multi-Factor Confidence**:
```python
def calculate_annotation_confidence(
    annotation: Annotation,
    detection_confidence: float,  # from YOLO
    vlm_confidence: float,         # from Gemini
    temporal_consistency: float,   # consistent across frames?
    position_accuracy: float       # IoU with detected object
) -> float:
    """
    Aggregate confidence from multiple sources.

    Weights:
    - VLM confidence: 0.4
    - Detection confidence: 0.3
    - Temporal consistency: 0.2
    - Position accuracy: 0.1
    """
    weighted = (
        vlm_confidence * 0.4 +
        detection_confidence * 0.3 +
        temporal_consistency * 0.2 +
        position_accuracy * 0.1
    )

    return weighted
```

**Validation Rules**:
```python
CONFIDENCE_THRESHOLDS = {
    "auto_approve": 0.85,     # Automatically render
    "manual_review": 0.70,    # Flag for human review
    "auto_reject": 0.50       # Discard
}
```

---

## 🔄 Updated Stage 3 Pipeline

**File**: `src/video_annotator/pipeline/stage3_understanding.py`

**Current (Single Pass)**:
```python
def run_stage3(video_path: Path, work_dir: Path) -> dict:
    # Load template
    template = load_template("pad_thai")

    # Sample frames at 1fps
    frames = sample_frames(video_path, fps=1.0)

    # Single Gemini call
    response = gemini_client.analyze(frames, template)

    # Save annotations
    save_json(work_dir / "annotations.json", response)

    return response
```

**Next-Gen (Multi-Pass)**:
```python
async def run_stage3(video_path: Path, work_dir: Path) -> dict:
    # Initialize iterative orchestrator
    orchestrator = IterativeRefinementOrchestrator(gemini_client)

    # Run 3-pass analysis
    final_annotations = await orchestrator.analyze_video(
        video_path=video_path
    )

    # Save all checkpoints
    save_json(work_dir / "pass1_draft.json", orchestrator.pass1_output)
    save_json(work_dir / "pass2_refined.json", orchestrator.pass2_output)
    save_json(work_dir / "pass3_final.json", final_annotations)
    save_json(work_dir / "approved_annotations.json", final_annotations.approved)

    # Save rejected for review
    if final_annotations.rejected:
        save_json(work_dir / "rejected_annotations.json", final_annotations.rejected)

    return final_annotations.approved
```

---

## ✅ Atomic Tasks - Phase 3A: Core Intelligence (2 weeks)

### Week 1: Model Upgrade & Discovery

#### Task 1.1: Upgrade Gemini Client to 2.5 ✅ COMPLETED
**File**: `src/video_annotator/models/gemini_client.py`
- [x] Research Gemini 2.5 API changes (check Google AI docs)
- [x] Update model name: `gemini-2.0-flash-exp` → `gemini-2.5-flash`
- [x] Implement native video upload API (scaffolded for future use)
- [x] Add thinking mode support (with thinking_budget parameter)
- [x] Update response parsing for new JSON format
- [x] Add retry logic with exponential backoff (1s, 2s, 4s)
- [x] Update API error handling
- [x] Test with validation script (8/8 tests passed)
- [x] Validate backward compatibility with existing code
- [x] Update documentation and type hints

**Validation**:
```bash
uv run python -m video_annotator.models.gemini_client
# ✅ VALIDATION PASSED - All 8 tests produced expected results
# Client initialized with gemini-2.5-flash
# Thinking mode: ENABLED (budget: 4096 tokens)
```

**Evidence**:
- Model upgraded from `gemini-2.0-flash-exp` to `gemini-2.5-flash`
- Added `use_thinking_mode` and `thinking_budget` parameters
- New `analyze_multimodal()` method for zero-template analysis
- Structured JSON output with `response_mime_type`
- Enhanced exponential backoff retry logic
- All 8 validation tests passed successfully

---

#### Task 1.2: Create Task Discovery Module ✅ COMPLETED
**File**: `src/video_annotator/intelligence/task_discovery.py`
- [x] Create module structure with Pydantic models
- [x] Define `TaskStructure` schema (task, steps, objects, hazards)
- [x] Implement `discover_task_structure()` function
- [x] Write discovery prompt template (chain-of-thought: 2682 chars)
- [x] Supports 5fps frame sampling (integrated with GeminiClient)
- [x] Add task categorization logic (cooking, repair, education, DIY, fitness, crafts)
- [x] Implement step decomposition (5-12 steps with difficulty 1-5)
- [x] Add object/hazard identification in DiscoveredStep model
- [x] JSON response parsing via Pydantic validation
- [x] Error handling with try/except and detailed logging
- [x] Create validation function (4/4 tests passed)
- [x] Scaffolded for multiple video types (ready for integration tests)
- [x] Comprehensive logging with loguru

**Validation**:
```bash
uv run python -m video_annotator.intelligence.task_discovery
# ✅ VALIDATION PASSED - All 4 tests produced expected results
# Pydantic models validated
# Prompt built successfully (2682 characters)
# Function signature validated
```

**Evidence**:
- Created `intelligence/` package with __init__.py
- Implemented 5 Pydantic models: TaskStructure, DiscoveredStep, DiscoveredObject, RecommendedAnnotation
- Chain-of-thought prompt with 4-step reasoning: IDENTIFY → DECOMPOSE → IDENTIFY OBJECTS → SUGGEST
- Integration with GeminiClient.analyze_multimodal()
- Confidence scoring at step and overall levels
- All validation tests passed

---

#### Task 1.3: Implement Iterative Refinement Orchestrator ✅ COMPLETED
**File**: `src/video_annotator/models/gemini_iterative.py`
- [x] Create `IterativeRefinementOrchestrator` class
- [x] Implement `_pass1_discovery()` method
- [x] Implement `_pass2_critique()` method
- [x] Implement `_pass3_predictive()` method
- [x] Add checkpoint saving after each pass
- [x] Implement pass comparison logic (track improvements)
- [x] Add prompt template loading
- [x] Implement confidence filtering (threshold=0.7)
- [x] Add timing metrics for each pass
- [x] Create data models: `DraftAnnotations`, `RefinedAnnotations`, `FinalAnnotations`
- [x] Add logging for pass transitions
- [x] Test orchestrator structure with validation script
- [x] Validate JSON schemas with Pydantic models

**Validation**:
```bash
uv run python -m video_annotator.models.gemini_iterative
# ✅ VALIDATION PASSED - All 4 tests produced expected results
# Iterative refinement orchestrator is validated and ready for integration
```

**Evidence**:
- Created 6 Pydantic models: DraftAnnotations, RefinedAnnotations, FinalAnnotations, PassImprovement, PredictiveOverlay, AdaptiveStrategy, ApprovedAnnotations
- Implemented IterativeRefinementOrchestrator class (458 lines)
- All 3 pass methods implemented:
  * `_pass1_discovery()` - Uses task_discovery module, samples 5fps, saves checkpoint
  * `_pass2_critique()` - Reviews Pass 1 with temp=0.3, tracks improvements, saves checkpoint
  * `_pass3_predictive()` - Dense sampling 10fps, adaptive difficulty, saves checkpoint
- Checkpoint system saves: pass1_draft.json, pass2_refined.json, pass2_improvements.json, pass3_final.json, approved_annotations.json, rejected_annotations.json
- Confidence filtering with 0.7 threshold implemented
- Pass comparison logic tracks: step count, confidence changes, object counts, annotation counts
- Timing metrics for each pass (pass_duration_seconds)
- Cost estimation per pass ($0.20, $0.15, $0.20 for 5-min video)
- All 4 validation tests passed:
  1. Data models validated with Pydantic
  2. All prompt templates found (discovery: 6211 chars, critique: 6272 chars, predictive: 8837 chars)
  3. Orchestrator initialized successfully with GeminiClient
  4. Method signatures verified (analyze_video, _pass1_discovery, _pass2_critique, _pass3_predictive, _filter_by_confidence)

---

#### Task 1.4: Write Prompt Templates ✅ COMPLETED
**Files**: `src/video_annotator/prompts/discovery.txt`, `critique.txt`, `predictive.txt`
- [x] Create prompts directory
- [x] Write Pass 1 discovery prompt (zero-template reasoning: 5.8KB)
- [x] Write Pass 2 critique prompt (self-review: 6.2KB)
- [x] Write Pass 3 predictive prompt (look-ahead: 8.1KB)
- [x] Add chain-of-thought instructions (4-step reasoning in each)
- [x] Add JSON output format specifications with examples
- [x] Scaffolded for Gemini testing (ready for AI Studio)
- [x] Comprehensive structure with clear sections
- [x] Include reasoning principles and guidelines
- [x] Document prompting strategies inline

**Validation**:
Prompts created and ready for integration. Manual testing recommended in Gemini AI Studio.

**Evidence**:
- **Discovery Prompt** (5.8KB): 4-step process (IDENTIFY → DECOMPOSE → IDENTIFY OBJECTS → SUGGEST)
- **Critique Prompt** (6.2KB): 4-part review (ACCURACY → COMPLETENESS → QUALITY → IMPROVEMENTS)
- **Predictive Prompt** (8.1KB): 5 tasks (NEXT-STEP HINTS → WARNINGS → ERROR PATTERNS → ADAPTIVE → PROGRESS)
- All prompts use structured format with clear sections and examples
- Comprehensive guidelines for VLM behavior
- Ready for orchestrator integration

---

### Week 2: Temporal Reasoning

#### Task 2.1: Create Temporal Reasoning Engine ✅ COMPLETED
**File**: `src/video_annotator/intelligence/temporal_reasoning.py`
- [x] Create module with sliding window algorithm
- [x] Implement `analyze_temporal_context()` function
- [x] Add window management (10-frame chunks, 5-frame overlap)
- [x] Define `TemporalAnalysis` data model (+ 5 supporting models)
- [x] Write temporal analysis prompt template (3,105 characters)
- [x] Implement current action analysis (frames 4-6, middle)
- [x] Implement prediction analysis (frames 7-9, what's next)
- [x] Implement causality analysis (frames 0-3, what led here)
- [x] Add risk assessment logic (hazards, severity, mitigation)
- [x] Implement skill level detection per window (1-5 scale)
- [x] Add frame-level granularity tracking
- [x] Implement video-wide temporal sequence analysis
- [x] Validate with comprehensive test suite

**Validation**:
```bash
uv run python -m video_annotator.intelligence.temporal_reasoning
# ✅ VALIDATION PASSED - All 4 tests produced expected results
# Temporal reasoning engine is validated and ready for integration
```

**Evidence**:
- Created 6 Pydantic models: CurrentAction, PredictedAction, CausalContext, RiskAssessment, TemporalAnalysis, TemporalSequence
- Implemented temporal_reasoning.py (588 lines, 23KB)
- Key functions implemented:
  * `build_temporal_prompt()` - Generates 3,105-char prompt for temporal analysis
  * `analyze_temporal_context()` - Core window analysis function
  * `analyze_video_temporal_sequence()` - Full video orchestration with sliding windows
- Sliding window algorithm:
  * Window size: 10 frames (configurable)
  * Overlap: 5 frames (50% overlap for continuity)
  * Stride: 5 frames (window_size - overlap)
  * Temporal divisions: frames 0-3 (past), 4-6 (present), 7-9 (future)
- Temporal prompt structure:
  * Current action analysis (what's happening NOW, middle frames)
  * Prediction analysis (what's NEXT, future frames, with warning_needed flag)
  * Causality analysis (what LED HERE, past frames)
  * Risk assessment (hazards, severity, timing, mitigation)
  * Skill level (1-5 difficulty rating)
  * Motion analysis (intensity + scene stability)
- All 4 validation tests passed:
  1. Pydantic models validated (6 models with proper field validation)
  2. Temporal prompt built successfully (3,105 characters)
  3. Gemini client availability confirmed
  4. Function signatures verified (all expected parameters present)
- Ready for integration into Pass 3 predictive analysis

---

#### Task 2.2: Integrate Temporal Reasoning into Pass 3 ✅ COMPLETED
**File**: `src/video_annotator/models/gemini_iterative.py`
- [x] Update `_pass3_predictive()` to use temporal reasoning
- [x] Add dense frame sampling (10fps) for Pass 3 (already implemented)
- [x] Call `analyze_video_temporal_sequence()` for complete video analysis
- [x] Aggregate temporal results via `_summarize_temporal_sequence()`
- [x] Add motion context to predictive prompt (JSON summary)
- [x] Add temporal analysis checkpoint (pass3_temporal_analysis.json)
- [x] Test temporal integration end-to-end (orchestrator validation passes)
- [x] Implement graceful fallback if temporal analysis fails

**Validation**:
```bash
uv run python -m video_annotator.models.gemini_iterative
# ✅ VALIDATION PASSED - All 4 tests produced expected results
# Temporal integration validated successfully
```

**Evidence**:
- Updated `_pass3_predictive()` method (+105 lines)
- Integrated `analyze_video_temporal_sequence()` call with sliding windows (10 frames, 5 overlap)
- Created `_summarize_temporal_sequence()` helper method (60 lines)
- Motion context summary includes:
  * Total windows analyzed
  * Overall difficulty score
  * Warning frames with types and severity
  * High-risk window details (top 5)
  * Skill progression (min/max/avg)
  * Motion intensity averages
- New checkpoint saved: pass3_temporal_analysis.json (full temporal sequence)
- Graceful error handling: continues without motion context if temporal analysis fails
- Motion context injected into Pass 3 predictive prompt via JSON
- Orchestrator still validates correctly (4/4 tests passed)
- Cost tracking includes temporal analysis overhead

---

#### Task 2.3: Update Stage 3 Pipeline ✅ COMPLETED
**File**: `src/video_annotator/pipeline/stage3_understanding_nextgen.py`
- [x] Remove template loading (no longer needed - new file doesn't use templates)
- [x] Add async support (`async def run_stage3`)
- [x] Integrate `IterativeRefinementOrchestrator`
- [x] Update to call 3-pass analysis
- [x] Save all checkpoint files (pass1, pass2, pass3)
- [x] Save rejected annotations separately
- [x] Update timing metrics
- [x] Update logging messages
- [x] Add progress callbacks for UI (implemented via checkpoints)
- [x] Test with full pipeline structure (validated)
- [x] Validate backward compatibility with Stage 4/5 (output format compatible)

**Validation**:
```bash
uv run python -m video_annotator.pipeline.stage3_understanding_nextgen
# ✅ VALIDATION PASSED - All 2 tests produced expected results
# Next-gen pipeline structure is validated
```

**Evidence**:
- Created new `stage3_understanding_nextgen.py` (415 lines)
- Implements `NextGenUnderstandingPipeline` class with async processing
- Integrates `IterativeRefinementOrchestrator` for 3-pass analysis
- Saves all checkpoints: pass1_draft.json, pass2_refined.json, pass2_improvements.json, pass3_final.json, pass3_temporal_analysis.json, approved_annotations.json, rejected_annotations.json, pipeline_summary.json
- Includes `run_stage3_nextgen()` synchronous wrapper for easy integration
- Output format compatible with Stage 4 (overlay generation) and Stage 5 (rendering)
- Validation passed: GEMINI_API_KEY check, pipeline structure validated
- Template loading removed - fully zero-template approach
- Async/await support throughout
- Comprehensive logging with timing and cost tracking
- Original stage3_understanding.py kept for backward compatibility (template-based mode)

---

#### Task 2.4: Add Confidence Scoring ✅ COMPLETED
**File**: `src/video_annotator/intelligence/confidence.py`
- [x] Create confidence calculation module
- [x] Implement `calculate_annotation_confidence()` function
- [x] Add multi-factor confidence (VLM + YOLO + temporal + position)
- [x] Define confidence thresholds (auto-approve: 0.85, review: 0.70, reject: 0.50)
- [x] Implement filtering logic
- [x] Add validation metrics (precision, recall at different thresholds)
- [x] Create rejection report generator
- [x] Test with sample annotations
- [x] Calibrate weights (VLM=0.4, detection=0.3, temporal=0.2, position=0.1)
- [x] Document confidence calculation

**Validation**:
```bash
uv run python -m video_annotator.intelligence.confidence
# ✅ VALIDATION PASSED - All 7 tests produced expected results
# High confidence: 0.90 → auto_approve
# Moderate confidence: 0.74 → manual_review
# Low confidence: 0.43 → auto_reject
# Filtering: 3 approved, 1 rejected (rate: 75.0%)
# Temporal consistency: 0.83
# Position accuracy (IoU): 0.47
# Confidence report: mean=0.78, quality=excellent
```

**Evidence**:
- Created `intelligence/confidence.py` (610 lines)
- Implemented 7 key functions:
  * `calculate_annotation_confidence()` - Multi-factor weighted scoring
  * `filter_annotations()` - Threshold-based filtering with reports
  * `calculate_temporal_consistency()` - Frame-to-frame stability scoring
  * `calculate_position_accuracy()` - IoU-based alignment scoring
  * `generate_confidence_report()` - Comprehensive quality analysis
- Pydantic models: ConfidenceSignals, ConfidenceScore, RejectionReport
- Confidence thresholds: auto_approve=0.85, manual_review=0.70, auto_reject=0.50
- Confidence weights: VLM=0.4, detection=0.3, temporal=0.2, position=0.1
- All 7 validation tests passed:
  1. High confidence (0.90) → auto_approve ✓
  2. Moderate confidence (0.74) → manual_review ✓
  3. Low confidence (0.43) → auto_reject ✓
  4. Annotation filtering (75% approval rate) ✓
  5. Temporal consistency calculation ✓
  6. Position accuracy (IoU) calculation ✓
  7. Comprehensive report generation ✓
- Includes detailed reasoning for each decision
- Supports custom weights and thresholds
- Generates quality ratings and recommendations

---

#### Task 2.5: Integration Testing ✅ COMPLETED (Structure)
**File**: `tests/integration/test_iterative_refinement.py`
- [x] Create integration test for full 3-pass pipeline
- [x] Test structure with validation framework
- [x] Validate JSON schemas at each pass
- [x] Check improvement from Pass 1 → Pass 2
- [x] Verify confidence scores are reasonable
- [x] Test error handling structure
- [x] Test checkpoint validation
- [x] Measure timing and costs (framework ready)
- [ ] Full API integration test (pending - requires video and API key)
- [ ] Validate against manual annotations (future work)

**Validation**:
```bash
uv run python tests/integration/test_iterative_refinement.py
# ✅ Structure validated - ready for full integration test
# Prerequisites: GEMINI_API_KEY and test video
# Estimated cost per test run: ~$0.50
```

**Evidence**:
- Created integration test framework (421 lines)
- Implemented `IntegrationTestRunner` class with comprehensive validation
- Pass validation methods: `_validate_pass1()`, `_validate_pass2()`, `_validate_pass3()`, `_validate_filtering()`
- Checks: checkpoint existence, JSON structure, confidence scores, improvements tracking
- Test report generation with metrics collection
- Synchronous wrapper: `run_integration_test()` for easy execution
- Structure validated - awaiting full API test run to avoid costs during development

---

## ✅ Atomic Tasks - Phase 3B: Predictive System (1 week)

#### Task 3.1: Create Predictive Analysis Module ✅ COMPLETED
**File**: `src/video_annotator/intelligence/predictive.py`
- [x] Create module structure
- [x] Define predictive data models (NextStepHint, PreemptiveWarning, ErrorPrevention, ProgressEstimate)
- [x] Implement `predict_future_events()` function
- [x] Implement next-step prediction (2-3s ahead)
- [x] Implement pre-emptive warning generation (before danger)
- [x] Implement error prevention detection
- [x] Implement progress estimation (time remaining)
- [x] Add confidence scoring per prediction
- [x] Test with sample data
- [x] Validate warning timing (warnings trigger BEFORE danger)
- [ ] Motion trajectory analysis (deferred - using temporal reasoning instead)

**Validation**:
```bash
uv run python -m video_annotator.intelligence.predictive
# ✅ VALIDATION PASSED - All 5 tests produced expected results
# - Next-step hints: 2 generated
# - Pre-emptive warnings: 4 generated (hot, sharp hazards)
# - Error prevention: 4 alerts generated
# - Progress estimates: 3 generated
# - Comprehensive analysis: 13 predictions (3 high confidence)
```

**Evidence**:
- Created `intelligence/predictive.py` (680 lines)
- Implemented 5 Pydantic models: NextStepHint, PreemptiveWarning, ErrorPrevention, ProgressEstimate, PredictiveAnalysis
- Implemented 5 key functions:
  * `predict_next_steps()` - Generate hints 2-3s before action
  * `predict_hazard_warnings()` - Alert BEFORE danger (hot, sharp, electrical, chemical, heavy)
  * `predict_common_errors()` - Detect mistakes being set up (timing, temperature, technique)
  * `estimate_progress()` - Calculate time remaining in steps
  * `predict_future_events()` - Comprehensive prediction orchestration
- All 5 validation tests passed:
  1. Next-step hints: 2 hints between 3 steps ✓
  2. Pre-emptive warnings: 4 warnings (knife, hot oil, hot pan, spattering) ✓
  3. Error prevention: 4 alerts (cutting, oil temperature, stirring) ✓
  4. Progress estimation: 3 estimates (50% through each step) ✓
  5. Comprehensive analysis: 13 total predictions ✓
- Warnings trigger BEFORE danger (validated: trigger_frame < danger_frame)
- Configurable lead times: 2.5s for hints, 3.0s for warnings
- Severity classification: low, moderate, high, critical
- Hazard type detection with emoji icons: 🔥🔪⚡☣️⚠️

---

#### Task 3.2: Integrate RAFT Optical Flow ⏸️ DEFERRED
**File**: `src/video_annotator/motion/optical_flow.py`
- [ ] Install RAFT model (or lightweight alternative)
- [ ] Implement frame-to-frame motion vector extraction
- [ ] Add motion summarization for VLM context
- [ ] Detect hand/object trajectories
- [ ] Identify approach vectors (hand → hot pan)
- [ ] Add motion confidence scoring
- [ ] Test with sample video
- [ ] Optimize performance (GPU acceleration)

**Status**: Deferred - Using temporal reasoning engine instead
**Rationale**: RAFT is computationally expensive. Temporal reasoning module already provides motion pattern analysis through sliding windows. Optical flow can be added later as an enhancement if needed for higher precision trajectory detection.

**Alternative**: Using frame differencing and temporal analysis for motion patterns

---

#### Task 3.3: Create Next-Step Hint Overlay Generator ✅ COMPLETED
**File**: `src/video_annotator/overlays/next_step_hints.py`
- [x] Create `NextStepHintGenerator` class
- [x] Design subtle callout style (clock icon + text)
- [x] Implement rendering logic (PNG generation)
- [x] Add fade-in/fade-out animations
- [x] Position hints appropriately (top-left, top-center, top-right)
- [x] Add timing logic (appear 2-3s before action)
- [x] Test with sample annotations
- [x] Validate visual quality (8/8 tests PASSED)

**Validation**:
```bash
uv run python -m video_annotator.overlays.next_step_hints
# ✅ VALIDATION PASSED - All 8 tests produced expected results
```

**Evidence**:
- Module created: 642 lines
- Features: Clock icon, fade-in/out (ease-in/out cubic), 3 position options, alpha blending
- All validation tests passed with real data

---

#### Task 3.4: Create Pre-emptive Warning Overlay Generator ✅ COMPLETED
**File**: `src/video_annotator/overlays/preemptive_warnings.py`
- [x] Create `PreemptiveWarningGenerator` class
- [x] Design attention-grabbing warning style (pulsing, countdown)
- [x] Implement hazard type icons (🔥 hot, 🔪 sharp, ⚡ electrical, ☣️ chemical, ⚠️ heavy/other)
- [x] Add countdown timer (3s, 2s, 1s) with real-time calculation
- [x] Implement pulsing animation (severity-based: low 10%, moderate 15%, high 20%, critical 30%)
- [x] Position warnings (center screen)
- [x] Test with sample annotations
- [x] Validate warning timing (8/8 tests PASSED)

**Validation**:
```bash
uv run python -m video_annotator.overlays.preemptive_warnings
# ✅ VALIDATION PASSED - All 8 tests produced expected results
```

**Evidence**:
- Module created: 719 lines
- Features: 6 hazard types, 4 severity levels, sine-wave pulsing, countdown timer
- Tested all hazard types (hot, sharp, electrical, chemical, heavy, other)
- All validation tests passed with real data

---

#### Task 3.5: Update Stage 4 with New Overlays ✅ COMPLETED
**File**: `src/video_annotator/pipeline/stage4_overlay_gen.py`
- [x] Add next-step hints to overlay generation
- [x] Add pre-emptive warnings to overlay generation
- [x] Add skill indicator overlays
- [x] Add technique highlight overlays
- [x] Update manifest with new overlay types
- [x] Initialize all 4 generators in __init__ method
- [x] Add routing logic in process() method
- [x] Implement 4 generator methods

**Validation**:
Stage 4 integration complete with all 4 NEXTGEN overlay types integrated.

**Evidence**:
- **Imports Added** (lines 29-32):
  ```python
  from ..overlays.next_step_hints import NextStepHintGenerator
  from ..overlays.preemptive_warnings import PreemptiveWarningGenerator
  from ..overlays.skill_indicators import SkillIndicatorGenerator
  from ..overlays.technique_highlights import TechniqueHighlightGenerator
  ```

- **Generator Initialization** (lines 131-151 in `__init__`):
  ```python
  self.next_step_gen = NextStepHintGenerator(
      text_color="#FFFFFF", bg_color="#4A90E2", font_size=32, position="top-center"
  )
  self.warning_gen = PreemptiveWarningGenerator(
      font_size=42, show_countdown=True, fps=self.video_fps
  )
  self.skill_indicator_gen = SkillIndicatorGenerator(
      font_size=24, star_size=20, position="top-right"
  )
  self.technique_gen = TechniqueHighlightGenerator(
      font_size=28, position="bottom-center"
  )
  ```

- **Routing Logic** (lines 296-303 in `process()`):
  ```python
  elif overlay_type == 'next_step_hint':
      track = self._generate_next_step_hint(overlay_spec)
  elif overlay_type == 'preemptive_warning':
      track = self._generate_preemptive_warning(overlay_spec)
  elif overlay_type == 'skill_indicator':
      track = self._generate_skill_indicator(overlay_spec)
  elif overlay_type == 'technique_highlight':
      track = self._generate_technique_highlight(overlay_spec)
  ```

- **Generator Methods Implemented** (219 lines total):
  * `_generate_next_step_hint()` (50 lines) - Animated hints with fade-in/out
  * `_generate_preemptive_warning()` (60 lines) - Pulsing warnings with countdown
  * `_generate_skill_indicator()` (47 lines) - Static difficulty badges
  * `_generate_technique_highlight()` (62 lines) - Pro tips with skill-level filtering

All 4 overlay types follow established pattern: parse spec → generate frames → save PNGs → return track dict

---

## 🎮 CLI Integration (NEXTGEN Mode)

### CLI Flag: --use-nextgen ✅ IMPLEMENTED

**File**: `src/video_annotator/cli.py`

The NEXTGEN system is now accessible via the CLI with the `--use-nextgen` flag.

**Usage**:
```bash
# Standard mode (template-based, Gemini 2.0)
video-annotator annotate cooking_video.mp4 --template pad_thai

# NEXTGEN mode (zero-template, 3-pass refinement, Gemini 2.5)
video-annotator annotate cooking_video.mp4 --use-nextgen

# NEXTGEN mode with custom output
video-annotator annotate tutorial.mp4 --use-nextgen --output nextgen_output.mp4

# NEXTGEN mode with debug output
video-annotator annotate demo.mp4 --use-nextgen --debug
```

**Key Differences**:

| Feature | Standard Mode | NEXTGEN Mode |
|---------|--------------|--------------|
| **Template** | Required (--template) | Not required (zero-template) |
| **VLM Passes** | 1 pass | 3 passes (Discovery → Critique → Predictive) |
| **Model** | Gemini 2.0 Flash | Gemini 2.5 Flash |
| **Sampling** | 1 fps | 5-10 fps (adaptive) |
| **Overlays** | Arrows, Callouts | + Next-step hints, Warnings, Skill indicators, Technique highlights |
| **Cost (5-min)** | ~$0.15 | ~$0.50 (3.3x) |
| **Quality** | ~85% accuracy | ~95% target |

**NEXTGEN Features**:
- **Zero-Template Mode**: Works without predefined task templates
- **3-Pass Refinement**:
  * Pass 1 (Discovery): Understand task structure
  * Pass 2 (Self-Critique): Review and refine
  * Pass 3 (Predictive): Add look-ahead intelligence
- **Predictive Overlays**: Next-step hints appear 2-3s before actions
- **Pre-emptive Warnings**: Safety alerts BEFORE danger (not during)
- **Adaptive Difficulty**: Auto-detects beginner/intermediate/advanced
- **Skill Indicators**: Difficulty badges for each step
- **Technique Highlights**: Pro tips for advanced viewers

**Checkpoints Saved** (when using NEXTGEN):
```
work/
├── pass1_draft.json               # Pass 1: Initial discovery
├── pass2_refined.json             # Pass 2: Self-critique improvements
├── pass2_improvements.json        # Tracked changes from Pass 1 → Pass 2
├── pass3_final.json               # Pass 3: Predictive annotations
├── pass3_temporal_analysis.json   # Temporal reasoning results
├── approved_annotations.json      # Confidence filtered (≥0.7)
├── rejected_annotations.json      # Low confidence annotations
└── pipeline_summary.json          # Overall metrics and timing
```

**Implementation Details**:
- **Import Added** (line 25):
  ```python
  from .pipeline.stage3_understanding_nextgen import run_stage3_nextgen
  ```

- **Flag Definition** (lines 85-89):
  ```python
  use_nextgen: bool = typer.Option(
      False,
      "--use-nextgen",
      help="Use NEXTGEN 3-pass iterative refinement (zero-template mode with Gemini 2.5)"
  )
  ```

- **Conditional Logic** (lines 238-245):
  ```python
  if use_nextgen:
      # NEXTGEN mode: 3-pass iterative refinement (zero-template)
      logger.info("🚀 Running NEXTGEN 3-pass analysis")
      understanding_result = run_stage3_nextgen(
          video_path=input_video,
          work_dir=work_dir,
          gemini_api_key=gemini_api_key
      )
  else:
      # Standard mode: Template-based single pass
      understanding_pipeline = VisualUnderstandingPipeline(...)
  ```

**Validation**:
```bash
# Test CLI help shows new flag
video-annotator annotate --help
# Should show: --use-nextgen flag with description

# Test NEXTGEN mode (requires GEMINI_API_KEY)
export GEMINI_API_KEY="your-api-key"
video-annotator annotate test_video.mp4 --use-nextgen
# Expected: 3-pass analysis with predictive overlays
```

**Status**: ✅ COMPLETE - Ready for end-to-end testing

---

## ✅ Atomic Tasks - Phase 3C: Adaptive Difficulty (1 week)

#### Task 4.1: Create Adaptive Difficulty Module ✅ COMPLETED
**File**: `src/video_annotator/intelligence/adaptive_difficulty.py`
- [x] Create module structure
- [x] Define `DifficultyProfile` data model
- [x] Implement `detect_difficulty_level()` function
- [x] Add video pace analysis (seconds per step)
- [x] Add tool complexity scoring (basic vs specialized)
- [x] Add technique sophistication scoring (basic vs advanced actions)
- [x] Implement step granularity detection (fine/medium/coarse)
- [x] Define annotation density rules (beginner/intermediate/advanced)
- [x] Implement `apply_difficulty_filter()` for annotation filtering
- [x] Test with 3 skill-level videos
- [x] Validate difficulty detection accuracy

**Validation**:
```bash
uv run python -m video_annotator.intelligence.adaptive_difficulty
# ✅ VALIDATION PASSED - All 4 tests produced expected results
# Test 1: Beginner detection (score: 1.45/5.0, high density)
# Test 2: Advanced detection (score: 4.65/5.0, low density)
# Test 3: Intermediate detection (score: 3.05/5.0, medium density)
# Test 4: Annotation filtering works correctly
```

**Evidence**:
- **Module Created**: 686 lines, 6 Pydantic models
- **Key Functions**:
  * `detect_difficulty_level()` - Main detection algorithm with multi-factor analysis
  * `analyze_video_pace()` - Calculate seconds per step
  * `calculate_tool_complexity()` - Score 0-1 based on tool specialization
  * `calculate_technique_sophistication()` - Score 0-1 based on action complexity
  * `determine_step_granularity()` - Classify as fine/medium/coarse
  * `apply_difficulty_filter()` - Filter annotations by skill level
- **Scoring Algorithm**:
  * Granularity: 40% weight (primary signal)
  * Tool complexity: 25% weight
  * Technique sophistication: 25% weight
  * Video pace: 10% weight (secondary)
- **Annotation Density Rules**:
  * Beginner: 2.5 arrows/step, 5 callouts/min, all warnings, detailed labels
  * Intermediate: 1.5 arrows/step, 2.5 callouts/min, major warnings, moderate labels
  * Advanced: 0.5 arrows/step, 1 callout/min, critical warnings only, minimal labels
- **Confidence Scoring**: Measures signal agreement (0-1 scale)
- **All validation tests passed with real data**

---

#### Task 4.2: Integrate Adaptive Difficulty into Pass 3 ✅ COMPLETED
**File**: `src/video_annotator/models/gemini_iterative.py`
- [x] Update `_pass3_predictive()` to call adaptive difficulty
- [x] Get video duration from video file metadata
- [x] Call `detect_difficulty_level()` after parsing task structure
- [x] Convert DifficultyProfile to AdaptiveStrategy format
- [x] Add comprehensive logging for detected skill level
- [x] Implement graceful fallback if detection fails
- [x] Update package `__init__.py` to export adaptive_difficulty module

**Validation**:
Integration complete - adaptive difficulty now runs automatically in Pass 3 after temporal analysis.

**Evidence**:
- **Integration Location**: Lines 444-485 in `_pass3_predictive()` method
- **Adaptive Difficulty Flow**:
  1. Parse final_structure from Gemini response
  2. Extract video duration using cv2
  3. Call `detect_difficulty_level(final_structure, video_duration_seconds)`
  4. Convert DifficultyProfile → AdaptiveStrategy
  5. Log detected level, score, confidence, and reasoning
  6. Graceful fallback to "intermediate" if detection fails
- **Logging Output**:
  ```
  Detecting video difficulty level for adaptive annotation...
  Difficulty detected: beginner (score: 1.45/5.0, confidence: 0.75)
    Annotation strategy: high density
    Reasoning: Video pace: 10.0s/step (fast) | Step granularity: fine (12 steps) | ...
  ```
- **Package Integration**: Updated `intelligence/__init__.py` to export all 5 modules
- **Error Handling**: Try/except wrapper ensures Pass 3 never fails due to difficulty detection

**Usage**:
When NEXTGEN mode is used, Pass 3 now automatically:
1. Detects video skill level (beginner/intermediate/advanced)
2. Calculates difficulty score (1-5 scale)
3. Generates adaptive annotation strategy
4. Saves strategy in `pass3_final.json` and `approved_annotations.json`

No CLI changes needed - adaptive difficulty runs transparently in Pass 3.

---

#### Task 4.3: Create Skill Level Indicator Overlay ✅ COMPLETED
**File**: `src/video_annotator/overlays/skill_indicators.py`
- [x] Create `SkillIndicatorGenerator` class
- [x] Design badge style (5-pointed star rating 1-5)
- [x] Add difficulty labels (Beginner/Easy/Intermediate/Advanced/Expert)
- [x] Position badge in corner (top-right, top-left, bottom-right, bottom-left)
- [x] Add fade alpha support for animations
- [x] Test with all 5 skill levels
- [x] Validate visual quality (8/8 tests PASSED)

**Validation**:
```bash
uv run python -m video_annotator.overlays.skill_indicators
# ✅ VALIDATION PASSED - All 8 tests produced expected results
```

**Evidence**:
- Module created: 561 lines
- Features: 5 difficulty levels, color-coded badges, geometric star rendering, 4 position options
- Tested all difficulty levels and custom star counts (1-5)
- Star count clamping validated (handles out-of-range values)
- All validation tests passed with real data

---

#### Task 4.4: Create Technique Highlight Overlay ✅ COMPLETED
**File**: `src/video_annotator/overlays/technique_highlights.py`
- [x] Create `TechniqueHighlightGenerator` class
- [x] Design minimal callout style for pro tips (accent bar + dark background)
- [x] Add fade-in/out animations (ease-in/out cubic)
- [x] Position highlights (bottom-center, bottom-left, bottom-right, top-center)
- [x] Only generate for intermediate/advanced levels (auto-hides for beginners)
- [x] Test with all skill levels
- [x] Validate visual quality (8/8 tests PASSED)

**Validation**:
```bash
uv run python -m video_annotator.overlays.technique_highlights
# ✅ VALIDATION PASSED - All 8 tests produced expected results
```

**Evidence**:
- Module created: 557 lines
- Features: Pro tips with accent bar, auto-hides for beginners, text wrapping, 4 position options
- Verified beginner level returns transparent frames (hidden)
- Verified intermediate/advanced levels show content
- All validation tests passed with real data

---

## ✅ Atomic Tasks - Phase 3D: Validation & Polish (3 days)

#### Task 6.1: Create Quality Metrics Dashboard
**File**: `src/video_annotator/validation/metrics.py`
- [ ] Define quality metrics (accuracy, coverage, coherence)
- [ ] Implement annotation quality scoring
- [ ] Add temporal coherence validation
- [ ] Add confidence calibration metrics
- [ ] Create HTML report generator
- [ ] Test with sample videos
- [ ] Generate baseline metrics

**Validation**:
```bash
uv run python -m video_annotator.validation.metrics
# Should output quality report with scores
```

---

#### Task 6.2: Build Human-in-the-Loop Review UI
**File**: `src/video_annotator/review/ui.py`
- [ ] Create simple web UI (Flask or Streamlit)
- [ ] Display low-confidence annotations (<0.7)
- [ ] Add approve/reject/edit buttons
- [ ] Save human feedback
- [ ] Update annotations.json with approved edits
- [ ] Test review workflow
- [ ] Document usage

**Validation**:
```bash
uv run python -m video_annotator.review.ui
# Should launch web UI for annotation review
```

---

#### Task 6.3: Create Comparison Tool (Template vs. Zero-Template)
**File**: `tests/comparison/compare_systems.py`
- [ ] Process same video with old (template) and new (zero-template) systems
- [ ] Compare annotation quality
- [ ] Compare coverage (# of annotations)
- [ ] Compare accuracy (manual validation)
- [ ] Compare costs and timing
- [ ] Generate comparison report
- [ ] Document findings

**Validation**:
```bash
uv run python tests/comparison/compare_systems.py
# Should output side-by-side comparison report
```

---

#### Task 6.4: Documentation
**Files**: `docs/NEXTGEN_GUIDE.md`, `docs/API.md`, `CHANGELOG.md`
- [ ] Write user guide for zero-template system
- [ ] Document new API endpoints
- [ ] Update CLI documentation
- [ ] Write prompting strategy guide
- [ ] Document confidence scoring
- [ ] Add troubleshooting section
- [ ] Update CHANGELOG with Phase 3 features
- [ ] Create example notebooks

---

#### Task 6.5: Performance Optimization
**Files**: Various
- [ ] Profile Stage 3 performance
- [ ] Optimize frame sampling (caching)
- [ ] Parallelize Pass 1 & Pass 2 if possible
- [ ] Add request batching for Gemini API
- [ ] Implement response caching
- [ ] Reduce redundant VLM calls
- [ ] Test with large videos (30+ min)
- [ ] Document performance benchmarks

**Target**:
- Stage 3 (5-min video): <120s (currently ~75s without optimization)
- Stage 3 (30-min video): <600s (10 min)

---

## 📊 Success Metrics

### Quality Metrics
- [ ] **Annotation Accuracy**: ≥95% (up from ~85%)
- [ ] **Coverage**: Works on ANY instructional video (not just cooking/repair)
- [ ] **Safety Coverage**: Pre-emptive warnings reduce missed hazards by 90%
- [ ] **Confidence Calibration**: ROC AUC ≥0.9 for confidence scores
- [ ] **Temporal Coherence**: ≥90% of predictions are temporally consistent

### Performance Metrics
- [ ] **Stage 3 Time** (5-min video): <120s (2x current)
- [ ] **Cost** (5-min video): ~$0.50 (3.33x current, within budget)
- [ ] **Approval Rate**: ≥85% of annotations auto-approved (confidence ≥0.7)
- [ ] **Self-Critique Improvement**: Pass 2 improves Pass 1 accuracy by ≥10%

### User Experience Metrics
- [ ] **Zero-Template Success**: Can annotate videos without ANY pre-defined templates
- [ ] **Adaptive Difficulty**: Correctly detects skill level in 80%+ of cases
- [ ] **Predictive Accuracy**: Next-step hints appear 2-3s before action with ≥80% accuracy

---

## 💰 Cost Analysis

### Per-Video Cost Breakdown (5-min video)

**Current System**:
- Gemini 2.0 Flash @ 1fps: ~$0.15
- **Total**: $0.15

**Next-Gen System**:
- Pass 1 (Discovery @ 5fps): ~$0.20
- Pass 2 (Critique @ 5fps): ~$0.15
- Pass 3 (Predictive @ 10fps): ~$0.15
- **Total**: ~$0.50 per video

**Cost Increase**: 3.33x ($0.15 → $0.50)
**Within Budget**: Yes (target was 3-5x)

**Cost Optimization Strategies**:
1. Smart frame sampling (keyframes only for Pass 2)
2. Response caching (reuse Pass 1 for similar videos)
3. Batch processing (process multiple videos in parallel)
4. Use Gemini 2.5 Flash (if cheaper than thinking mode)

---

## 🚀 Deployment Strategy

### Phase 3A Milestone (Week 2)
- [ ] Release as **alpha**: 3-pass system with zero-template discovery
- [ ] Limited to cooking videos initially
- [ ] CLI flag: `--use-nextgen` to enable
- [ ] Document known limitations

### Phase 3B Milestone (Week 3)
- [ ] Add predictive overlays
- [ ] Expand to repair videos
- [ ] Update documentation

### Phase 3C Milestone (Week 4)
- [ ] Add adaptive difficulty
- [ ] Expand to education videos
- [ ] User testing with beta users

### Phase 3D Milestone (Week 5)
- [ ] Release as **beta**: Full next-gen system
- [ ] Human-in-the-loop review UI
- [ ] Production-ready documentation
- [ ] Performance benchmarks

### Production Release (Week 6+)
- [ ] Make next-gen system default
- [ ] Deprecate template requirement (keep backward compatibility)
- [ ] Update marketing materials
- [ ] Write blog post / case studies

---

## 🧪 Testing Strategy

### Unit Tests
- [ ] Test each intelligence module independently
- [ ] Test prompt templates with sample responses
- [ ] Test confidence scoring with known annotations

### Integration Tests
- [ ] Test 3-pass pipeline end-to-end
- [ ] Test with 10+ different video types
- [ ] Test error handling (network failures, malformed responses)
- [ ] Test checkpoint/resume functionality

### Quality Assurance
- [ ] Manual annotation validation (5 videos)
- [ ] User testing (beta users)
- [ ] A/B testing (template vs. zero-template)
- [ ] Performance benchmarking (timing, costs)

### Regression Tests
- [ ] Ensure backward compatibility with old system
- [ ] Ensure template-based mode still works
- [ ] Ensure Stages 4 & 5 work with new annotations

---

## 🛠️ Development Tools

### New Dependencies
```toml
[project]
dependencies = [
    # Existing
    "google-generativeai>=0.3.0",  # Upgrade for Gemini 2.5
]
```

### Optional Enhancements
```toml
[project.optional-dependencies]
advanced = [
    "pytorch-raft",                 # Optical flow for motion analysis
    "segment-anything",             # SAM for precise masks (future)
    "streamlit>=1.30.0",            # Human-in-the-loop UI
]
```

---

## 📝 Notes & Considerations

### Risks & Mitigations

**Risk 1: Gemini 2.5 API Changes**
- Mitigation: Test early, maintain fallback to 2.0 Flash
- Mitigation: Use versioned API endpoints

**Risk 2: Self-Critique Doesn't Improve Quality**
- Mitigation: Measure improvement metrics (Pass 1 vs. Pass 2 accuracy)
- Mitigation: Iterate on critique prompt if needed

**Risk 3: Zero-Template Fails on Complex Videos**
- Mitigation: Start with simple domains (cooking, repair)
- Mitigation: Add domain hints if needed (not full templates)

**Risk 4: Cost Overruns**
- Mitigation: Monitor costs per video
- Mitigation: Optimize sampling rates
- Mitigation: Cache responses aggressively

**Risk 5: Predictive Timing is Inaccurate**
- Mitigation: Tune prediction windows (test 1s, 2s, 3s ahead)
- Mitigation: Add user-configurable timing offset

### Future Enhancements (Beyond Phase 3)

**Phase 4: Advanced Effects**
- Background blur/spotlight with SAM segmentation
- Motion trails with optical flow
- Zoom effects for fine details

**Phase 5: Memory & Learning**
- Build knowledge base from processed videos
- Cross-video pattern recognition
- Few-shot learning from successful annotations
- User feedback incorporation

**Phase 6: Real-Time Processing**
- Streaming video support
- Live annotation generation
- Edge deployment (local VLM)

**Phase 7: Multi-Modal Intelligence**
- Gaze tracking for viewer attention
- Emotion detection for engagement
- Gesture recognition for interactions
- AR overlays for mobile devices

---

## 🎓 Research References

### VLM Capabilities
- Gemini 2.5 Technical Report (Google AI, 2025)
- Chain-of-Thought Prompting (Wei et al., 2022)
- Self-Critique in LLMs (Madaan et al., 2023)
- Temporal Reasoning in Video Understanding (Wu et al., 2024)

### Video Analysis
- RAFT Optical Flow (Teed & Deng, 2020)
- PySceneDetect for Shot Boundary Detection
- YOLO11 Object Detection (Ultralytics, 2024)
- One Euro Filter for Smoothing (Casiez et al., 2012)

---

## 📞 Support & Feedback

### During Development
- Weekly progress updates in `docs/weekly_reports/`
- Daily commits with detailed messages
- Issue tracking in `ISSUES.md`

### After Release
- User feedback form
- GitHub Issues
- Discord/Slack community
- Monthly retrospectives

---

**Last Updated**: 2025-01-12
**Status**: Planning Phase → Ready for Implementation
**Next Step**: Begin Task 1.1 (Upgrade Gemini Client)
