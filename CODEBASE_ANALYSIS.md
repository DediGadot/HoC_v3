# HOC V3: Video Tutorial Annotator - Comprehensive Codebase Analysis

## Executive Summary

**HOC V3** (Hands-On Coach Version 3) is an AI-powered video annotation system that automatically adds professional overlays to instructional videos using computer vision and Vision Language Models (VLMs). The system has evolved from a **template-driven approach (v1.0)** to a **fully autonomous zero-template system (NEXTGEN v2.0 Alpha)**.

### Key Statistics
- **Total Source Lines**: ~19,352 lines of Python
- **Core Modules**: 38 Python files
- **Supported Modes**: 2 (Standard template-based + NEXTGEN zero-template)
- **VLM Passes**: 3-pass iterative refinement for NEXTGEN mode
- **Overlay Types**: 7 (arrows, callouts, step counters + 4 new NEXTGEN types)
- **Status**: v1.0 Production Ready | v2.0 NEXTGEN Alpha (core features complete)

---

## Part 1: User Perspective - What the System Does

### The Problem
Creating professional tutorial videos is time-consuming and expensive. Instructors must:
1. Record raw footage
2. Manually identify key steps
3. Create and position visual guides (arrows, callouts, warnings)
4. Render and synchronize overlays with video
5. Iterate on feedback

**HOC V3 automates all of this.**

### The Solution: Two Modes

#### Mode 1: Standard (v1.0) - Template-Based
**User Experience:**
```bash
# User creates a task template (YAML file)
templates/cooking/pad_thai.yaml:
  - Define steps (prepare ingredients, heat wok, stir fry, etc.)
  - Specify objects to annotate (noodles, wok, shrimp, etc.)
  - Configure visual style (colors, fonts, positions)

# User runs annotation
$ video-annotator annotate cooking_demo.mp4 --template pad_thai

# System outputs professional annotated video
output.mp4 ← Same length, enhanced with arrows, callouts, step counters
```

**What the system does:**
1. ✅ Detects scene boundaries in the video
2. ✅ Finds objects with YOLO11 (tracks tools, ingredients, equipment)
3. ✅ Analyzes frames with Gemini 2.0 to understand when each step occurs
4. ✅ Generates animated arrows pointing to objects (Bézier curves with easing)
5. ✅ Adds text callouts explaining actions
6. ✅ Renders everything with GPU acceleration

**Cost**: ~$0.15 per 5-minute video (just Gemini API calls)
**Time**: ~10 minutes to process 5-minute video
**Quality**: ~85% annotation accuracy

---

#### Mode 2: NEXTGEN (v2.0 Alpha) - Zero-Template AI
**User Experience (No Templates Needed!):**
```bash
# User has ANY instructional video (no template required!)
$ video-annotator annotate repair_tutorial.mp4 --use-nextgen

# System outputs professional annotated video with:
# - Auto-detected steps
# - Next-step hints (appear 2-3s BEFORE action)
# - Pre-emptive safety warnings (alert BEFORE danger)
# - Skill level badges (beginner/intermediate/advanced)
# - Pro tips for advanced viewers
```

**What the NEXTGEN system does (3-pass refinement):**

**Pass 1: Discovery** (30s, ~$0.20)
- Analyzes video at 5 fps
- Automatically categorizes task (cooking, repair, education, DIY, fitness, crafts)
- Discovers 5-12 steps WITHOUT templates
- Identifies objects, actions, hazards
- Generates initial annotations

**Pass 2: Self-Critique** (20s, ~$0.15)
- Reviews Pass 1 output against actual video
- Fixes errors and fills gaps
- Refines step boundaries
- Validates object identifications
- Lower temperature (0.3) for rigorous review

**Pass 3: Predictive Intelligence** (25s, ~$0.20)
- Analyzes at 10 fps for dense understanding
- Looks ahead 2-3 seconds
- Generates next-step hints
- Creates pre-emptive safety warnings
- Auto-detects skill level (adjusts annotation density)
- Adds pro tips for advanced viewers
- Temporal reasoning with 10-frame sliding windows

**Confidence Filter**
- Scores each annotation (VLM=0.4, YOLO=0.3, temporal=0.2, position=0.1)
- Auto-approves ≥0.85 confidence
- Flags 0.70-0.85 for review
- Rejects <0.50 confidence

**Cost**: ~$0.50 per 5-minute video (3.3x more, higher quality)
**Time**: ~11 minutes for 5-minute video (mostly GPU rendering)
**Quality**: ~95% target annotation accuracy
**Coverage**: Works on ANY instructional video type

---

### What Users See: The Overlay Types

#### Standard Overlays (v1.0)
1. **Animated Arrows** - Smooth Bézier curves pointing to important objects
   - Example: Arrow appears, curves to the wok, pulses briefly
   - Smooth easing: ease-in-out cubic for natural motion

2. **Callout Boxes** - Text explanations in styled boxes
   - Example: "Soak noodles in warm water for 10 minutes"
   - Styles: rounded rectangles with drop shadows

3. **Step Counters** - Progress indicators
   - Example: "Step 1 of 4" in corner of screen
   - Updates at each step boundary

#### NEXTGEN Overlays (v2.0)
4. **Next-Step Hints** - Predictive guidance
   - Example: "Next: Flip the pancake" appears 2s BEFORE spatula flips it
   - Clock icon + subtle animation
   - Helps viewers prepare for what's coming

5. **Pre-emptive Warnings** - Safety alerts BEFORE danger
   - Example: "⚠️ Hot pan - 3s" appears 3 seconds BEFORE hand touches pan
   - Pulsing animation (faster for critical hazards)
   - Types: 🔥 hot surfaces, 🔪 sharp objects, ⚡ electrical, ☣️ chemical, ⚠️ heavy

6. **Skill Indicators** - Difficulty badges
   - Example: "⭐⭐⭐ Intermediate technique"
   - Shows 1-5 stars based on detected difficulty
   - Helps viewers gauge if step matches their skill level

7. **Technique Highlights** - Pro tips (for intermediate/advanced only)
   - Example: "Pro tip: Wrist flip technique ensures even coating"
   - Only shown to advanced viewers (adaptive difficulty)
   - Minimal style - doesn't distract beginners

