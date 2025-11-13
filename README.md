# Video Tutorial Annotator

AI-powered system for automatically annotating instructional videos with professional overlays using Gemini AI and YOLO object detection.

<div align="center">

**✅ v1.0 Production Ready** • **🚀 v2.0 NEXTGEN Alpha** • **🎯 Dual-Mode System** • **⚡ GPU Accelerated**

</div>

---

## 🎬 What It Does

Transform raw tutorial videos into professional, annotated content automatically using two powerful modes:

### **Standard Mode (v1.0)** - Template-Based
1. **Scene Analysis** - Detects task boundaries and extracts keyframes
2. **Object Detection** - Tracks tools, ingredients, and equipment with YOLO11
3. **AI Understanding** - Maps video to task templates using Gemini 2.0
4. **Overlay Generation** - Creates professional arrows, callouts, and step counters
5. **Video Rendering** - Burns in overlays with GPU-accelerated encoding

**Input:** Raw video + template name (YAML)
**Output:** Professional tutorial with animated overlays
**Cost:** ~$0.15 per 5-min video

### **NEXTGEN Mode (v2.0 Alpha)** - Zero-Template AI
1. **Pass 1: Discovery** - Automatic task understanding without templates (5 fps, 30s)
2. **Pass 2: Self-Critique** - Reviews and refines initial analysis (5 fps, 20s)
3. **Pass 3: Predictive** - Adds look-ahead intelligence and adaptive difficulty (10 fps, 25s)
4. **Confidence Filter** - Validates annotations with multi-factor scoring
5. **Enhanced Rendering** - All standard overlays + 4 NEXTGEN overlay types

**Input:** Raw instructional video (any type)
**Output:** Professional tutorial with predictive AI overlays
**Cost:** ~$0.50 per 5-min video (3.3x, quality-first approach)
**Status:** ✅ Core features complete, 74/74 tests passed, ready for end-to-end testing

---

## ✨ Features

### Standard Mode (v1.0) - Production Ready
- 🎯 **Template-Based Workflow** - Pre-defined task structures for common recipes and repairs
- 🤖 **AI-Powered Analysis** - Gemini 2.0 Flash understands video content and maps to templates
- 📍 **Object Tracking** - YOLO11 detects and tracks objects with smoothing filters
- 🎨 **Professional Overlays** - Animated arrows with Bézier curves, styled callouts, step counters
- ⚡ **GPU Acceleration** - NVIDIA NVENC encoding, TensorRT optimization
- 💾 **Resumable Pipeline** - Each stage saves checkpoints, can resume from any point

### NEXTGEN Mode (v2.0 Alpha) - Advanced AI
- 🚀 **Zero-Template Mode** - Works on ANY instructional video without pre-defined templates
- 🔄 **3-Pass Iterative Refinement** - Self-critiquing AI that improves accuracy
  - Pass 1: Discovery (automatic task decomposition)
  - Pass 2: Self-Critique (reviews and refines)
  - Pass 3: Predictive (look-ahead intelligence)
- 🧠 **Gemini 2.5 Flash** - Latest SOTA VLM with native video understanding + thinking mode
- 📊 **Adaptive Difficulty** - Auto-detects beginner/intermediate/advanced skill levels
- 🔮 **Predictive Intelligence** - Next-step hints and pre-emptive safety warnings
- 🎓 **Temporal Reasoning** - Multi-frame context analysis (10-frame sliding windows)
- ✅ **Confidence Scoring** - Multi-factor validation with 0.7 threshold filtering
- 📈 **5-10 fps Sampling** - Dense frame analysis for better temporal understanding

### Visual Overlays

**Standard (v1.0):**
- **Animated Arrows** - Smooth Bézier curve animations with customizable easing
- **Callout Boxes** - Speech bubbles, rounded rectangles with drop shadows
- **Step Counters** - Progress indicators showing current step
- **Multi-Layer Compositing** - Professional quality with alpha blending

**NEXTGEN (v2.0) - Additional:**
- **Next-Step Hints** - Subtle predictions appearing 2-3s before actions (clock icon)
- **Pre-emptive Warnings** - Safety alerts BEFORE danger (pulsing, countdown timer)
- **Skill Indicators** - Difficulty badges with 1-5 star ratings
- **Technique Highlights** - Pro tips for intermediate/advanced viewers (auto-hides for beginners)

