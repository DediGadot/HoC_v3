# HOC V3 System Architecture

## High-Level System Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    USER INTERFACE (CLI)                         │
│  video-annotator annotate <video> [--template] [--use-nextgen]  │
└──────────────────────────┬──────────────────────────────────────┘
                           │
         ┌─────────────────┴──────────────────┐
         │                                    │
    STANDARD MODE                    NEXTGEN MODE
    (v1.0)                          (v2.0 Alpha)
         │                                    │
         │                                    │
    ┌────▼────────────────────────┐  ┌──────▼──────────────────────┐
    │  Template-Based Workflow    │  │  Zero-Template Workflow     │
    │                             │  │                             │
    │  1. Load YAML template      │  │  1. Discover task auto      │
    │  2. Single Gemini pass      │  │  2. Self-critique (Pass 2)  │
    │  3. ~85% accuracy           │  │  3. Predictive (Pass 3)     │
    │  4. Cooking + Repair        │  │  4. ~95% accuracy           │
    │  5. ~$0.15 per 5-min video  │  │  5. Works on ANY video      │
    │                             │  │  6. ~$0.50 per 5-min video  │
    └────┬────────────────────────┘  └──────┬──────────────────────┘
         │                                    │
         └────────────────┬───────────────────┘
                          │
        ┌─────────────────▼──────────────────┐
        │                                    │
        │  UNIFIED 5-STAGE PIPELINE         │
        │                                    │
        └────────────────────────────────────┘
                          │
    ┌─────────────────────┴─────────────────────┐
    │                                           │
    ▼                                           ▼
┌──────────────────────┐          ┌──────────────────────┐
│ STAGE 1: SCENE       │          │ STAGE 2: DETECTION   │
│ ANALYSIS             │          │                      │
│                      │          │  YOLO11 + Tracking   │
│ PySceneDetect        │          │  • Frame-by-frame    │
│ • Scene boundaries   │          │  • Object tracking   │
│ • Keyframe extraction│          │  • One Euro Filter   │
│ • Scene metadata     │          │  • Confidence scores │
│                      │          │                      │
│ Output:              │          │ Output:              │
│ scenes.json          │          │ detections.json      │
└──────────────────────┘          └──────────────────────┘
           │                               │
           └───────────────┬───────────────┘
                           │
    ┌──────────────────────┴──────────────────────┐
    │                                             │
    ▼                                             ▼
