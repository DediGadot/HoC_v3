# Debug Mode Guide

## Overview

The `--debug` flag enables comprehensive debug output for fast visual inspection of the annotation pipeline. It generates detailed visualizations and reports showing all detected objects, AI decisions, confidence scores, and processing details.

## Quick Start

```bash
# Enable debug mode
uv run python src/video_annotator/cli.py annotate input.mp4 --template pad_thai --debug

# Check debug outputs
ls work/debug/
```

## Debug Outputs

When `--debug` is enabled, the system generates the following files in `work/debug/`:

### 1. Comprehensive Debug Video ⭐ NEW
**File:** `comprehensive_debug.mp4`

**The ultimate debug tool** - Single video showing everything:
- **VLM/Gemini decisions** with step mapping, confidence, and active overlays
- **All rendered overlays** (arrows, callouts, warnings, progress bars)
- **Object detections** with bboxes, tracking IDs, and confidence scores
- **Scene boundaries** with visual indicators
- **Technical metrics** (frame stats, tracking quality, FPS, timestamp)

**Layout:**
- **Top Panel (80px):** VLM decisions, current step, confidence, active overlays, keyframe indicator
- **Main Video (720px):** Original video with detections + rendered overlays + scene boundaries
- **Bottom Panel (80px):** Frame progress, detection count, tracking stats, scene info, timestamp

**Resolution:** 1280x880 (original 1280x720 + 160px for info panels)

**Use cases:**
- Complete pipeline inspection in single video
- Verify AI decisions and overlay timing simultaneously
- Debug tracking and detection issues with full context
- Demonstrate entire system behavior for stakeholders

### 2. Simple Detection Debug Video
**File:** `stage2_detections_simple.mp4`

Lightweight video showing only object detections with:
- **Bounding boxes** for every detected object
- **Object IDs** for tracked objects (persistent across frames)
- **Class names** (e.g., "carrot", "knife", "bowl")
- **Confidence scores** (color-coded: green=high, orange=medium, red=low)
- **Tracking confidence** for tracked objects
- **Velocity vectors** showing object movement
- **Frame numbers** and detection counts

**Use cases:**
- Verify that objects are being detected correctly
- Check if tracking is working (objects keep same ID across frames)
- Identify false positives or missed detections
- Debug bbox jitter issues
- Validate smoothing effectiveness

### 3. Gemini Analysis Visualization
**File:** `stage3_gemini_analysis.jpg`

Visual grid showing:
- **12 keyframes** sent to Gemini for analysis
- **Frame numbers** for each keyframe
- **Step mappings** detected by AI
- **Confidence scores** for each step (color-coded)
- **Object mappings** count

**Use cases:**
- Understand which frames Gemini analyzed
- Verify step detection accuracy
- Check confidence scores for AI decisions
- Debug template matching issues

### 4. Raw Gemini Response
**File:** `stage3_gemini_raw_response.json`

Complete JSON response from Gemini API containing:
- Full text response (before parsing)
- All step mappings with frames and confidence
- All object mappings with bboxes and actions
- Template matching decisions
- Any additional metadata

**Use cases:**
- Debug parsing errors
- Improve prompts by seeing raw AI output
- Validate confidence scores
- Understand AI reasoning process

### 5. Comprehensive HTML Report
**File:** `pipeline_debug_report.html`

Interactive HTML report with:
- **Pipeline statistics** (total frames, scenes, objects, steps)
- **Scene analysis table** with motion scores
- **Detection summary** with tracking confidence
- **Sample frame detections** with bboxes
- **Gemini analysis section** with template match accuracy
- **Step detection timeline** with frame ranges and overlay counts
- **Raw Gemini response** (first 2000 chars)

**Use cases:**
- Quick overview of entire pipeline
- Share debug info with team
- Document processing results
- Identify bottlenecks or issues

## Example Debug Workflow

### 1. Run Pipeline with Debug
```bash
uv run python src/video_annotator/cli.py annotate pad-thai_v3.mp4 \
    --template pad_thai \
    --output output.mp4 \
    --debug
```

### 2. Check Comprehensive Debug Video
```bash
# Play comprehensive debug video (ALL features)
mpv work/debug/comprehensive_debug.mp4

# This shows:
# - VLM decisions panel (top): steps, confidence, active overlays
# - Main video: detections + rendered overlays + scene boundaries
# - Metrics panel (bottom): frame stats, tracking, FPS
```