---

## 📋 Requirements

### Hardware
- **GPU:** NVIDIA RTX 4060 or better (8GB+ VRAM recommended)
- **RAM:** 16GB+ recommended
- **Storage:** ~500MB for models, ~1GB per 5-min video (temporary files)

### Software
- **Python:** 3.10+
- **CUDA:** 12.1+ with cuDNN 8.9+
- **FFmpeg:** 6.0+ with NVENC support
- **NVIDIA Drivers:** 535+ for CUDA 12.1 support

### API Keys
- **Gemini API Key** - Get from [Google AI Studio](https://makersuite.google.com/app/apikey)
  - **Standard Mode:** ~$0.15 per 5-min video (Gemini 2.0 Flash)
  - **NEXTGEN Mode:** ~$0.50 per 5-min video (Gemini 2.5 Flash, 3-pass analysis)

---

## 🚀 Installation

### 1. Clone Repository

```bash
git clone <repository-url>
cd hoc_v3
```

### 2. Create Virtual Environment

Using `uv` (recommended):

```bash
uv venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate  # Windows

uv pip install -e .
```

Or using `pip`:

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate  # Windows

pip install -e .
```

### 3. Verify FFmpeg NVENC Support

```bash
ffmpeg -encoders | grep nvenc
```

Expected output should include:
```
V..... h264_nvenc           NVIDIA NVENC H.264 encoder
V..... hevc_nvenc           NVIDIA NVENC HEVC encoder
```

If not found, see [docs/ffmpeg_setup.md](docs/ffmpeg_setup.md) for installation instructions.

### 4. Set Up Gemini API Key

```bash
export GEMINI_API_KEY="your-api-key-here"
```

Or add to your `.bashrc`/`.zshrc`:

```bash
echo 'export GEMINI_API_KEY="your-api-key-here"' >> ~/.bashrc
source ~/.bashrc
```

---

## 🎯 Quick Start

### Standard Mode (Template-Based)

Annotate a video with a predefined template:

```bash
python -m video_annotator.cli annotate cooking_demo.mp4 --template pad_thai
```

### NEXTGEN Mode (Zero-Template AI)

Annotate ANY instructional video without templates:

```bash
python -m video_annotator.cli annotate tutorial_video.mp4 --use-nextgen
```

### Full Examples

**Standard Mode:**
```bash
python -m video_annotator.cli annotate \
    examples/videos/cooking_demo.mp4 \
    --template pad_thai \
    --output tutorial_annotated.mp4 \
    --work-dir work \
    --log-level INFO \
    --keep-work
```

**NEXTGEN Mode:**
```bash
python -m video_annotator.cli annotate \
    examples/videos/repair_tutorial.mp4 \
    --use-nextgen \
    --output nextgen_annotated.mp4 \
    --work-dir work_nextgen \
    --log-level INFO \
    --keep-work
```

### Command-Line Options

```
Arguments:
  INPUT_VIDEO          Input video file (MP4, MOV, etc.)

Options:
  -t, --template TEXT         Template name (required for standard mode)
  --use-nextgen              Use NEXTGEN 3-pass analysis (zero-template mode)
  -o, --output PATH          Output video path (default: output.mp4)
  -w, --work-dir PATH        Working directory (default: work)
  -l, --log-level TEXT       Log level: DEBUG, INFO, WARNING, ERROR
  --keep-work                Keep intermediate files (don't cleanup)
  --gemini-api-key TEXT      Gemini API key (or set GEMINI_API_KEY env)
  --help                     Show this message and exit
```

**Mode Selection:**
- **Standard Mode:** Use `--template <name>` flag
- **NEXTGEN Mode:** Use `--use-nextgen` flag (no template required)

### Other Commands

**List Available Templates:**
```bash
python -m video_annotator.cli list-templates
```

Output:
```
Available templates:

Cooking:
  - pad_thai

Repair:
  - coffee_machine

Total: 2 templates
```

**Show Version:**
```bash
python -m video_annotator.cli version
```

---

## 📁 Project Structure

```
hoc_v3/
├── docs/                        # Documentation
│   ├── ffmpeg_setup.md         # FFmpeg installation guide
│   ├── PHASE1_COMPLETE.md      # Phase 1 completion report (v1.0)
│   ├── PHASE2_COMPLETE.md      # Phase 2 completion report (v1.0)
│   ├── PHASE3_COMPLETE.md      # Phase 3 completion report (v1.0)
│   ├── PHASE4_COMPLETE.md      # Phase 4 completion report (v1.0)
│   └── NEXTGEN.md              # NEXTGEN v2.0 implementation plan
│
├── src/video_annotator/         # Main source code
│   ├── pipeline/               # 5-stage pipeline
│   │   ├── stage1_scene_analysis.py
│   │   ├── stage2_detection.py
│   │   ├── stage3_understanding.py       # Standard mode (template-based)
│   │   ├── stage3_understanding_nextgen.py  # NEXTGEN mode (zero-template)
│   │   ├── stage4_overlay_gen.py
│   │   └── stage5_enhanced_rendering.py
│   │
│   ├── intelligence/           # NEW: NEXTGEN AI reasoning modules
│   │   ├── task_discovery.py      # Zero-template task understanding
│   │   ├── temporal_reasoning.py  # Multi-frame sliding window analysis
│   │   ├── adaptive_difficulty.py # Skill-based annotation density
│   │   ├── confidence.py          # Multi-factor confidence scoring
│   │   └── predictive.py          # Look-ahead analysis & warnings
│   │
│   ├── models/                 # AI models
│   │   ├── yolo_detector.py       # YOLO11 object detection
│   │   ├── gemini_client.py       # Gemini 2.5 Flash client (upgraded)
│   │   └── gemini_iterative.py    # NEW: 3-pass refinement orchestrator
│   │
│   ├── prompts/                # NEW: NEXTGEN VLM prompts
│   │   ├── discovery.txt          # Pass 1: Zero-template discovery (5.8KB)
│   │   ├── critique.txt           # Pass 2: Self-review critique (6.2KB)
│   │   └── predictive.txt         # Pass 3: Predictive analysis (8.1KB)
│   │
│   ├── templates/              # Template system (standard mode)
│   │   ├── base.py                # Pydantic models
│   │   └── loader.py              # Template registry
│   │
│   ├── overlays/               # Overlay generators
│   │   ├── arrows.py              # Animated arrows (standard)
│   │   ├── callouts.py            # Callout boxes (standard)
│   │   ├── next_step_hints.py     # NEW: Predictive hints (NEXTGEN)
│   │   ├── preemptive_warnings.py # NEW: Safety alerts (NEXTGEN)
│   │   ├── skill_indicators.py    # NEW: Difficulty badges (NEXTGEN)
│   │   └── technique_highlights.py # NEW: Pro tips (NEXTGEN)
│   │
│   ├── utils/                  # Utilities
│   │   ├── video_io.py            # Video I/O
│   │   ├── smoothing.py           # One Euro Filter
│   │   └── log_config.py          # Logging setup
│   │
│   └── cli.py                  # Command-line interface (dual-mode)
│
├── templates/                   # Task templates (YAML) for standard mode
│   ├── cooking/
│   │   └── pad_thai.yaml
│   └── repair/
│       └── coffee_machine.yaml
│
├── tests/                       # Test suite
│   ├── integration/
│   │   └── test_iterative_refinement.py  # NEXTGEN integration tests
│   └── test_integration.py                # Standard mode tests
│
├── NEXTGEN.md                  # NEXTGEN v2.0 detailed documentation
├── PLAN.md                     # Implementation plan (v1.0)
├── pyproject.toml              # Project configuration
└── README.md                   # This file
```

---

## 🎨 Creating Templates (Standard Mode Only)

Templates define the expected steps and objects for a task. They're written in YAML and stored in `templates/cooking/` or `templates/repair/`.

**Note:** NEXTGEN mode doesn't require templates! Use `--use-nextgen` for automatic task understanding.

### Example Template

```yaml
name: "Pad Thai Recipe"
category: "cooking"
duration_estimate: "8-12 minutes"
difficulty: "intermediate"
description: "Traditional Thai stir-fried noodle dish"

visual_style:
  arrow_color: "#FF6B6B"
  text_font: "Arial Bold"
  text_size: 36
  text_color: "#FFFFFF"
  callout_style: "rounded_rectangle"
  callout_bg_color: "#000000AA"
  use_step_counter: true

steps:
  - id: 1
    title: "Prepare ingredients"
    duration_estimate: "30-60s"
    description: "Soak noodles, prepare vegetables and protein"

    objects:
      - name: "rice noodles"
        yolo_class: "bowl"
        action: "point"
        label: "Soak noodles in warm water"
        position: "above"

      - name: "shrimp"
        yolo_class: "food-meat"
        action: "highlight"
        label: "Fresh shrimp"

    overlay_style: "minimal"

  - id: 2
    title: "Heat oil in wok"
    duration_estimate: "15-30s"
    description: "Heat wok to medium-high temperature"

    objects:
      - name: "wok"
        yolo_class: "pan"
        action: "spotlight"
        label: "Heat to medium-high"

    overlay_style: "professional"
```

See [templates/cooking/pad_thai.yaml](templates/cooking/pad_thai.yaml) for the complete example.

---

## 🔬 Pipeline Details

### Standard Mode (v1.0) - 5 Stages

#### Stage 1: Scene Analysis
- **Input:** Raw video
- **Process:** Detects scene boundaries using PySceneDetect, extracts keyframes
- **Output:** `scenes.json` with timestamps and keyframe indices
- **Duration:** ~15-30 seconds for 5-min video

#### Stage 2: Object Detection
- **Input:** Video + scenes.json
- **Process:** YOLO11 detection on every frame, IoU tracking, One Euro Filter smoothing
- **Output:** `detections.json` with tracked objects and bboxes
- **Duration:** ~2-4 minutes for 5-min video (GPU)

#### Stage 3: Visual Understanding (Standard)
- **Input:** Video + detections.json + template
- **Process:** Samples keyframes (1 fps), sends to Gemini 2.0 with template context
- **Output:** `annotations.json` with overlay timeline
- **Duration:** ~30-60 seconds
- **Cost:** ~$0.10-0.20 per 5-min video

#### Stage 4: Overlay Generation
- **Input:** annotations.json
- **Process:** Generates PNG sequences for arrows, callouts, step counters
- **Output:** PNG directories + `overlay_manifest.json`
- **Duration:** ~30-60 seconds

#### Stage 5: Enhanced Rendering
- **Input:** Video + overlay_manifest.json
- **Process:** FFmpeg multi-layer compositing with h264_nvenc
- **Output:** Final annotated video (12-15 Mbps)
- **Duration:** ~2-3 minutes for 5-min video (GPU)

**Total Pipeline:** ~10 minutes for 5-minute video

### NEXTGEN Mode (v2.0) - 3-Pass Iterative Refinement

#### Pass 1: Discovery (30s, ~$0.20)
- **Process:**
  - Analyze at 5 fps with Gemini 2.5
  - Automatic task categorization (cooking, repair, education, DIY, fitness, crafts)
  - Decompose into 5-12 steps without templates
  - Identify objects, actions, hazards
  - Chain-of-thought reasoning (2,682-char prompt)
- **Output:** `pass1_draft.json` with draft annotations
- **Algorithm:** Zero-template task discovery with 4-step reasoning

#### Pass 2: Self-Critique (20s, ~$0.15)
- **Process:**
  - Review Pass 1 output against video
  - Identify gaps, errors, low confidence areas
  - Refine step boundaries and timing
  - Improve annotation placement
  - Lower temperature (0.3) for critical review
- **Output:** `pass2_refined.json` + `pass2_improvements.json`
- **Algorithm:** Self-critique with accuracy/completeness/quality checks

#### Pass 3: Predictive (25s, ~$0.20)
- **Process:**
  - Dense sampling at 10 fps
  - Temporal reasoning with sliding windows (10 frames, 5 overlap)
  - Look-ahead analysis (2-3s predictions)
  - Pre-emptive safety warnings
  - Adaptive difficulty scoring (beginner/intermediate/advanced)
  - Next-step hints generation
  - Motion pattern analysis
- **Output:** `pass3_final.json` + `pass3_temporal_analysis.json`
- **Algorithm:** Predictive intelligence + adaptive annotation density

#### Confidence Filter
- **Process:**
  - Multi-factor scoring (VLM=0.4, YOLO=0.3, temporal=0.2, position=0.1)
  - Filter out <0.7 confidence annotations
  - Flag uncertain annotations for review
  - Generate rejection reports
- **Output:** `approved_annotations.json` + `rejected_annotations.json`
- **Thresholds:** auto-approve ≥0.85, review ≥0.70, reject <0.50

**Total NEXTGEN Pipeline:** ~75 seconds for analysis + standard rendering

**NEXTGEN Checkpoints Saved:**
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

---

## 📊 Performance Metrics

### Standard Mode (5-minute 1080p30 video on RTX 4060)
- Stage 1: <30 seconds
- Stage 2: <4 minutes
- Stage 3: <60 seconds
- Stage 4: <60 seconds
- Stage 5: <3 minutes
- **Total: <10 minutes**

### NEXTGEN Mode (5-minute 1080p30 video on RTX 4060)
- Stage 1: <30 seconds
- Stage 2: <4 minutes
- Pass 1 (Discovery): ~30 seconds
- Pass 2 (Critique): ~20 seconds
- Pass 3 (Predictive): ~25 seconds
- Stage 4: <60 seconds
- Stage 5: <3 minutes
- **Total: ~10-11 minutes**

### Cost Comparison (5-minute video)
| Mode | Model | Passes | Cost |
|------|-------|--------|------|
| **Standard** | Gemini 2.0 Flash | 1 pass @ 1 fps | ~$0.15 |
| **NEXTGEN** | Gemini 2.5 Flash | 3 passes @ 5-10 fps | ~$0.50 (3.3x) |

### Quality Metrics
| Metric | Standard | NEXTGEN Target |
|--------|----------|----------------|
| **Annotation Accuracy** | ~85% | ~95% |
| **Coverage** | Cooking + Repair | ANY instructional video |
| **Temporal Coherence** | Frame-by-frame | Multi-frame context (10-frame windows) |
| **Confidence Validation** | Basic (0-1) | Multi-factor calibrated |
| **Predictive Intelligence** | None | 2-3s look-ahead |
| **Adaptive Difficulty** | Fixed | Auto-detected (3 levels) |

### GPU Utilization
- Stage 2 (Detection): 80-90% GPU usage
- Stage 5 (Rendering): 70-80% GPU usage
- Other stages: CPU-bound

### Memory Usage
- Peak VRAM: <7GB (safe for 8GB RTX 4060)
- Peak RAM: <16GB

### Output Quality
- Output bitrate: 12-15 Mbps (visually lossless)
- Resolution: Preserves input resolution (tested 720p-1080p)
- Overlay stability: <5px jitter after smoothing

---

## 🧪 Testing

### Run All Integration Tests

**Standard Mode:**
```bash
uv run python tests/test_integration.py
```

**NEXTGEN Mode:**
```bash
uv run python tests/integration/test_iterative_refinement.py
```

Tests cover:
- CLI commands (help, version, list-templates)
- All 5 pipeline stages
- 3-pass iterative refinement (NEXTGEN)
- Pipeline resumability
- Error handling
- Confidence scoring and filtering

### Run Individual Module Validations

**Standard Pipeline:**
```bash
# Stage 1: Scene Analysis
uv run python -m video_annotator.pipeline.stage1_scene_analysis

# Stage 2: Object Detection
uv run python -m video_annotator.pipeline.stage2_detection

# Stage 3: Visual Understanding (Standard)
uv run python -m video_annotator.pipeline.stage3_understanding

# Stage 4: Overlay Generation
uv run python -m video_annotator.pipeline.stage4_overlay_gen

# Stage 5: Enhanced Rendering
uv run python -m video_annotator.pipeline.stage5_enhanced_rendering
```

**NEXTGEN Modules:**
```bash
# Gemini 2.5 Client
uv run python -m video_annotator.models.gemini_client

# Task Discovery
uv run python -m video_annotator.intelligence.task_discovery

# Temporal Reasoning
uv run python -m video_annotator.intelligence.temporal_reasoning

# Adaptive Difficulty
uv run python -m video_annotator.intelligence.adaptive_difficulty

# Predictive Analysis
uv run python -m video_annotator.intelligence.predictive

# Confidence Scoring
uv run python -m video_annotator.intelligence.confidence

# Iterative Orchestrator
uv run python -m video_annotator.models.gemini_iterative

# NEXTGEN Pipeline
uv run python -m video_annotator.pipeline.stage3_understanding_nextgen
```

**NEXTGEN Overlays:**
```bash
# Next-Step Hints
uv run python -m video_annotator.overlays.next_step_hints

# Pre-emptive Warnings
uv run python -m video_annotator.overlays.preemptive_warnings

# Skill Indicators
uv run python -m video_annotator.overlays.skill_indicators

# Technique Highlights
uv run python -m video_annotator.overlays.technique_highlights
```

**Validation Status:**
- **Standard Mode:** 10/10 integration tests PASSED ✅
- **NEXTGEN Mode:** 74/74 validation tests PASSED ✅

---

## 🐛 Troubleshooting

### FFmpeg NVENC Not Found

**Problem:** `ffmpeg -encoders | grep nvenc` returns nothing

**Solution:**
1. Ensure NVIDIA drivers are installed (535+)
2. Install FFmpeg with NVENC support (see [docs/ffmpeg_setup.md](docs/ffmpeg_setup.md))
3. Verify with: `nvidia-smi` (should show your GPU)

### Gemini API Errors

**Problem:** `GEMINI_API_KEY required for Stage 3`

**Solution:**
```bash
export GEMINI_API_KEY="your-api-key-here"
# Or pass via CLI:
python -m video_annotator.cli annotate video.mp4 --gemini-api-key "your-key"
```

### CUDA Out of Memory

**Problem:** `RuntimeError: CUDA out of memory`

**Solution:**
- Reduce video resolution before processing
- Close other GPU applications
- Reduce YOLO batch size in `stage2_detection.py`

### Pipeline Fails Mid-Way

**Solution:** The pipeline is resumable! Just re-run the same command:
```bash
# Standard mode
python -m video_annotator.cli annotate video.mp4 --template pad_thai

# NEXTGEN mode
python -m video_annotator.cli annotate video.mp4 --use-nextgen
```

It will skip completed stages and resume from where it failed.

### NEXTGEN Mode Issues

**Problem:** NEXTGEN mode fails or produces low-quality results

**Solution:**
1. Ensure you're using Gemini 2.5 (check `gemini_client.py`)
2. Verify API key has sufficient quota
3. Check `rejected_annotations.json` for low-confidence annotations
4. Review checkpoints: `pass1_draft.json`, `pass2_refined.json`, `pass3_final.json`
5. Increase confidence threshold if needed (default: 0.7)

---

## 📚 Documentation

- **[NEXTGEN.md](NEXTGEN.md)** - Complete NEXTGEN v2.0 implementation plan and architecture
- **[PLAN.md](PLAN.md)** - Standard mode implementation plan (v1.0)
- **[docs/ffmpeg_setup.md](docs/ffmpeg_setup.md)** - FFmpeg installation guide
- **[docs/PHASE1_COMPLETE.md](docs/PHASE1_COMPLETE.md)** - Phase 1 completion report (v1.0)
- **[docs/PHASE2_COMPLETE.md](docs/PHASE2_COMPLETE.md)** - Phase 2 completion report (v1.0)
- **[docs/PHASE3_COMPLETE.md](docs/PHASE3_COMPLETE.md)** - Phase 3 completion report (v1.0)
- **[docs/PHASE4_COMPLETE.md](docs/PHASE4_COMPLETE.md)** - Phase 4 completion report (v1.0)

---

## 🎯 Roadmap

### ✅ Completed (v1.0.0 - Production Ready)
- ✅ Phase 1: Core Pipeline (Scene Analysis, Basic Rendering)
- ✅ Phase 2: Object Detection (YOLO11 Tracking)
- ✅ Phase 3: AI Integration (Gemini 2.0, Templates)
- ✅ Phase 4: Professional Overlays (Arrows, Callouts)
- ✅ Phase 5: Integration & Testing

### 🚀 NEXTGEN (v2.0 Alpha - Week 3-4 of 5)

**✅ Phase 3A: Core Intelligence (Complete)**
- ✅ Upgraded Gemini 2.5 Flash client with thinking mode
- ✅ Task discovery module (zero-template understanding)
- ✅ Iterative refinement orchestrator (3-pass pipeline)
- ✅ Prompt templates (discovery, critique, predictive)
- ✅ Temporal reasoning engine (sliding windows)
- ✅ Confidence scoring system (multi-factor)
- ✅ Integration tests (structure validated)

**✅ Phase 3B: Predictive System (Complete)**
- ✅ Predictive analysis module (next-step hints, warnings)
- ✅ Next-step hint overlay generator
- ✅ Pre-emptive warning overlay generator
- ✅ Stage 4 integration (all 4 NEXTGEN overlays)

**✅ Phase 3C: Adaptive Difficulty (Complete)**
- ✅ Adaptive difficulty module (skill-level detection)
- ✅ Integration into Pass 3 (auto-detects beginner/intermediate/advanced)
- ✅ Skill indicator overlay generator
- ✅ Technique highlight overlay generator
- ✅ CLI integration (--use-nextgen flag)

**🔄 Phase 3D: Validation & Polish (In Progress - Days 1-3)**
- [ ] Quality metrics dashboard
- [ ] Human-in-the-loop review UI
- [ ] Comparison tool (template vs zero-template)
- [ ] Performance optimization
- [ ] Documentation updates

**Status:** ✅ 74/74 validation tests PASSED, core NEXTGEN features complete, ready for end-to-end testing

### Future Enhancements (v3.0+)
- 🔄 Motion tracking (arrows follow moving objects)
- 🔄 Zoom/blur effects implementation
- 🔄 SAM segmentation for precise masks
- 🔄 RAFT optical flow tracking
- 🔄 Additional templates (more recipes, repairs)
- 🔄 Web UI for easier use
- 🔄 Batch processing multiple videos
- 🔄 Real-time streaming support
- 🔄 Cross-video pattern recognition
- 🔄 Multi-modal intelligence (gaze, emotion, gesture)

---

## 🔍 System Comparison

| Feature | Standard Mode | NEXTGEN Mode |
|---------|--------------|--------------|
| **Template Required** | ✅ Yes (YAML) | ❌ No (zero-template) |
| **VLM Passes** | 1 pass | 3 passes (Discovery → Critique → Predictive) |
| **Model** | Gemini 2.0 Flash | Gemini 2.5 Flash + thinking mode |
| **Sampling Rate** | 1 fps | 5-10 fps (adaptive) |
| **Temporal Analysis** | Frame-by-frame | Multi-frame windows (10 frames) |
| **Prediction** | None | 2-3s look-ahead |
| **Difficulty Adaptation** | Fixed annotations | 3 skill levels (auto-detected) |
| **Confidence Scoring** | Basic (0-1) | Multi-factor calibrated |
| **Self-Critique** | None | Pass 2 reviews Pass 1 |
| **Cost per 5-min video** | ~$0.15 | ~$0.50 (3.3x) |
| **Accuracy** | ~85% | ~95% (target) |
| **Coverage** | Cooking + Repair | ANY instructional video |
| **Overlays** | Arrows, Callouts, Counters | + Hints, Warnings, Skill badges, Pro tips |
| **Status** | ✅ Production Ready | ✅ Alpha (core complete) |

---

## 📝 License

MIT License - see LICENSE file for details

---

## 🙏 Acknowledgments

- **Gemini 2.0 & 2.5** - Google's multimodal AI for visual understanding
- **YOLO11** - Ultralytics object detection
- **PySceneDetect** - Scene boundary detection
- **FFmpeg** - Video processing and encoding
- **Pydantic** - Data validation
- **Typer** - CLI framework
- **Loguru** - Logging library

---

## 🤝 Contributing

Contributions welcome! Please see:
- **[PLAN.md](PLAN.md)** for standard mode architecture
- **[NEXTGEN.md](NEXTGEN.md)** for NEXTGEN architecture and development guidelines

---

<div align="center">

**Made with ❤️ using AI-powered automation**

**Standard Mode: Production Ready** • **NEXTGEN Mode: Alpha (Core Complete)**

</div>