┌─────────────────────────────┐  ┌──────────────────────────────┐
│ STAGE 3a: UNDERSTANDING      │  │ STAGE 3b: UNDERSTANDING      │
│ (STANDARD MODE)              │  │ (NEXTGEN MODE)               │
│                              │  │                              │
│ VisualUnderstandingPipeline  │  │ NextGenUnderstandingPipeline │
│                              │  │                              │
│ • Load template              │  │ IterativeRefinementOrchest.  │
│ • Sample frames @ 1fps       │  │                              │
│ • Build prompt with template │  │ PASS 1: Discovery           │
│ • Single Gemini 2.0 call     │  │ ├─ Sample @ 5fps            │
│ • Parse annotations          │  │ ├─ Task discovery module    │
│                              │  │ ├─ Gemini 2.5 call          │
│ Output:                      │  │ └─ pass1_draft.json         │
│ annotations.json             │  │                              │
│                              │  │ PASS 2: Self-Critique       │
│                              │  │ ├─ Review Pass 1            │
│                              │  │ ├─ Lower temperature (0.3)  │
│                              │  │ ├─ Fix errors/gaps          │
│                              │  │ └─ pass2_refined.json       │
│                              │  │                              │
│                              │  │ PASS 3: Predictive          │
│                              │  │ ├─ Sample @ 10fps (dense)   │
│                              │  │ ├─ Temporal reasoning       │
│                              │  │ ├─ Adaptive difficulty      │
│                              │  │ ├─ Predictive overlays      │
│                              │  │ └─ pass3_final.json         │
│                              │  │                              │
│                              │  │ CONFIDENCE FILTER           │
│                              │  │ ├─ Multi-factor scoring     │
│                              │  │ ├─ Approve/reject (0.7)     │
│                              │  │ └─ approved_annotations.json │
│                              │  │                              │
└─────────────────────────────┘  └──────────────────────────────┘
                  │                              │
                  └──────────────┬───────────────┘
                                 │
        ┌────────────────────────▼────────────────────────┐
        │                                                 │
        │  STAGE 4: OVERLAY GENERATION                   │
        │                                                 │
        │  OverlayGenerationPipeline                      │
        │                                                 │
        │  Input: annotations.json + detections.json      │
        │                                                 │
        │  ┌──────────────────────────────────────────┐   │
        │  │ Overlay Generators (6 types):            │   │
        │  ├─ ArrowGenerator (Bézier curves)          │   │
        │  ├─ CalloutGenerator (styled text boxes)    │   │
        │  ├─ NextStepHintGenerator (predictions)     │   │
        │  ├─ PreemptiveWarningGenerator (alerts)     │   │
        │  ├─ SkillIndicatorGenerator (badges)        │   │
        │  └─ TechniqueHighlightGenerator (pro tips)  │   │
        │  └──────────────────────────────────────────┘   │
        │                                                 │
        │  For each overlay:                             │
        │  1. Parse specification                        │
        │  2. Generate PNG sequences                     │
        │  3. Apply animations (fade, easing, etc.)     │
        │  4. Save to overlay directories               │
        │                                                 │
        │  Output:                                       │
        │  • overlay_manifest.json (metadata)            │
        │  • overlays/arrow_1/, callout_1/, etc. (PNGs)  │
        │                                                 │
        └────────────────────┬────────────────────────────┘
                             │
        ┌────────────────────▼────────────────────┐
        │                                        │
        │  STAGE 5: ENHANCED RENDERING           │
        │                                        │
        │  EnhancedVideoRenderer                 │
        │                                        │
        │  Input:                                │
        │  • Original video                      │
        │  • overlay_manifest.json               │
        │  • PNG overlay directories             │
        │                                        │
        │  Process:                              │
        │  1. For each frame in video:          │
        │     a. Get frame from video           │
        │     b. Check if overlays visible      │
        │     c. Composite overlays (alpha)     │
        │     d. Write to output video          │
        │  2. GPU-accelerated with FFmpeg       │
        │  3. h264_nvenc (NVIDIA NVENC)         │
        │                                        │
        │  Output:                               │
        │  • output.mp4 (final annotated video) │
        │                                        │
        └────────────────────┬────────────────────┘
                             │
                             ▼
        ┌────────────────────────────────────────┐
        │  FINAL OUTPUT: Annotated Video         │
        │  • Same resolution as input            │
        │  • Professional overlays               │
        │  • Smooth animations                   │
        │  • Ready for distribution              │
        └────────────────────────────────────────┘
```

---

## Component Interaction Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                     INTELLIGENCE MODULES                         │
│                   (NEXTGEN Mode Only)                            │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │   Task       │  │  Temporal    │  │  Predictive  │           │
│  │  Discovery   │  │  Reasoning   │  │  Analysis    │           │
│  └──────────────┘  └──────────────┘  └──────────────┘           │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐                             │
│  │  Adaptive    │  │  Confidence  │                             │
│  │ Difficulty   │  │   Scoring    │                             │
│  └──────────────┘  └──────────────┘                             │
│                                                                  │
│              (Feed into Pass 1/2/3 analysis)                    │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │
┌─────────────────────────────▼──────────────────────────────────┐
│                      AI MODELS LAYER                            │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ GeminiClient                                             │  │
│  │ • Wrapper around google-generativeai                     │  │
│  │ • Gemini 2.5 Flash with thinking mode                   │  │
│  │ • Multimodal analysis (frames + text prompts)           │  │
│  │ • Structured JSON output with response_mime_type        │  │
│  │ • Retry logic with exponential backoff                  │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ IterativeRefinementOrchestrator                          │  │
│  │ • Coordinates 3-pass analysis (NEXTGEN mode)            │  │
│  │ • _pass1_discovery(): Zero-template task discovery      │  │
│  │ • _pass2_critique(): Self-review and refinement         │  │
│  │ • _pass3_predictive(): Look-ahead analysis              │  │
│  │ • Checkpoint management and cost tracking               │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ YOLODetector                                             │  │
│  │ • YOLO11 object detection wrapper                        │  │
│  │ • Frame-by-frame detection and tracking                 │  │
│  │ • Track ID assignment and maintenance                   │  │
│  │ • Confidence scoring                                    │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ GeminiCache                                              │  │
│  │ • Response caching to reduce API costs                  │  │
│  │ • Multiple cache types (temporal, pass1, pass2)         │  │
│  │ • JSON serialization                                    │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │
┌─────────────────────────────▼──────────────────────────────────┐
│                      UTILITIES LAYER                            │
│                                                                 │
│  VideoIO      Smoothing    DebugViz     LogConfig  Layout      │
│  • Get meta   • OneEuro    • Debug      • Loguru   • Position  │
│  • VideoRead  • Filter     • Visualize  • Colors   • Collision │
│  • Extract    • Smooth     • Report     • Files    • Avoid     │
│  • Frames     • Tracks     • HTML       • Console  • Overlap   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Data Schema Overview

### Standard Pipeline Flow

```
Input Video
  ↓