---

## Part 2: Technical Architecture

### 5-Stage Pipeline Architecture

```
INPUT VIDEO
    ↓
[STAGE 1] Scene Analysis
    • Detect scene boundaries with PySceneDetect
    • Extract keyframes at scene changes
    • Output: scenes.json with timestamps
    ↓
[STAGE 2] Object Detection
    • Run YOLO11 on every frame
    • Track objects with IoU matching
    • Smooth trajectories with One Euro Filter
    • Output: detections.json with bboxes and IDs
    ↓
[STAGE 3a] Visual Understanding (STANDARD MODE)
    • Sample frames at 1 fps
    • Match to template (YAML predefined)
    • Single Gemini 2.0 call
    • Output: annotations.json
    
    [OR - STAGE 3b] (NEXTGEN MODE)
    • Pass 1: Discovery (5 fps, zero-template)
    • Pass 2: Self-Critique (5 fps, lower temp)
    • Pass 3: Predictive (10 fps, look-ahead)
    • Confidence Filter (0.7 threshold)
    • Output: pass1_draft.json, pass2_refined.json,
             pass3_final.json, approved_annotations.json
    ↓
[STAGE 4] Overlay Generation
    • Create PNG sequences for each overlay
    • Types: arrows, callouts, step counters, hints, warnings, etc.
    • Bézier curves, text rendering, animations
    • Output: overlay_manifest.json + PNG directories
    ↓
[STAGE 5] Enhanced Rendering
    • Multi-layer FFmpeg composition
    • GPU acceleration (h264_nvenc NVIDIA NVENC)
    • Burn overlays into video at appropriate timestamps
    • Output: Final annotated MP4 video
```

### Data Flow Diagram

```
Video File
    ├─→ Stage 1 (Scene Analysis)
    │       Output: scenes.json
    │           {
    │             "total_scenes": 8,
    │             "scenes": [
    │               {"start_frame": 0, "end_frame": 450},
    │               {"start_frame": 451, "end_frame": 900},
    │               ...
    │             ]
    │           }
    │
    ├─→ Stage 2 (Object Detection)
    │       Output: detections.json
    │           {
    │             "detections": [
    │               {
    │                 "frame": 100,
    │                 "objects": [
    │                   {
    │                     "class": "wok",
    │                     "bbox": [100, 150, 300, 400],
    │                     "confidence": 0.94,
    │                     "track_id": 5
    │                   }
    │                 ]
    │               }
    │             ]
    │           }
    │
    ├─→ Stage 3a/3b (AI Understanding) 
    │       Input: scenes.json, detections.json, video frames
    │       STANDARD: annotations.json (single pass)
    │       NEXTGEN: 
    │           pass1_draft.json
    │           pass2_refined.json
    │           pass3_final.json
    │           approved_annotations.json
    │           rejected_annotations.json
    │
    ├─→ Stage 4 (Overlay Generation)
    │       Output: overlay_manifest.json
    │           {
    │             "overlay_tracks": {
    │               "arrow_1": {
    │                 "type": "arrow",
    │                 "frames": 450-550,
    │                 "png_dir": "overlays/arrow_1",
    │                 "properties": {...}
    │               },
    │               "callout_1": {...},
    │               "next_step_hint_1": {...},
    │               "warning_1": {...}
    │             }
    │           }
    │
    └─→ Stage 5 (Rendering)
            Output: annotated_video.mp4
```

---

### Module Organization (38 Python Files)

#### 1. Pipeline Stages (5 files, ~3,600 lines)
```
pipeline/
├── stage1_scene_analysis.py (364 lines)
│   └── SceneAnalyzer: Detects scene boundaries, extracts keyframes
├── stage2_detection.py (611 lines)
│   └── ObjectDetectionPipeline: YOLO11 tracking with smoothing
├── stage3_understanding.py (628 lines)
│   └── VisualUnderstandingPipeline: Template-based single-pass
├── stage3_understanding_nextgen.py (627 lines)
│   └── NextGenUnderstandingPipeline: 3-pass iterative refinement
├── stage4_overlay_gen.py (1,605 lines)
│   └── OverlayGenerationPipeline: Creates all overlay types
└── stage5_enhanced_rendering.py (496 lines)
    └── EnhancedVideoRenderer: FFmpeg GPU-accelerated composition
```

#### 2. AI Models (4 files, ~1,200 lines)
```
models/
├── gemini_client.py (~350 lines)
│   └── GeminiClient: Gemini 2.5 Flash API wrapper
│       • Multimodal analysis (frames/images)
│       • Thinking mode support
│       • Retry logic with exponential backoff
│
├── gemini_iterative.py (~450 lines)
│   └── IterativeRefinementOrchestrator: 3-pass orchestrator
│       • _pass1_discovery(): Zero-template task discovery
│       • _pass2_critique(): Self-review and refinement
│       • _pass3_predictive(): Look-ahead with adaptive difficulty
│       • Checkpoint management
│
├── yolo_detector.py (~400 lines)
│   └── YOLODetector: YOLO11 object detection wrapper
│       • Frame-by-frame detection
│       • Track ID assignment
│       • Confidence scoring
│
└── (future optical flow module)
```

#### 3. Intelligence Modules (6 files, ~145 lines total)
New NEXTGEN AI reasoning modules:
```
intelligence/
├── task_discovery.py (268 lines)
│   └── discover_task_structure(): Zero-template task understanding
│       • Pydantic models: TaskStructure, DiscoveredStep, DiscoveredObject
│       • Chain-of-thought prompting (2,682 characters)
│       • Task categorization (cooking, repair, education, DIY, etc.)
│       • Step decomposition (5-12 steps auto-detected)
│
├── temporal_reasoning.py (588 lines)
│   └── analyze_video_temporal_sequence(): Multi-frame context analysis
│       • Sliding window: 10 frames, 5-frame overlap
│       • Temporal divisions: past (0-3), present (4-6), future (7-9)
│       • Predicts next action, analyzes causality, assesses risk
│       • Skill level detection per window (1-5 scale)
│
├── predictive.py (680 lines)
│   └── predict_future_events(): Generates predictive overlays
│       • Next-step hints (2-3s before action)
│       • Pre-emptive warnings (before danger)
│       • Error prevention (detect mistakes being set up)
│       • Progress estimation (time remaining)
│
├── adaptive_difficulty.py (686 lines)
│   └── detect_difficulty_level(): Auto-detects skill level
│       • Video pace analysis (seconds per step)
│       • Tool complexity scoring (0-1 scale)
│       • Technique sophistication (basic to advanced)
│       • Returns difficulty profile + annotation strategy
│
├── confidence.py (610 lines)
│   └── calculate_annotation_confidence(): Multi-factor scoring
│       • Weights: VLM=0.4, YOLO=0.3, temporal=0.2, position=0.1
│       • Thresholds: approve≥0.85, review 0.70-0.85, reject<0.50
│       • Position accuracy via IoU with detected objects
│       • Temporal consistency across frames
│
└── __init__.py (644 lines)
    └── Exports all intelligence modules
```

