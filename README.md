# Video Tutorial Annotator

AI-powered system for automatically annotating cooking and repair videos with professional overlays using Gemini 2.0 and YOLO object detection.

<div align="center">

**✅ All Phases Complete** • **🎯 Production Ready** • **🚀 GPU Accelerated**

</div>

---

## 🎬 What It Does

Transform raw tutorial videos into professional, annotated content automatically:

1. **Scene Analysis** - Detects task boundaries and extracts keyframes
2. **Object Detection** - Tracks tools, ingredients, and equipment with YOLO
3. **AI Understanding** - Maps video to task templates using Gemini 2.0
4. **Overlay Generation** - Creates professional arrows, callouts, and step counters
5. **Video Rendering** - Burns in overlays with GPU-accelerated encoding

**Input:** Raw cooking/repair video + template name
**Output:** Professional tutorial with animated overlays permanently rendered

---

## ✨ Features

### Core Capabilities
- 🎯 **Template-Based Workflow** - Pre-defined task structures for common recipes and repairs
- 🤖 **AI-Powered Analysis** - Gemini 2.0 Flash understands video content and maps to templates
- 📍 **Object Tracking** - YOLO11 detects and tracks objects with smoothing filters
- 🎨 **Professional Overlays** - Animated arrows with Bézier curves, styled callouts, step counters
- ⚡ **GPU Acceleration** - NVIDIA NVENC encoding, TensorRT optimization
- 💾 **Resumable Pipeline** - Each stage saves checkpoints, can resume from any point

### Visual Overlays
- **Animated Arrows** - Smooth Bézier curve animations with customizable easing
- **Callout Boxes** - Speech bubbles, rounded rectangles with drop shadows
- **Step Counters** - Progress indicators showing current step
- **Multi-Layer Compositing** - Professional quality with alpha blending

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
  - Cost: ~$0.10-0.20 per 5-minute video
  - Model: gemini-2.0-flash-exp (default)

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

### Basic Usage

Annotate a video with default template:

```bash
python -m video_annotator.cli annotate cooking_demo.mp4 --template pad_thai
```

### Full Example

```bash
python -m video_annotator.cli annotate \
    examples/videos/cooking_demo.mp4 \
    --template pad_thai \
    --output tutorial_annotated.mp4 \
    --work-dir work \
    --log-level INFO \
    --keep-work
```

### Command-Line Options

```
Arguments:
  INPUT_VIDEO          Input video file (MP4, MOV, etc.)

Options:
  -t, --template TEXT         Template name (default: pad_thai)
  -o, --output PATH          Output video path (default: output.mp4)
  -w, --work-dir PATH        Working directory (default: work)
  -l, --log-level TEXT       Log level: DEBUG, INFO, WARNING, ERROR
  --keep-work                Keep intermediate files (don't cleanup)
  --gemini-api-key TEXT      Gemini API key (or set GEMINI_API_KEY env)
  --help                     Show this message and exit
```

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
│   ├── PHASE1_COMPLETE.md      # Phase 1 completion report
│   ├── PHASE2_COMPLETE.md      # Phase 2 completion report
│   ├── PHASE3_COMPLETE.md      # Phase 3 completion report
│   └── PHASE4_COMPLETE.md      # Phase 4 completion report
│
├── src/video_annotator/         # Main source code
│   ├── pipeline/               # 5-stage pipeline
│   │   ├── stage1_scene_analysis.py
│   │   ├── stage2_detection.py
│   │   ├── stage3_understanding.py
│   │   ├── stage4_overlay_gen.py
│   │   └── stage5_enhanced_rendering.py
│   │
│   ├── models/                 # AI models
│   │   ├── yolo_detector.py   # YOLO11 object detection
│   │   └── gemini_client.py   # Gemini 2.0 API client
│   │
│   ├── templates/              # Template system
│   │   ├── base.py            # Pydantic models
│   │   └── loader.py          # Template registry
│   │
│   ├── overlays/               # Overlay generators
│   │   ├── arrows.py          # Animated arrows
│   │   └── callouts.py        # Callout boxes
│   │
│   ├── utils/                  # Utilities
│   │   ├── video_io.py        # Video I/O
│   │   ├── smoothing.py       # One Euro Filter
│   │   └── log_config.py      # Logging setup
│   │
│   └── cli.py                  # Command-line interface
│
├── templates/                   # Task templates (YAML)
│   ├── cooking/
│   │   └── pad_thai.yaml
│   └── repair/
│       └── coffee_machine.yaml
│
├── tests/                       # Test suite
│   └── test_integration.py     # Integration tests
│
├── pyproject.toml              # Project configuration
└── PLAN.md                     # Implementation plan
```

---

## 🎨 Creating Templates

Templates define the expected steps and objects for a task. They're written in YAML and stored in `templates/cooking/` or `templates/repair/`.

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

### Stage 1: Scene Analysis
- **Input:** Raw video
- **Process:** Detects scene boundaries using PySceneDetect, extracts keyframes
- **Output:** `scenes.json` with timestamps and keyframe indices
- **Duration:** ~15-30 seconds for 5-min video

### Stage 2: Object Detection
- **Input:** Video + scenes.json
- **Process:** YOLO11 detection on every frame, IoU tracking, One Euro Filter smoothing
- **Output:** `detections.json` with tracked objects and bboxes
- **Duration:** ~2-4 minutes for 5-min video (GPU)

### Stage 3: Visual Understanding
- **Input:** Video + detections.json + template
- **Process:** Samples keyframes (1 fps), sends to Gemini 2.0 with template context
- **Output:** `annotations.json` with overlay timeline
- **Duration:** ~30-60 seconds
- **Cost:** ~$0.10-0.20 per 5-min video

### Stage 4: Overlay Generation
- **Input:** annotations.json
- **Process:** Generates PNG sequences for arrows, callouts, step counters
- **Output:** PNG directories + `overlay_manifest.json`
- **Duration:** ~30-60 seconds

### Stage 5: Enhanced Rendering
- **Input:** Video + overlay_manifest.json
- **Process:** FFmpeg multi-layer compositing with h264_nvenc
- **Output:** Final annotated video (12-15 Mbps)
- **Duration:** ~2-3 minutes for 5-min video (GPU)

**Total Pipeline:** ~10 minutes for 5-minute video

---

## 📊 Performance Metrics

### Speed (5-minute 1080p30 video on RTX 4060)
- Stage 1: <30 seconds
- Stage 2: <4 minutes
- Stage 3: <60 seconds
- Stage 4: <60 seconds
- Stage 5: <3 minutes
- **Total: <10 minutes**

### GPU Utilization
- Stage 2 (Detection): 80-90% GPU usage
- Stage 5 (Rendering): 70-80% GPU usage
- Other stages: CPU-bound

### Memory Usage
- Peak VRAM: <7GB (safe for 8GB RTX 4060)
- Peak RAM: <16GB

### Cost
- Gemini API: ~$0.10-0.20 per 5-min video
- Total cloud cost: <$0.25 per video

### Quality
- Output bitrate: 12-15 Mbps (visually lossless)
- Resolution: Preserves input resolution (tested 720p-1080p)
- Overlay stability: <5px jitter after smoothing

---

## 🧪 Testing

### Run All Integration Tests

```bash
uv run python tests/test_integration.py
```

Tests cover:
- CLI commands (help, version, list-templates)
- All 5 pipeline stages
- Pipeline resumability
- Error handling

Expected output:
```
✅ ALL INTEGRATION TESTS PASSED - All 10 tests successful
Complete pipeline validated and ready for production
```

### Run Individual Stage Validations

```bash
# Stage 1: Scene Analysis
uv run python -m video_annotator.pipeline.stage1_scene_analysis