[Stage 1] SceneAnalyzer
  ├─ Input: video file
  ├─ Process: PySceneDetect
  └─ Output: scenes.json
      {
        "total_scenes": int,
        "scenes": [
          {
            "start_frame": int,
            "end_frame": int,
            "keyframe_index": int
          }
        ]
      }
  ↓
[Stage 2] ObjectDetectionPipeline
  ├─ Input: video + scenes.json
  ├─ Process: YOLO11 + tracking + smoothing
  └─ Output: detections.json
      {
        "total_frames": int,
        "detections": [
          {
            "frame": int,
            "objects": [
              {
                "class": str,
                "bbox": [x1, y1, x2, y2],
                "confidence": float,
                "track_id": int
              }
            ]
          }
        ]
      }
  ↓
[Stage 3] VisualUnderstandingPipeline (STANDARD) OR NextGenUnderstandingPipeline (NEXTGEN)
  ├─ Input: video + scenes.json + detections.json + (template for standard)
  ├─ Process: Gemini API calls
  └─ Output: annotations.json OR {pass1/pass2/pass3/approved}.json
      STANDARD:
      {
        "annotations": [
          {
            "step_id": int,
            "step_name": str,
            "frame_start": int,
            "frame_end": int,
            "objects": [str],
            "overlays": [...]
          }
        ]
      }
      
      NEXTGEN:
      {
        "task": {...},
        "steps": [...],
        "predictive_overlays": [...],
        "adaptive_strategy": {...}
      }
  ↓
[Stage 4] OverlayGenerationPipeline
  ├─ Input: annotations.json + detections.json
  ├─ Process: Generate PNG sequences for each overlay
  └─ Output: overlay_manifest.json + PNG directories
      {
        "video_fps": float,
        "video_dimensions": [w, h],
        "overlay_tracks": {
          "arrow_1": {
            "type": "arrow",
            "frame_start": int,
            "frame_end": int,
            "png_dir": str,
            "properties": {...}
          },
          "callout_1": {...},
          "warning_1": {...}
        }
      }
  ↓
[Stage 5] EnhancedVideoRenderer
  ├─ Input: video + overlay_manifest.json + PNG directories
  ├─ Process: FFmpeg GPU composition
  └─ Output: output.mp4
```

---

## Technology Stack

```
Computer Vision Layer:
├─ PySceneDetect: Scene boundary detection
├─ YOLO11 (Ultralytics): Object detection
├─ OpenCV: Image processing, video I/O
├─ PIL/Pillow: Image rendering (overlays)
└─ One Euro Filter: Trajectory smoothing

AI/ML Layer:
├─ Gemini 2.5 Flash: VLM (Vision Language Model)
├─ google-generativeai: SDK for Gemini API
├─ Pydantic: Data validation and schemas
└─ Chain-of-Thought Prompting: VLM reasoning