#### 4. Overlay Generators (6 files, ~2,100 lines)
```
overlays/
├── arrows.py (622 lines)
│   └── ArrowGenerator: Animated arrows with Bézier curves
│       • Smooth easing (ease-in, ease-out, linear)
│       • Customizable colors, widths, arrowhead size
│       • Optional text labels
│
├── callouts.py (555 lines)
│   └── CalloutGenerator: Styled text callout boxes
│       • Styles: rounded_rectangle, speech_bubble, minimal
│       • Drop shadows, custom positioning
│       • Fade animations
│
├── next_step_hints.py (642 lines)
│   └── NextStepHintGenerator: "Next: [action]" overlay
│       • Clock icon + text
│       • Subtle fade-in/out animations
│       • Positioned at top of screen
│
├── preemptive_warnings.py (719 lines)
│   └── PreemptiveWarningGenerator: "⚠️ Hot pan - 3s" warnings
│       • 6 hazard types with emoji: 🔥🔪⚡☣️⚠️
│       • 4 severity levels with pulsing intensity
│       • Countdown timer (displays remaining seconds)
│       • Center-screen positioning
│
├── skill_indicators.py (561 lines)
│   └── SkillIndicatorGenerator: Difficulty badges (1-5 stars)
│       • Color-coded by difficulty
│       • Geometric star rendering
│       • Corner positioning
│
└── technique_highlights.py (782 lines)
    └── TechniqueHighlightGenerator: Pro tips for advanced users
        • Accent bar design
        • Auto-hides for beginners
        • Text wrapping for long tips
```

#### 5. Template System (2 files, ~480 lines)
Standard mode only:
```
templates/
├── base.py (481 lines)
│   └── TaskTemplate Pydantic models
│       • Defines template YAML structure
│       • Steps, objects, visual styling
│
└── loader.py (433 lines)
    └── TemplateRegistry: Load and cache templates
        • Scans cooking/, repair/ directories
        • Validates YAML files
        • Caches loaded templates
```

#### 6. Utilities (7 files, ~2,400 lines)
```
utils/
├── video_io.py (515 lines)
│   • get_video_info(): Metadata extraction
│   • VideoReader: Frame iteration
│   • extract_keyframes(): Sample frames at specified rates
│
├── smoothing.py (440 lines)
│   • OneEuroFilter: Smooth noisy object trajectories
│   • Reduces bbox jitter from YOLO detection
│
├── debug_viz.py (1,491 lines)
│   • DebugVisualizer: Comprehensive debug outputs
│   • create_debug_video(): Shows detections, bboxes, IDs
│   • visualize_gemini_analysis(): VLM decisions on keyframes
│   • generate_html_report(): Interactive pipeline report
│   • create_comprehensive_debug_video(): All data layers
│
├── gemini_cache.py (448 lines)
│   • GeminiCache: Response caching to reduce API costs
│   • Supports multiple cache types (temporal, pass1, pass2)
│   • Serialization with JSON
│
├── log_config.py (282 lines)
│   • setup_logging(): Loguru configuration
│   • File + console logging with colors
│
├── overlay_layout.py (325 lines)
│   • Position management for overlays
│   • Collision detection (avoid overlapping)
│
└── __init__.py (32 lines)
    └── Package exports
```

#### 7. CLI & Main (1 file, ~520 lines)
```
cli.py (520 lines)
└── Typer CLI with 3 commands:
    • annotate: Main pipeline (dual-mode: standard + NEXTGEN)
    • list-templates: Show available templates
    • version: Show version info
    └── Integrated features:
        • GEMINI_API_KEY management
        • Work directory management
        • Cache control (--cache, --no-cache, --clear-cache)
        • Debug mode (--debug for comprehensive outputs)
        • NEXTGEN mode (--use-nextgen flag)
```

---

## Part 3: How Data Flows Through the System

### Standard Mode (v1.0) Flow