# Stage 2: Object Detection
uv run python -m video_annotator.pipeline.stage2_detection

# Stage 3: Visual Understanding
uv run python -m video_annotator.pipeline.stage3_understanding

# Stage 4: Overlay Generation
uv run python -m video_annotator.pipeline.stage4_overlay_gen

# Stage 5: Enhanced Rendering
uv run python -m video_annotator.pipeline.stage5_enhanced_rendering
```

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
python -m video_annotator.cli annotate video.mp4 --template pad_thai
```

It will skip completed stages and resume from where it failed.

---

## 📚 Documentation

- **[PLAN.md](PLAN.md)** - Complete implementation plan and architecture
- **[docs/ffmpeg_setup.md](docs/ffmpeg_setup.md)** - FFmpeg installation guide
- **[docs/PHASE1_COMPLETE.md](docs/PHASE1_COMPLETE.md)** - Phase 1 completion report
- **[docs/PHASE2_COMPLETE.md](docs/PHASE2_COMPLETE.md)** - Phase 2 completion report
- **[docs/PHASE3_COMPLETE.md](docs/PHASE3_COMPLETE.md)** - Phase 3 completion report
- **[docs/PHASE4_COMPLETE.md](docs/PHASE4_COMPLETE.md)** - Phase 4 completion report

---

## 🎯 Roadmap

### Completed (v1.0.0)
- ✅ Phase 1: Core Pipeline (Scene Analysis, Basic Rendering)
- ✅ Phase 2: Object Detection (YOLO Tracking)
- ✅ Phase 3: AI Integration (Gemini 2.0, Templates)
- ✅ Phase 4: Professional Overlays (Arrows, Callouts)
- ✅ Phase 5: Integration & Testing

### Future Enhancements (v2.0)
- 🔄 Motion tracking (arrows follow moving objects)
- 🔄 Zoom/blur effects implementation
- 🔄 SAM segmentation for precise masks
- 🔄 RAFT optical flow tracking
- 🔄 Additional templates (more recipes, repairs)
- 🔄 Web UI for easier use
- 🔄 Batch processing multiple videos

---

## 📝 License

MIT License - see LICENSE file for details

---

## 🙏 Acknowledgments

- **Gemini 2.0** - Google's multimodal AI for visual understanding
- **YOLO11** - Ultralytics object detection
- **PySceneDetect** - Scene boundary detection
- **FFmpeg** - Video processing and encoding
- **Pydantic** - Data validation
- **Typer** - CLI framework

---

## 🤝 Contributing

Contributions welcome! Please see PLAN.md for architecture details and development guidelines.

---

<div align="center">

**Made with ❤️ using AI-powered automation**

</div>