Video Processing:
├─ FFmpeg: Video encoding/decoding
├─ ffmpegcv: Python wrapper
└─ NVIDIA NVENC: GPU-accelerated h264 encoding

CLI & Utils:
├─ Typer: Command-line framework
├─ Loguru: Logging with colors
├─ YAML: Template configuration (pyyaml)
└─ JSON: Data interchange format

GPU:
└─ NVIDIA CUDA + cuDNN: Deep learning acceleration
```

---

## File Organization

```
hoc_v3/
├── src/video_annotator/                # Main source code
│   ├── pipeline/                       # 5-stage pipeline
│   │   ├── stage1_scene_analysis.py
│   │   ├── stage2_detection.py
│   │   ├── stage3_understanding.py
│   │   ├── stage3_understanding_nextgen.py
│   │   ├── stage4_overlay_gen.py
│   │   └── stage5_enhanced_rendering.py
│   │
│   ├── intelligence/                   # NEXTGEN AI modules
│   │   ├── task_discovery.py
│   │   ├── temporal_reasoning.py
│   │   ├── predictive.py
│   │   ├── adaptive_difficulty.py
│   │   └── confidence.py
│   │
│   ├── models/                         # AI model wrappers
│   │   ├── gemini_client.py
│   │   ├── gemini_iterative.py
│   │   └── yolo_detector.py
│   │
│   ├── overlays/                       # Overlay generators
│   │   ├── arrows.py
│   │   ├── callouts.py
│   │   ├── next_step_hints.py
│   │   ├── preemptive_warnings.py
│   │   ├── skill_indicators.py
│   │   └── technique_highlights.py
│   │
│   ├── templates/                      # Template system
│   │   ├── base.py
│   │   └── loader.py
│   │
│   ├── utils/                          # Utility modules
│   │   ├── video_io.py
│   │   ├── smoothing.py
│   │   ├── debug_viz.py
│   │   ├── gemini_cache.py
│   │   ├── log_config.py
│   │   └── overlay_layout.py
│   │
│   └── cli.py                          # Command-line interface
│
├── templates/                          # User templates (YAML)
│   ├── cooking/
│   │   └── pad_thai.yaml
│   └── repair/
│       └── coffee_machine.yaml
│
├── tests/                              # Test suite
│   ├── integration/
│   │   └── test_iterative_refinement.py
│   └── test_integration.py
│
├── docs/                               # Documentation
│   ├── PHASE1-5_COMPLETE.md
│   └── ffmpeg_setup.md
│
├── pyproject.toml                      # Project configuration
├── README.md                           # Main documentation
├── NEXTGEN.md                          # NEXTGEN architecture
├── EXECUTIVE_SUMMARY.md                # This analysis
└── CODEBASE_ANALYSIS.md                # Detailed analysis
```

---

## Execution Flow Diagram

```
CLI Input:
  video-annotator annotate video.mp4 [--template pad_thai | --use-nextgen]
                                      [--debug] [--cache] [--keep-work]
  │
  ▼