```
User Input:
  • Video: cooking_demo.mp4
  • Template: pad_thai
  • API Key: GEMINI_API_KEY

Stage 1: Scene Analysis
  Input: cooking_demo.mp4
  Process:
    1. Get video metadata (fps, duration, resolution)
    2. Run PySceneDetect (AdaptiveDetector algorithm)
    3. Find scene boundaries (cuts/transitions)
    4. Extract keyframes at scene changes
  Output: cooking_demo_scenes.json
    {
      "total_scenes": 8,
      "scenes": [
        {"start_frame": 0, "end_frame": 450, "keyframe_index": 0},
        {"start_frame": 451, "end_frame": 900, "keyframe_index": 50},
        ...
      ]
    }

Stage 2: Object Detection
  Input: cooking_demo.mp4 + scenes.json
  Process:
    1. Initialize YOLO11 model (CPU or GPU)
    2. For each frame:
       a. Run YOLO inference
       b. Extract bounding boxes + class names
       c. Track objects with IoU matching (Hungarian algorithm)
       d. Assign/maintain track IDs across frames
       e. Apply One Euro Filter to smooth trajectories
    3. Store detections with frame number, class, bbox, confidence
  Output: cooking_demo_detections.json
    {
      "total_frames": 1200,
      "detections": [
        {
          "frame": 0,
          "objects": [
            {
              "class": "bowl",
              "bbox": [100, 150, 300, 400],
              "confidence": 0.94,
              "track_id": 1
            },
            {
              "class": "cutting_board",
              "bbox": [400, 100, 700, 500],
              "confidence": 0.89,
              "track_id": 2
            }
          ]
        },
        ...
      ]
    }

Stage 3a: Visual Understanding (Standard Mode)
  Input: 
    • Video: cooking_demo.mp4
    • Scenes: cooking_demo_scenes.json (extracts keyframes)
    • Detections: cooking_demo_detections.json
    • Template: pad_thai.yaml
      {
        name: "Pad Thai Recipe",
        steps: [
          {id: 1, title: "Prepare ingredients", objects: ["rice noodles", "shrimp"]},
          {id: 2, title: "Heat oil in wok", objects: ["wok", "oil"]},
          ...
        ]
      }
  
  Process:
    1. Load template (defines expected steps + objects)
    2. Sample keyframes at 1 fps
    3. Build prompt: "These are frames from a pad_thai video. 
                      Template says steps are: [list]. 
                      Objects detected are: [list].
                      At which frames do each steps occur?"
    4. Call Gemini 2.0 Flash API (single pass)
    5. Parse response: "Step 1: frames 0-450, Step 2: frames 451-600, ..."
    6. Assign confidence scores to annotations
  
  Output: cooking_demo_annotations.json
    {
      "annotations": [
        {
          "step_id": 1,
          "step_name": "Prepare ingredients",
          "frame_start": 0,
          "frame_end": 450,
          "objects": ["rice noodles", "shrimp"],
          "suggested_overlays": [
            {
              "type": "arrow",
              "target": "rice noodles",
              "frame": 50,
              "label": "Soak noodles"
            },
            {
              "type": "callout",
              "frame": 100,
              "label": "Devein shrimp"
            }
          ]
        }
      ]
    }
  
  Cost: ~$0.15 per 5-min video (Gemini 2.0)
  Time: ~30-60 seconds

Stage 4: Overlay Generation
  Input: 
    • Video: cooking_demo.mp4 (to get dimensions, fps)
    • Annotations: cooking_demo_annotations.json
    • Detections: cooking_demo_detections.json
  
  Process (for each annotation):
    1. Determine overlay type (arrow, callout, etc.)
    2. For arrow overlay:
       a. Get start position: center of detected object bbox
       b. Get end position: where arrow should point
       c. Generate Bézier curve path
       d. Create PNG sequence (30 frames for 1-second arrow)
       e. Apply easing function (ease-in-out cubic)
       f. Save to overlays/arrow_1/, overlays/arrow_2/, etc.
    3. For callout overlay:
       a. Render text with PIL
       b. Apply style (rounded rectangle, shadow, alpha)
       c. Create PNG sequence with fade-in/out
       d. Save to overlays/callout_1/, etc.
  
  Output: overlay_manifest.json
    {
      "video_fps": 30.0,
      "video_dimensions": [1920, 1080],
      "overlay_tracks": {
        "arrow_1": {
          "type": "arrow",
          "frame_start": 50,
          "frame_end": 150,
          "png_dir": "overlays/arrow_1",
          "properties": {
            "start_pos": [150, 200],
            "end_pos": [300, 350],
            "color": "#FF6B6B",
            "animation": "ease-in-out-cubic"
          }
        },
        "callout_1": {
          "type": "callout",
          "frame_start": 100,
          "frame_end": 200,
          "png_dir": "overlays/callout_1",
          "properties": {
            "text": "Soak noodles",
            "position": [100, 50],
            "style": "rounded_rectangle"
          }
        }
      }
    }
  
  Time: ~30-60 seconds
  Storage: PNG directories (~500MB per 5-min video temp)

Stage 5: Enhanced Rendering
  Input:
    • Video: cooking_demo.mp4
    • Overlay Manifest: overlay_manifest.json
    • Overlay PNGs: overlays/arrow_1/, overlays/callout_1/, etc.
  
  Process:
    1. For each frame in video:
       a. Read frame from video
       b. Check if any overlays should be visible at this frame
       c. Load corresponding PNG overlay(s)
       d. Composite overlay onto frame (alpha blending)
       e. Write composited frame to output video
    2. Use FFmpeg with NVIDIA h264_nvenc for GPU acceleration
  
  Output: output.mp4
    • Same resolution as input
    • 12-15 Mbps bitrate (visually lossless)
    • Duration: same as input
    • Contains all overlays burned in
  
  Time: ~2-3 minutes for 5-min video (GPU-accelerated)

Total Pipeline Time: ~10 minutes
Total Cost: ~$0.15 (just API calls)
```

---

### NEXTGEN Mode (v2.0) Flow