### 3. Check Detection Quality
```bash
# Play simple detection video (detections only)
mpv work/debug/stage2_detections_simple.mp4

# Look for:
# - Are all important objects detected?
# - Do objects keep same ID across frames?
# - Are confidence scores reasonable?
# - Is tracking smooth or jittery?
```

### 4. Validate AI Understanding
```bash
# Open Gemini visualization
eog work/debug/stage3_gemini_analysis.jpg

# Check:
# - Which keyframes were analyzed?
# - Are steps detected at correct times?
# - Are confidence scores high (>0.8)?

# Review raw response
cat work/debug/stage3_gemini_raw_response.json | jq .
```

### 5. Review Complete Report
```bash
# Open HTML report in browser
firefox work/debug/pipeline_debug_report.html

# Review:
# - Overall statistics
# - Scene analysis quality
# - Detection summary
# - Step mappings timeline
```

## Debug Output Details

### Detection Video Annotations

**Color Coding:**
- **Green bbox**: High confidence detection (>0.8)
- **Orange bbox**: Medium confidence (0.5-0.8)
- **Red bbox**: Low confidence (<0.5)
- **Thick border**: Tracked object (has consistent ID)
- **Thin border**: New/untracked detection

**Labels:**
Format: `<class> | ID:<object_id> | <conf> | T:<tracking_conf>`

Example: `carrot | ID:obj_0_1 | 0.92 | T:0.87`
- Class: carrot
- Object ID: obj_0_1 (consistent across frames)
- Detection confidence: 0.92 (92%)
- Tracking confidence: 0.87 (87%)

### HTML Report Sections

1. **Pipeline Statistics**
   - Total frames processed
   - Number of scenes detected
   - Unique objects tracked
   - Steps annotated

2. **Scene Analysis**
   - Table of all scenes with frame ranges
   - Duration and motion scores
   - Helps validate scene boundary detection

3. **Object Detection Summary**
   - Average tracking confidence
   - Number of lost tracks
   - Model used (e.g., yolov11n.engine)
   - Sample frame with all detections

4. **Gemini AI Analysis**
   - Model name and version
   - Template match accuracy
   - Step detection timeline
   - Frame ranges for each step

5. **Raw Gemini Response**
   - First 2000 characters of raw response
   - Full response available in separate JSON file

## Common Debug Scenarios

### Scenario 1: Objects Not Detected

**Problem:** Important objects missing from output video

**Debug steps:**
1. Check `stage2_detections_debug.mp4`
2. Look for object in frames - is it there?
3. If missing: YOLO model may not recognize object class
4. If present but low confidence: Adjust confidence threshold in Stage 2

### Scenario 2: Wrong Step Mappings

**Problem:** AI assigns overlays to wrong steps

**Debug steps:**
1. Check `stage3_gemini_analysis.jpg`
2. Review confidence scores - are they low (<0.7)?
3. Check `stage3_gemini_raw_response.json`
4. Improve template definitions in YAML
5. Add more specific object descriptions

### Scenario 3: Tracking Jumps/Jitter

**Problem:** Object IDs change or bboxes jump around

**Debug steps:**
1. Play `stage2_detections_debug.mp4`
2. Watch specific object - does ID stay consistent?
3. Check velocity vectors - are they smooth?
4. If jittery: Adjust One Euro Filter parameters in `smoothing.py`
5. If IDs change: Adjust IoU threshold in Stage 2 tracking

### Scenario 4: Low Gemini Confidence

**Problem:** Template match accuracy <0.8

**Debug steps:**
1. Check HTML report - which steps have low confidence?
2. Review `stage3_gemini_analysis.jpg` - are keyframes clear?
3. Check raw response - what did Gemini actually see?
4. Improve template:
   - Add more specific object descriptions
   - Include visual cues (colors, shapes)
   - Refine step descriptions
   - Add duration estimates

## Performance Impact

Debug mode adds minimal overhead:

| Operation | Normal | Debug | Overhead |
|-----------|--------|-------|----------|
| Stage 2 | 2-4 min | 2-4 min | ~0% |
| Stage 3 | 30-60s | 30-60s | ~0% |
| Debug Video Gen | - | 1-2 min | New |
| Debug Viz Gen | - | <5s | New |
| HTML Report | - | <1s | New |

**Total overhead:** ~1-2 minutes for complete debug output

## Best Practices

1. **Always use debug mode during development**
   - Catches issues early
   - Provides evidence for fixes
   - Documents pipeline behavior

2. **Share debug outputs when reporting issues**
   - HTML report for overview
   - Debug video for detection issues
   - Raw Gemini response for AI issues

3. **Review debug outputs after major changes**
   - Template modifications
   - Parameter adjustments
   - Model upgrades

4. **Archive debug outputs for important runs**
   - Keep HTML reports as documentation
   - Save debug videos for comparison
   - Retain Gemini responses for prompt improvement

## File Size Estimates

For a 5-minute 1080p30 video:

- `comprehensive_debug.mp4`: ~100-200 MB (all features + higher resolution)
- `stage2_detections_simple.mp4`: ~50-100 MB (detections only)
- `stage3_gemini_analysis.jpg`: ~500 KB
- `stage3_gemini_raw_response.json`: ~10-50 KB
- `pipeline_debug_report.html`: ~10-20 KB

**Total:** ~150-300 MB additional storage per video

**Note:** For 24-second test video, comprehensive debug is ~30 MB

## Tips & Tricks

### Quick Visual Inspection
```bash
# Watch debug video at 2x speed
mpv --speed=2 work/debug/stage2_detections_debug.mp4

# Open all visualizations at once
eog work/debug/*.jpg &
firefox work/debug/*.html &
```

### Extract Specific Frame from Debug Video
```bash
# Extract frame 100
ffmpeg -i work/debug/stage2_detections_debug.mp4 \
    -vf "select=eq(n\,100)" -vframes 1 frame_100.png
```

### Compare Debug Videos
```bash
# Play side-by-side (requires mpv)
mpv work/debug/stage2_detections_debug.mp4 \
    output_phase2_complete.mp4 \
    --lavfi-complex="[vid1][vid2]hstack[vo]"
```

### Search Gemini Response
```bash
# Find all confidence scores
cat work/debug/stage3_gemini_raw_response.json | \
    jq '.raw_gemini_response' | \
    grep -oP 'confidence["\s:]+\K[0-9.]+' | \
    sort -n
```

## Troubleshooting

### Debug files not generated

**Check:**
1. Debug mode enabled: `--debug` flag present
2. Pipeline completed: All 5 stages ran successfully
3. Permissions: Can write to `work/debug/` directory

### HTML report shows no data

**Possible causes:**
1. JSON files missing or corrupted
2. Pipeline stages skipped (cached results loaded)
3. Check log file for errors during report generation

### Debug video is black/empty

**Possible causes:**
1. Video codec issue: Try different player (mpv, vlc)
2. No detections: Check detections JSON file
3. Frame mismatch: Verify video file and detections align

## Integration with CI/CD

Debug mode can be integrated into automated testing:

```bash
#!/bin/bash
# test_pipeline.sh

# Run with debug
uv run python src/video_annotator/cli.py annotate test.mp4 \
    --template test_template \
    --debug

# Check debug outputs exist
test -f work/debug/stage2_detections_debug.mp4 || exit 1
test -f work/debug/pipeline_debug_report.html || exit 1

# Parse confidence from HTML
CONFIDENCE=$(grep -oP 'template_matched_accuracy["\s:]+\K[0-9.]+' \
    work/debug/pipeline_debug_report.html)

# Fail if confidence too low
if (( $(echo "$CONFIDENCE < 0.7" | bc -l) )); then
    echo "Template match confidence too low: $CONFIDENCE"
    exit 1
fi

echo "Pipeline test passed (confidence: $CONFIDENCE)"
```

## See Also

- [PLAN.md](PLAN.md) - Complete implementation plan
- [PHASE_2_IMPLEMENTATION_PROOF.md](PHASE_2_IMPLEMENTATION_PROOF.md) - Phase 2 features
- [COMPLETE_IMPLEMENTATION_SUMMARY.md](COMPLETE_IMPLEMENTATION_SUMMARY.md) - Executive summary