CLI.annotate() function
  │
  ├─ Setup logging
  ├─ Initialize work directory
  ├─ Check GEMINI_API_KEY
  ├─ Handle cache clearing if requested
  │
  ├─ STAGE 1: Scene Analysis
  │   └─ SceneAnalyzer.analyze()
  │       └─ Output: scenes.json (OR skip if exists)
  │
  ├─ STAGE 2: Object Detection
  │   └─ ObjectDetectionPipeline.process()
  │       └─ Output: detections.json (OR skip if exists)
  │
  ├─ STAGE 3: Visual Understanding
  │   │
  │   ├─ IF --use-nextgen:
  │   │   └─ NextGenUnderstandingPipeline.process()
  │   │       ├─ IterativeRefinementOrchestrator.analyze_video()
  │   │       │   ├─ Pass 1: TaskDiscovery.discover_task_structure()
  │   │       │   │   └─ GeminiClient.analyze_multimodal()
  │   │       │   │       └─ Output: pass1_draft.json
  │   │       │   │
  │   │       │   ├─ Pass 2: Self-critique
  │   │       │   │   └─ GeminiClient.analyze_multimodal()
  │   │       │   │       └─ Output: pass2_refined.json
  │   │       │   │
  │   │       │   ├─ Pass 3: Predictive
  │   │       │   │   ├─ TemporalReasoning.analyze_video_temporal_sequence()
  │   │       │   │   ├─ AdaptiveDifficulty.detect_difficulty_level()
  │   │       │   │   ├─ Predictive.predict_future_events()
  │   │       │   │   └─ GeminiClient.analyze_multimodal()
  │   │       │   │       └─ Output: pass3_final.json
  │   │       │   │
  │   │       │   └─ Confidence Filter
  │   │       │       ├─ ConfidenceScoring.calculate_annotation_confidence()
  │   │       │       ├─ Filter by threshold (0.7)
  │   │       │       └─ Output: approved_annotations.json
  │   │       │
  │   │       └─ Output: annotations.json (compatible with Stage 4)
  │   │
  │   └─ ELSE (Standard Mode):
  │       └─ VisualUnderstandingPipeline.process()
  │           ├─ TemplateRegistry.load(template_name)
  │           ├─ GeminiClient.analyze_multimodal()
  │           └─ Output: annotations.json
  │
  │   └─ Debug: Visualize Gemini analysis if --debug
  │
  ├─ STAGE 4: Overlay Generation
  │   └─ OverlayGenerationPipeline.process()
  │       ├─ For each annotation:
  │       │   ├─ IF type == "arrow":
  │       │   │   └─ ArrowGenerator.generate_arrow_sequence()
  │       │   ├─ IF type == "callout":
  │       │   │   └─ CalloutGenerator.generate_callout()
  │       │   ├─ IF type == "next_step_hint":
  │       │   │   └─ NextStepHintGenerator.generate_hint()
  │       │   ├─ IF type == "preemptive_warning":
  │       │   │   └─ PreemptiveWarningGenerator.generate_warning()
  │       │   ├─ IF type == "skill_indicator":
  │       │   │   └─ SkillIndicatorGenerator.generate_indicator()
  │       │   └─ IF type == "technique_highlight":
  │       │       └─ TechniqueHighlightGenerator.generate_highlight()
  │       │
  │       └─ Output: overlay_manifest.json + PNG directories
  │
  │   └─ Debug: Create simple detection video if --debug
  │
  ├─ STAGE 5: Enhanced Rendering
  │   └─ EnhancedVideoRenderer.render()
  │       ├─ FFmpeg multi-layer composition
  │       ├─ h264_nvenc GPU acceleration
  │       └─ Output: output.mp4
  │
  └─ FINALIZE
      ├─ Cache statistics if --cache-stats
      ├─ Generate debug outputs if --debug
      │   ├─ Comprehensive debug video
      │   ├─ Gemini analysis visualization
      │   ├─ HTML report
      │   └─ Save all to work/debug/
      ├─ Print summary
      ├─ Cleanup work directory (unless --keep-work)
      └─ Exit
```

---

## Performance Profile

```
Stage          Time (5-min video)    Memory (Peak)    GPU Util    Bottleneck
───────────────────────────────────────────────────────────────────────────
Stage 1        < 30s                 CPU-bound        None        PySceneDetect
Stage 2        < 4 min               4-5GB VRAM       80-90%      YOLO11
Stage 3        30-75s                1-2GB VRAM       CPU-bound   Gemini API
Stage 4        < 60s                 CPU-bound        None        PIL rendering
Stage 5        < 3 min               2-3GB VRAM       70-80%      FFmpeg
───────────────────────────────────────────────────────────────────────────
TOTAL          10-11 minutes         <7GB VRAM        Medium      Stage 2+5
```

---

This architecture provides:
- **Modularity**: Each stage is independent, can be swapped/upgraded
- **Resilience**: Checkpointing at each stage allows resumption
- **Scalability**: Pipeline can handle 10-60 minute videos
- **Maintainability**: Clear separation of concerns
- **Extensibility**: Easy to add new overlay types, new intelligence modules