```
User Input:
  • Video: repair_tutorial.mp4
  • Flag: --use-nextgen (no template needed!)
  • API Key: GEMINI_API_KEY

Stage 1-2: Same as Standard Mode (Scene + Detection)
  Output: repair_tutorial_scenes.json
          repair_tutorial_detections.json

Stage 3b: Visual Understanding (NEXTGEN Mode - 3 Passes)
  
  PASS 1: DISCOVERY (30s, ~$0.20)
  ================================
  Input: repair_tutorial.mp4, detections
  
  Process:
    1. Sample frames at 5 fps (30 frames for 5-min video)
    2. Build discovery prompt (chain-of-thought):
       "Analyze this video WITHOUT templates. 
        What is being taught?
        Decompose into 5-12 steps.
        Identify objects and hazards.
        What's the overall difficulty?"
    3. Call Gemini 2.5 Flash with thinking mode
    4. Parse response: structured task discovery
    5. Save checkpoint: pass1_draft.json
  
  Output: pass1_draft.json
    {
      "task": {
        "name": "Repair Coffee Machine",
        "category": "repair",
        "overall_difficulty": "intermediate",
        "goal": "Replace water pump in coffee machine"
      },
      "steps": [
        {
          "step_id": 1,
          "name": "Unplug machine and remove water tank",
          "start_frame": 0,
          "end_frame": 150,
          "difficulty": 2,
          "objects": ["water tank", "power cord"],
          "hazards": ["electrical"],
          "confidence": 0.92
        },
        ...12 steps total
      ],
      "pass_duration_seconds": 30,
      "cost_estimate": 0.20
    }
  
  PASS 2: SELF-CRITIQUE (20s, ~$0.15)
  ===================================
  Input: 
    • repair_tutorial.mp4
    • pass1_draft.json (Pass 1 output)
  
  Process:
    1. Sample same frames at 5 fps (for consistency)
    2. Build critique prompt:
       "Review your previous analysis:
        {pass1_draft.json}
        
        Check against video:
        - Accuracy: Are frame ranges correct? Are objects right?
        - Completeness: Did you miss any steps? Any hazards?
        - Quality: Are confidence scores realistic?
        
        What should be fixed?"
    3. Call Gemini 2.5 (LOWER temperature=0.3 for rigorous review)
    4. Parse improvements: what was refined?
    5. Save checkpoints:
       - pass2_refined.json (improved structure)
       - pass2_improvements.json (what changed)
  
  Output: pass2_refined.json
    {
      "revised_structure": {
        "task": {...same as pass1 or refined...},
        "steps": [...improved steps, corrected boundaries...],
      },
      "improvements": [
        {
          "category": "accuracy",
          "description": "Corrected step 3 boundary from frame 600 to frame 580"
        },
        {
          "category": "completeness",
          "description": "Added missing hazard: 'sharp screw edges' in step 5"
        }
      ],
      "pass_duration_seconds": 20,
      "cost_estimate": 0.15
    }
  
  PASS 3: PREDICTIVE + ADAPTIVE (25s, ~$0.20)
  ==========================================
  Input:
    • repair_tutorial.mp4
    • pass2_refined.json (refined structure)
  
  Process:
    1. Sample frames at 10 fps (DENSE sampling for prediction)
    2. Run temporal reasoning:
       • Sliding windows: 10 frames each, 5-frame overlap
       • For each window:
         - What's happening NOW? (frames 4-6)
         - What WILL happen NEXT? (frames 7-9)
         - What CAUSED this? (frames 0-3)
         - What are the RISKS?
       • Output: temporal analysis with predictions + hazards
    3. Build predictive prompt:
       "Add predictive intelligence:
        {pass2_refined.json} + {temporal_analysis}
        
        Generate:
        1. Next-step hints (appear 2-3s before action)
        2. Pre-emptive warnings (alert BEFORE danger)
        3. Error prevention (detect mistakes being set up)
        4. Adaptive difficulty (beginner/intermediate/advanced)
        5. Technique highlights (pro tips for advanced)
        
        Adjust annotation density based on detected skill level."
    4. Call Gemini 2.5 (temperature=0.4)
    5. Detect overall difficulty level:
       • Video pace (seconds per step)
       • Tool complexity (basic vs specialized)
       • Technique sophistication (basic vs advanced)
       • Returns: beginner/intermediate/advanced
    6. Generate overlay strategy:
       • Beginner: dense annotations, all warnings, detailed labels
       • Intermediate: moderate annotations, major warnings
       • Advanced: minimal annotations, pro tips only
    7. Save checkpoints:
       - pass3_final.json (final structure + predictions)
       - pass3_temporal_analysis.json (motion analysis)
  
  Output: pass3_final.json
    {
      "final_structure": {...complete task structure...},
      "predictive_overlays": [
        {
          "type": "next_step_hint",
          "trigger_frame": 140,
          "action_frame": 150,
          "message": "Next: Remove the old pump",
          "confidence": 0.91
        },
        {
          "type": "preemptive_warning",
          "trigger_frame": 280,
          "danger_frame": 350,
          "hazard_type": "sharp",
          "message": "⚠️ Sharp screw edges - 2.3s",
          "confidence": 0.88
        },
        ...more overlays...
      ],
      "adaptive_strategy": {
        "detected_skill_level": "intermediate",
        "annotation_density": "medium",
        "show_all_safety_warnings": false,
        "show_technique_highlights": true
      },
      "pass_duration_seconds": 25,
      "cost_estimate": 0.20
    }
  
  CONFIDENCE FILTER (automatic)
  =============================
  Input: pass3_final.json
  
  Process:
    For each annotation/overlay:
      • Calculate confidence score:
        score = 0.4*vlm_conf + 0.3*yolo_conf + 0.2*temporal_cons + 0.1*position_iou
      
      • Decision:
        if score ≥ 0.85:  APPROVE (auto-render)
        if 0.70 ≤ score < 0.85:  FLAG FOR REVIEW
        if score < 0.50:  REJECT (don't render)
  
  Output:
    • approved_annotations.json (ready to render)
    • rejected_annotations.json (skipped, logged)
  
  Total Pass 3 Time: 25s
  Total Pass 3 Cost: ~$0.20

Total Stage 3 NEXTGEN Time: 75s (30+20+25)
Total Stage 3 NEXTGEN Cost: ~$0.55 (0.20+0.15+0.20)

Checkpoints Saved:
  • pass1_draft.json
  • pass2_refined.json
  • pass2_improvements.json
  • pass3_final.json
  • pass3_temporal_analysis.json
  • approved_annotations.json
  • rejected_annotations.json
  • pipeline_summary.json

Stages 4-5: Same as Standard Mode
  • Stage 4 recognizes new overlay types (hints, warnings, skill_indicators, technique_highlights)
  • Stage 5 renders everything into output.mp4

Total NEXTGEN Pipeline Time: ~11 minutes
Total Cost: ~$0.50
Quality: ~95% target
Coverage: Works on ANY instructional video
```

---

## Part 4: VLM Integration - How Gemini Understands Videos

### Gemini Client Architecture

```python
class GeminiClient:
    """Wrapper around google-generativeai library"""
    
    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-2.5-flash",  # Upgraded from 2.0
        use_thinking_mode: bool = True,
        thinking_budget: int = 4096
    ):
        # Connects to Gemini 2.5 Flash with thinking mode enabled
        # Thinking budget: how many tokens model can use for internal reasoning
        # Higher budget = more thorough analysis (max typically 10,000)
    
    async def analyze_multimodal(
        self,
        frames: List[np.ndarray],  # Video frames or images
        prompt: str,                # Chain-of-thought reasoning prompt
        temperature: float = 0.7    # Creativity level (0.0=deterministic, 1.0=creative)
    ) -> dict:
        """
        Send frames + prompt to Gemini.
        Returns: Parsed JSON response with structure matching prompt expectations.
        
        Behind the scenes:
        1. Encode frames to base64 JPEG
        2. Build multimodal message: [text, image, image, image, ...]
        3. Call Gemini with response_mime_type="application/json"
        4. If thinking_mode enabled: Gemini spends time reasoning (shows in logs)
        5. Parse response as JSON
        6. Return structured data
        """
```

