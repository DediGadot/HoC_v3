# Annotation Management Guide

## Overview

This guide explains how to manage VLM-generated annotations for consistent professional mode video outputs. Understanding annotation management is crucial for maintaining reproducible, high-quality tutorial videos.

---

## Table of Contents

1. [Understanding Annotations](#understanding-annotations)
2. [The Consistency Challenge](#the-consistency-challenge)
3. [Locking Annotations](#locking-annotations)
4. [Workflow Examples](#workflow-examples)
5. [Troubleshooting](#troubleshooting)
6. [Advanced Usage](#advanced-usage)

---

## Understanding Annotations

### What Are Annotations?

Annotations are VLM-generated structured breakdowns of your tutorial video:

```json
{
  "task_name": "Basic Vegetable Stir-fry",
  "annotations": [
    {
      "step_id": 1,
      "title": "Prepare and Chop Vegetables",
      "start_frame": 0,
      "end_frame": 59,
      "confidence": 0.95,
      "description": "Chop bell peppers and onions into uniform pieces..."
    }
  ]
}
```

### Annotation Types

The pipeline generates several annotation files:

| File | Purpose | Used By Pipeline? |
|------|---------|-------------------|
| `{video}_annotations.json` | Main annotations file | ✅ **YES** - Always used |
| `approved_annotations.json` | **Locked** annotations | ✅ **YES** - Takes priority |
| `pass1_draft.json` | Checkpoint: Initial discovery | ❌ Reference only |
| `pass2_refined.json` | Checkpoint: After critique | ❌ Reference only |
| `pass3_final.json` | Checkpoint: Final pass | ❌ Reference only |
| `rejected_annotations.json` | Low confidence steps (<0.7) | ❌ Reference only |

---

## The Consistency Challenge

### Why Do Annotations Vary?

VLM analysis uses **temperature=0.3** (was 0.7 before v1.1.0) which allows some creativity in task interpretation:

**Same Video, Different Runs**:
```
Run 1 (Monday):
  ✓ Task: "Basic Vegetable Stir-fry"
  ✓ Steps: 3
  ✓ Duration: ~30s per step

Run 2 (Tuesday):
  ✓ Task: "Chopping and Sautéing Mixed Vegetables"  ← Different name!
  ✓ Steps: 5  ← Different count!
  ✓ Duration: ~15s per step
```

### Impact on Professional Mode

Different annotations = different visual overlays:

| Annotation Count | Step Counter Display | Impact |
|------------------|---------------------|--------|
| 3 steps | "1/3", "2/3", "3/3" | User expects 3-step process |
| 5 steps | "1/5", "2/5", "3/5", "4/5", "5/5" | User expects 5-step process |

**Problem**: If you regenerate the video, users see inconsistent step counts!

---

## Locking Annotations

### The Solution: Approved Annotations

Lock annotations after verifying quality to ensure **100% consistency** across runs.

### Step 1: Generate Initial Annotations

```bash
uv run python -m video_annotator.cli annotate video.mp4 --use-nextgen
```

**Output**:
```
🚀 Running NEXTGEN 3-pass analysis...
✅ Stage 3 complete: 3 annotations generated
📊 NEXTGEN checkpoints saved:
  - pass1_draft.json (initial discovery)
  - pass2_refined.json (self-critique)
  - pass3_final.json (predictive + adaptive)
  - approved_annotations.json (confidence filtered ≥0.7)
```

### Step 2: Review Annotations

Manually inspect the generated annotations:

```bash
# View annotation summary
jq '.task_name, .annotations[] | .title' work/{video}_annotations.json

# Example output:
# "Basic Vegetable Stir-fry"
# "Prepare and Chop Vegetables"
# "Transfer Chopped Vegetables to Pan"
# "Stir-fry Vegetables"
```

**Quality Checklist**:
- ✅ Task name accurately describes the video
- ✅ Step count feels appropriate (not too granular, not too coarse)
- ✅ Step titles are clear and actionable
- ✅ All steps have confidence ≥0.70
- ✅ Frame ranges cover the entire video

### Step 3: Lock Annotations

Once satisfied, lock them:

```bash
uv run python -m video_annotator.cli lock-annotations video.mp4
```

**Output**:
```
======================================================================
Annotation Summary:
  Task: Basic Vegetable Stir-fry
  Steps: 3
======================================================================
  1. Prepare and Chop Vegetables (confidence: 0.95)
  2. Transfer Chopped Vegetables to Pan (confidence: 0.92)
  3. Stir-fry Vegetables (confidence: 0.96)
======================================================================
✅ Locked 3 annotations to: work/approved_annotations.json
Future professional mode runs will use these locked annotations
```

### Step 4: Generate Professional Video

Professional mode will now **always use** the locked annotations:

```bash
uv run python -m video_annotator.cli annotate video.mp4 \
    --use-nextgen --professional-mode --output output_professional.mp4
```

**You'll see**:
```
✅ Found approved_annotations.json - using LOCKED annotations for consistency
Using 3 locked annotations
✅ Using approved (locked) annotations - professional output will be consistent
```

---

## Workflow Examples

### Workflow 1: First-Time Video Processing

```bash
# Generate annotations
uv run python -m video_annotator.cli annotate cooking.mp4 --use-nextgen

# Review output
jq '.annotations[] | {title, confidence}' work/cooking_annotations.json

# Lock if satisfied
uv run python -m video_annotator.cli lock-annotations cooking.mp4

# Generate professional video
uv run python -m video_annotator.cli annotate cooking.mp4 \
    --use-nextgen --professional-mode --output cooking_pro.mp4
```

### Workflow 2: Regenerating with Locked Annotations

```bash
# Delete old video
rm output_professional.mp4

# Regenerate (will use locked annotations automatically)
uv run python -m video_annotator.cli annotate video.mp4 \
    --use-nextgen --professional-mode --output output_professional.mp4

# Result: IDENTICAL step counts and messages as before
```

### Workflow 3: Starting Fresh (Unlocking)

```bash
# Remove locked annotations
rm work/approved_annotations.json

# Remove regular annotations to force regeneration
rm work/{video}_annotations.json

# Regenerate with fresh VLM analysis
uv run python -m video_annotator.cli annotate video.mp4 --use-nextgen

# Review and lock new annotations
uv run python -m video_annotator.cli lock-annotations video.mp4
```

### Workflow 4: A/B Testing Different Annotations

```bash
# Generate Option A
uv run python -m video_annotator.cli annotate video.mp4 --use-nextgen
cp work/video_annotations.json work/annotations_optionA.json

# Generate Option B (delete and regenerate)
rm work/video_annotations.json work/approved_annotations.json
uv run python -m video_annotator.cli annotate video.mp4 --use-nextgen
cp work/video_annotations.json work/annotations_optionB.json

# Compare
diff <(jq '.annotations[].title' work/annotations_optionA.json) \
     <(jq '.annotations[].title' work/annotations_optionB.json)

# Lock your preferred version
cp work/annotations_optionA.json work/video_annotations.json
uv run python -m video_annotator.cli lock-annotations video.mp4
```

---

## Troubleshooting

### Issue: "No annotations found"

**Error**:
```
❌ No annotations found: work/video_annotations.json
Run annotate command first to generate annotations
```

**Solution**:
```bash
# Generate annotations first
uv run python -m video_annotator.cli annotate video.mp4 --use-nextgen

# Then lock them
uv run python -m video_annotator.cli lock-annotations video.mp4
```

### Issue: Annotations Keep Changing

**Symptom**: Different step counts on each run

**Diagnosis**:
```bash
# Check if approved annotations exist
ls -lh work/approved_annotations.json

# If missing:
# ls: cannot access 'work/approved_annotations.json': No such file or directory
```

**Solution**:
```bash
# Lock current annotations
uv run python -m video_annotator.cli lock-annotations video.mp4
```

### Issue: Low Quality Annotations

**Symptom**: Steps are too granular (8+ steps) or too coarse (1-2 steps)

**Solution 1 - Regenerate**:
```bash
# Delete and try again
rm work/{video}_annotations.json work/approved_annotations.json
uv run python -m video_annotator.cli annotate video.mp4 --use-nextgen

# Temperature=0.3 provides consistency, but VLM may still choose different granularity
```

**Solution 2 - Manual Editing** (Advanced):
```bash
# Edit annotations manually
nano work/{video}_annotations.json

# Adjust:
# - Step titles
# - Frame ranges
# - Confidence scores (keep ≥0.70)

# Lock edited version
uv run python -m video_annotator.cli lock-annotations video.mp4
```

### Issue: Overlays Missing at Certain Frames

**Symptom**:
```
⚠️  6 frames without overlays: [59, 103, 572, 573, 574, 575]
```

**Diagnosis**: Frame coverage validation shows gaps

**Expected Gaps**:
- Transition frames between steps (1-2 frames) - **NORMAL**
- Final frames of video after action completes - **NORMAL**

**Unexpected Gaps**:
- Large gaps (10+ consecutive frames) - **ISSUE**

**Solution for Large Gaps**:
```bash
# Check annotation frame ranges
jq '.annotations[] | {title, start_frame, end_frame}' work/{video}_annotations.json

# Look for gaps between end_frame and next start_frame
# Example issue:
# Step 1: frames 0-50
# Step 2: frames 75-100  ← Gap: frames 51-74 (24 frames!)

# Regenerate or manually edit frame ranges
```

---

## Advanced Usage

### Custom Confidence Threshold

Professional mode only shows annotations with confidence ≥0.70. To adjust:

**Temporary** (for testing):
```bash
# Edit stage4_overlay_gen.py temporarily
nano src/video_annotator/pipeline/stage4_overlay_gen.py

# Find line ~354:
if step_confidence < 0.70:

# Change to:
if step_confidence < 0.60:  # Lower threshold
```

**Permanent** (add CLI flag - future enhancement):
```bash
# Future feature:
uv run python -m video_annotator.cli annotate video.mp4 \
    --use-nextgen --professional-mode --min-confidence 0.60
```

### Batch Processing

Lock annotations for multiple videos:

```bash
#!/bin/bash
for video in videos/*.mp4; do
    echo "Processing: $video"
    stem=$(basename "$video" .mp4)

    # Generate if not exists
    if [[ ! -f "work/${stem}_annotations.json" ]]; then
        uv run python -m video_annotator.cli annotate "$video" --use-nextgen
    fi

    # Lock annotations
    uv run python -m video_annotator.cli lock-annotations "$video"

    # Generate professional video
    uv run python -m video_annotator.cli annotate "$video" \
        --use-nextgen --professional-mode --output "output/${stem}_pro.mp4"
done
```

### Annotation Version Control

Track annotation changes over time:

```bash
# Initialize git tracking for annotations
cd work/
git init
git add approved_annotations.json
git commit -m "Initial approved annotations - 3 steps"

# After making changes:
git diff approved_annotations.json
git commit -am "Updated step 2 title for clarity"
git log --oneline approved_annotations.json
```

---

## Best Practices

### 1. Always Lock Annotations for Production

```bash
# Development workflow:
annotate → review → lock → professional mode

# NOT:
annotate → professional mode (annotations may vary!)
```

### 2. Document Your Approval Decision

```bash
# Add a note when locking
uv run python -m video_annotator.cli lock-annotations video.mp4

# Then:
echo "Approved 2025-11-14: 3 steps, clear titles, good granularity" >> work/APPROVAL_LOG.txt
```

### 3. Test Before Locking

```bash
# Generate preview video first
uv run python -m video_annotator.cli annotate video.mp4 \
    --use-nextgen --professional-mode --output preview.mp4

# Watch preview.mp4

# If satisfied:
uv run python -m video_annotator.cli lock-annotations video.mp4
```

### 4. Keep Backups

```bash
# Before unlocking/regenerating:
cp work/approved_annotations.json work/approved_annotations_backup_$(date +%Y%m%d).json
```

### 5. Validate Frame Coverage

Check logs for coverage warnings:

```
✅ 100% frame coverage - all frames have overlays  ← GOOD
⚠️  12 frames without overlays: [...]              ← Review needed
```

---

## Summary

**Key Takeaways**:

1. **Annotations change between runs** due to VLM temperature (0.3)
2. **Lock annotations** after verifying quality: `lock-annotations video.mp4`
3. **Professional mode uses locked annotations** automatically
4. **Unlocking** = delete `approved_annotations.json`
5. **Validation** checks frame coverage and warns about gaps

**Recommended Workflow**:
```
Generate → Review → Lock → Professional Mode → (Consistent Forever)
```

**Next Steps**:
- Read [VISUAL_COMPARISON.md](./VISUAL_COMPARISON.md) for professional mode vs NEXTGEN comparison
- Check [README.md](./README.md) for complete CLI reference
