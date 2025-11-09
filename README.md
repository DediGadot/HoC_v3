# Video Tutorial Annotator

AI-powered system for automatically annotating cooking and repair videos with professional overlays.

## Features

- **Automatic Scene Detection**: Identifies task steps in videos
- **Object Detection & Tracking**: Tracks tools, ingredients, and equipment
- **AI-Powered Understanding**: Uses Gemini 2.0 for intelligent step decomposition
- **Professional Overlays**: Animated arrows, callouts, step counters, and effects
- **Template-Based**: Pre-defined task templates for common recipes and repairs
- **GPU Accelerated**: Optimized for NVIDIA RTX GPUs

## Requirements

- Python 3.10+
- NVIDIA GPU (tested on RTX 4060, 8GB VRAM)
- CUDA 12.1+ with cuDNN
- FFmpeg 6.0+ with NVENC support
- Gemini API key

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd hoc_v3
```

2. Create virtual environment and install dependencies:
```bash
uv venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate  # Windows

uv pip install -e .
```

3. Verify FFmpeg NVENC support:
```bash
ffmpeg -encoders | grep nvenc
```

4. Set up Gemini API key:
```bash
export GEMINI_API_KEY="your-api-key-here"
```

## Quick Start

```bash
python -m video_annotator.cli annotate \
    examples/videos/cooking_demo.mp4 \
    --template pad_thai \
    --output tutorial_annotated.mp4
```

## Project Status

🚧 **In Development** - Phase 1 in progress

See [PLAN.md](PLAN.md) for detailed implementation roadmap.

## License

MIT