### Prompting Strategy: Chain-of-Thought

Each pass uses a carefully designed prompt that guides Gemini's reasoning:

#### Pass 1: Discovery Prompt (2,682 characters)

```
You are analyzing an instructional video WITHOUT any predefined template.

CRITICAL ANALYSIS INSTRUCTIONS:
1. IDENTIFY THE TASK
   - What is being taught?
   - What is the end goal?
   - Category: cooking, repair, education, DIY, fitness, etc.

2. DECOMPOSE INTO STEPS
   - Break into 5-12 logical phases
   - For each step:
     * What action is performed?
     * What objects are used?
     * Which frames does it span?
     * Difficulty: 1-5 stars
     * What could go wrong?

3. ANALYZE AUDIENCE
   - Target skill level?
   - Video pace?
   - Annotation density needed?

4. SUGGEST ANNOTATIONS
   - Where should arrows point?
   - Which steps need warnings?
   - What explanations are needed?

OUTPUT: Valid JSON matching TaskStructure schema

THINK STEP BY STEP. Show your reasoning.
```

**Why this works:**
- Gemini is guided through specific reasoning steps
- Chain-of-thought helps avoid hallucination
- Clear JSON schema ensures parseable output
- Temperature=0.7 allows some creativity in task interpretation

#### Pass 2: Critique Prompt (6,272 characters)

```
Review your previous analysis:
{previous_pass1_output_as_json}

VERIFY AGAINST VIDEO:
1. ACCURACY
   - Are frame ranges correct?
   - Did I correctly identify objects?
   - Are step boundaries accurate?

2. COMPLETENESS
   - Did I miss any critical steps?
   - Are all hazards identified?
   - Did I miss important objects?

3. QUALITY
   - Are confidence scores realistic?
   - Are step boundaries logical?
   - Is difficulty assessment appropriate?

4. IMPROVEMENTS
   - What should be fixed?
   - Where should annotations be added/removed?
   - Any timing issues?

OUTPUT: JSON with revised_structure and improvements list

BE HONEST ABOUT MISTAKES.
```

**Why this works:**
- Gemini reviews its own output (self-critique)
- Forced to validate against actual video
- Temperature=0.3 (lower) makes it more critical
- Improves accuracy ~10% over single pass

#### Pass 3: Predictive Prompt (8,837 characters)

```
Add predictive intelligence to final annotations:
{pass2_refined_json}
{temporal_motion_analysis}

PREDICT FUTURE:
1. NEXT-STEP HINTS
   - What happens 2-3 seconds AFTER current action?
   - When should "Next: [action]" appear?
   - Which frames?

2. PRE-EMPTIVE WARNINGS
   - What dangers are approaching?
   - When should warnings appear (2-3s BEFORE danger)?
   - What type: 🔥 hot, 🔪 sharp, ⚡ electrical, etc.?

3. ADAPTIVE DIFFICULTY
   - Beginner: dense annotations, detailed labels
   - Intermediate: moderate, major warnings
   - Advanced: minimal, pro tips only

4. TECHNIQUE HIGHLIGHTS
   - Pro tips for advanced viewers
   - Why is this technique effective?
   - Professional benchmark?

OUTPUT: JSON with predictive_overlays and adaptive_strategy

This is the final pass. Make it excellent.
```

**Why this works:**
- Motion analysis provides temporal context
- Prompts for PREDICTIVE (not reactive) annotations
- Adaptive filtering makes content relevant to viewers
- Temperature=0.4 balances creativity with accuracy

---

## Part 5: Key Technical Insights

### 1. Object Tracking Pipeline

**Problem**: YOLO detects objects in each frame independently, but we need to know which object is which across frames (track IDs).

**Solution**: IoU (Intersection over Union) based tracking:

```python
# For each frame:
current_detections = yolo(frame)  # E.g., [bowl, wok, knife]

# Match to previous frame's objects
for detection in current_detections:
    best_match = find_highest_iou_match(detection, previous_detections)
    if iou > 0.5:
        detection.track_id = best_match.track_id  # Same object
    else:
        detection.track_id = new_id()  # New object

# Smooth trajectories with One Euro Filter
smoothed_bbox = one_euro_filter(detection.bbox)
```

**Result**: Each object has consistent ID across entire video, with smooth bounding boxes.

### 2. Overlay Animation: Bézier Curves

**Problem**: Static overlays are boring. How do we animate arrows naturally?

**Solution**: Bézier curves with easing functions:

```python
# Define path from point A to point B
start_pos = (100, 100)  # Source (object center)
end_pos = (400, 300)    # Destination (where arrow points)

# Create Bézier curve with control points
control_point_1 = (150, 50)   # Curve upward
control_point_2 = (350, 400)  # Curve downward

# Sample curve at 30 frames (1-second animation @ 30fps)
for frame in range(30):
    t = frame / 30.0  # 0.0 to 1.0
    
    # Apply easing: slow at start, fast in middle, slow at end
    t_eased = ease_in_out_cubic(t)
    
    # Calculate point on Bézier curve
    point = cubic_bezier(start_pos, control_point_1, control_point_2, end_pos, t_eased)
    
    # Draw arrow from previous point to current point
    draw_arrow(frame_image, prev_point, point, color="#FF6B6B")
    
    # Save as PNG
    frame_image.save(f"arrow_1/frame_{frame:04d}.png")
```

**Result**: Smooth, natural-looking animated arrows.

### 3. Multi-Factor Confidence Scoring

**Problem**: How do we know which annotations to trust?

**Solution**: Aggregate multiple signals:

```python
def calculate_confidence(annotation):
    # Signal 1: VLM says this is at frame 500 (confidence 0.92)
    vlm_confidence = 0.92
    
    # Signal 2: YOLO detected object here with 0.85 confidence
    yolo_confidence = 0.85
    
    # Signal 3: Object appears in 5 consecutive frames (stable)
    temporal_consistency = 0.95
    
    # Signal 4: Annotation's bbox overlaps 70% with detected object (IoU=0.70)
    position_accuracy = 0.70
    
    # Weighted aggregate (VLM most important):
    overall = (
        0.4 * vlm_confidence +   # VLM understanding: 40%
        0.3 * yolo_confidence +  # Object detection: 30%
        0.2 * temporal_consistency +  # Temporal stability: 20%
        0.1 * position_accuracy   # Spatial accuracy: 10%
    )
    
    return overall  # 0.0 to 1.0
```

**Result**: Robust confidence scores that account for multiple error sources.

### 4. Adaptive Difficulty: Video Pace Analysis

**Problem**: A pro-level repair video might have 3 complex steps in 10 minutes. A beginner video might have 12 simple steps. How do we annotate appropriately?

**Solution**: Analyze video pace:

```python
def detect_difficulty_level(task_structure, video_duration_seconds):
    # Calculate video pace
    num_steps = len(task_structure.steps)
    seconds_per_step = video_duration_seconds / num_steps
    
    # Scores:
    # < 20 sec/step → fast, advanced
    # 20-60 sec/step → moderate, intermediate
    # > 60 sec/step → slow, beginner
    
    if seconds_per_step < 20:
        pace_score = 5.0  # Advanced
    elif seconds_per_step < 60:
        pace_score = 3.0  # Intermediate
    else:
        pace_score = 1.0  # Beginner
    
    # Also analyze tool complexity, technique sophistication
    
    # Result: skill_level + annotation_strategy
    return {
        "skill_level": "intermediate",
        "annotation_density": "medium",
        "arrows_per_step": 1.5,
        "callouts_per_minute": 2.5,
        "show_technique_highlights": True
    }
```

**Result**: Beginner videos get dense, detailed overlays. Advanced videos get minimal overlays with pro tips.

---

## Part 6: Recent Git Activity & Current State

### Latest Commits

```
a41e63c - attempt to fix vlm overlays + give vlms recommendations throughout the entire video
9c5802d - before updating caching
44e4bef - Fix bug: Remove invalid template_name parameter
e8a3fe5 - Complete Phase 5: Integration, Testing & Documentation
2188f23 - Create comprehensive README documentation
```

### What's Changed Recently

**Most Recent Commit (a41e63c)**: 
- Working on VLM overlay generation
- Providing VLM recommendations throughout entire video (not just key frames)
- Indicates work on improving overlay placement and timing

**Pre-existing Files** (untracked):
- `3BANNER_VLM_CAPTION_IMPLEMENTATION_EVIDENCE.md` - Evidence of caption/banner work
- `BANNER_REDESIGN_EVIDENCE.md` - Banner redesign work
- `CAPTION_SYSTEM_EVIDENCE.md` - Caption system implementation
- `IMPLEMENTATION_SUMMARY.md` - Overall implementation summary

### Current State

**Production Ready (v1.0)**:
- ✅ 5-stage pipeline complete
- ✅ All 10 integration tests passing
- ✅ CLI fully functional
- ✅ Debug visualizations working

**NEXTGEN Alpha (v2.0)**:
- ✅ 74/74 validation tests PASSED
- ✅ 3-pass iterative refinement complete
- ✅ All 5 intelligence modules working
- ✅ 4 new overlay types integrated (hints, warnings, skill indicators, technique highlights)
- ✅ Adaptive difficulty detection complete
- ✅ CLI flag (--use-nextgen) implemented
- ⏳ End-to-end testing in progress

---

## Part 7: How All Pieces Fit Together

### User Journey: Standard Mode

```
User creates template (YAML):
  └─ defines: steps, objects, visual style

User runs CLI:
  $ video-annotator annotate cooking.mp4 --template pad_thai
  
CLI passes to pipeline:
  ├─ Stage 1: SceneAnalyzer
  │   └─ Output: scenes.json
  │
  ├─ Stage 2: ObjectDetectionPipeline
  │   ├─ Imports: YOLODetector
  │   ├─ Imports: OneEuroFilter (smoothing.py)
  │   └─ Output: detections.json
  │
  ├─ Stage 3: VisualUnderstandingPipeline
  │   ├─ Imports: TemplateRegistry (loads pad_thai.yaml)
  │   ├─ Imports: GeminiClient (API calls)
  │   └─ Output: annotations.json (maps frames to template steps)
  │
  ├─ Stage 4: OverlayGenerationPipeline
  │   ├─ Imports: ArrowGenerator
  │   ├─ Imports: CalloutGenerator
  │   └─ Output: overlay_manifest.json + PNG directories
  │
  └─ Stage 5: EnhancedVideoRenderer
      ├─ Imports: FFmpeg bindings
      └─ Output: output.mp4 (final video with overlays)

User gets annotated video with arrows, callouts, step counters
```

### User Journey: NEXTGEN Mode

```
User has any video (no template needed!):
  $ video-annotator annotate repair.mp4 --use-nextgen

CLI passes to pipeline:
  ├─ Stage 1-2: Same (scenes + detections)
  │
  ├─ Stage 3: NextGenUnderstandingPipeline
  │   └─ Imports: IterativeRefinementOrchestrator
  │       ├─ Pass 1: TaskDiscovery module
  │       │   └─ Output: pass1_draft.json
  │       ├─ Pass 2: Self-critique of Pass 1
  │       │   └─ Output: pass2_refined.json
  │       ├─ Pass 3: PredictiveAnalysis + AdaptiveDifficulty
  │       │   ├─ Imports: TemporalReasoning
  │       │   ├─ Imports: Predictive
  │       │   ├─ Imports: AdaptiveDifficulty
  │       │   └─ Output: pass3_final.json
  │       └─ Confidence filter (via confidence.py)
  │           └─ Output: approved_annotations.json
  │
  ├─ Stage 4: OverlayGenerationPipeline
  │   ├─ Imports: NextStepHintGenerator (new)
  │   ├─ Imports: PreemptiveWarningGenerator (new)
  │   ├─ Imports: SkillIndicatorGenerator (new)
  │   ├─ Imports: TechniqueHighlightGenerator (new)
  │   ├─ Imports: ArrowGenerator, CalloutGenerator (original)
  │   └─ Output: overlay_manifest.json with 7 overlay types
  │
  └─ Stage 5: EnhancedVideoRenderer
      └─ Output: output.mp4 (with predictive overlays)

User gets professional video with:
  - Next-step hints (appearing 2-3s before action)
  - Pre-emptive warnings (alerting before danger)
  - Skill indicators (difficulty badges)
  - Technique highlights (pro tips for advanced users)
  - Adaptive density (customized for skill level)
```

---

## Part 8: Key Innovation - 3-Pass Iterative Refinement

### Why 3 Passes?

**Pass 1: Discovery**
- VLM sees video, figures out task from scratch
- No templates, no prior knowledge
- Fast, initial understanding
- ~30s, ~$0.20

**Pass 2: Self-Critique** (Why not skip this?)
- VLM reviews its own output
- Catches errors, fills gaps
- Validates against actual video
- ~20s, ~$0.15
- Improves accuracy ~10%

**Pass 3: Predictive** (Why add a third pass?)
- VLM now has refined structure from Pass 2
- Adds look-ahead analysis (what happens next)
- Generates safety warnings before danger
- Adapts to detected skill level
- ~25s, ~$0.20
- Increases quality from 85% → 95%

**Total Cost**: ~$0.50 for 3x quality improvement
**Quality Gain**: 85% → 95% accuracy
**User Benefit**: Works on ANY video type, not just cooking/repair

---

## Part 9: System Resilience & Resumability

### Pipeline Checkpointing

The system saves checkpoints after each stage:

```
work/
├── cooking_demo_scenes.json          # Stage 1 ✓ Can skip Stage 1 on rerun
├── cooking_demo_detections.json      # Stage 2 ✓ Can skip Stage 2 on rerun
├── cooking_demo_annotations.json     # Stage 3 ✓ Can skip Stage 3 on rerun
├── overlays/
│   ├── overlay_manifest.json         # Stage 4 ✓ Can skip Stage 4 on rerun
│   ├── arrow_1/frame_0000.png, ...
│   ├── callout_1/frame_0000.png, ...
│   └── ...
└── annotator.log

NEXTGEN specific:
├── pass1_draft.json                  # Pass 1 checkpoint
├── pass2_refined.json                # Pass 2 checkpoint
├── pass2_improvements.json           # Pass 2 improvements tracking
├── pass3_final.json                  # Pass 3 checkpoint
├── pass3_temporal_analysis.json      # Temporal reasoning results
├── approved_annotations.json         # After confidence filtering
├── rejected_annotations.json         # Low-confidence annotations
└── pipeline_summary.json             # Metrics and timing
```

### Resumability

If pipeline fails mid-way:

```bash
# First run: fails at Stage 4 (overlay generation)
$ video-annotator annotate video.mp4 --template pad_thai
# ✗ Stage 1: Complete (scenes.json exists, skip)
# ✗ Stage 2: Complete (detections.json exists, skip)
# ✗ Stage 3: Complete (annotations.json exists, skip)
# ✗ Stage 4: FAIL (error during arrow rendering)
# Result: work/ contains stages 1-3, failure at 4

# Rerun: just continues from where it stopped
$ video-annotator annotate video.mp4 --template pad_thai
# ✓ Stage 1: Skipped (scenes.json exists)
# ✓ Stage 2: Skipped (detections.json exists)
# ✓ Stage 3: Skipped (annotations.json exists)
# ✓ Stage 4: Retry (or fixed, try again)
# ✓ Stage 5: Continue
```

---

## Part 10: Performance & Scalability

### Timing Breakdown (5-minute 1080p30 video on RTX 4060)

| Stage | Standard Mode | NEXTGEN Mode | GPU Utilization |
|-------|---------------|--------------|-----------------|
| Stage 1: Scene Analysis | <30s | <30s | CPU-bound |
| Stage 2: Detection | <4min | <4min | 80-90% GPU |
| Stage 3: AI Understanding | <60s | ~75s (3 passes) | CPU-bound |
| Stage 4: Overlay Gen | <60s | <60s | CPU-bound |
| Stage 5: Rendering | <3min | <3min | 70-80% GPU |
| **TOTAL** | **~10 min** | **~11 min** | - |

### Cost Breakdown

| Mode | Per 5-min Video | Components |
|------|-----------------|------------|
| Standard | ~$0.15 | 1 Gemini 2.0 call @ 1fps |
| NEXTGEN | ~$0.50 | 3 Gemini 2.5 calls @ 5-10fps (3.3x) |

### Memory Usage

| Component | Peak VRAM | Peak RAM |
|-----------|-----------|----------|
| Stage 2 (YOLO) | 4-5 GB | 6-8 GB |
| Stage 3 (Gemini frames) | 1-2 GB | 4-6 GB |
| Stage 5 (rendering) | 2-3 GB | 6-8 GB |
| **TOTAL** | **<7 GB** | **<16 GB** |

Safe for 8GB RTX 4060 with 16GB system RAM.

---

## Summary: A Hands-On Coach for Video Creators

**HOC V3** transforms raw instructional videos into polished, professional tutorials with:

1. **Automatic detection** of steps, objects, and actions
2. **AI-powered understanding** of what's being taught (Gemini 2.5)
3. **Professional overlays** that guide viewers (arrows, callouts, warnings)
4. **Predictive intelligence** that anticipates next steps and dangers
5. **Adaptive difficulty** that customizes annotations for different skill levels
6. **GPU acceleration** for fast processing
7. **Resumable pipeline** that recovers from failures
8. **Dual-mode operation** (template-based for specific tasks, zero-template for anything)

The system represents a significant advancement in automated video annotation, combining:
- Classical computer vision (scene detection, object tracking)
- Deep learning (YOLO11 detection)
- Modern VLMs (Gemini 2.5 with thinking mode)
- Novel prompting strategies (chain-of-thought, self-critique, predictive)
- Professional UI design (overlays, animations, adaptive styling)

**Result**: Professional tutorial videos created in minutes, not hours.
