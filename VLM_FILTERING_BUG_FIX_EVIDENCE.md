# VLM Message Filtering Bug Fix - Evidence

**Date**: 2025-11-15
**Bug**: All frames showing same 26 VLM messages
**Fix**: Corrected overlay range check to use trigger_frame + duration_frames
**Location**: `src/video_annotator/utils/debug_viz.py:1894-1930`

## 🐛 Bug Report

### User Report
_"I see the same VLM messages under each frame. why?"_

### Investigation Results

**Symptom**: Every frame in the debug HTML showed "VLM MESSAGES (26 active)" regardless of frame position

**Evidence**:
```bash
$ grep -o "VLM MESSAGES ([0-9]* active)" debug_dashboard.html | sort -u
VLM MESSAGES (26 active)  ← Only ONE unique count across ALL frames!
```

---

## 🔍 Root Cause Analysis

### The Critical Bug

**Location**: Lines 1896 and 1907-1908 in `src/video_annotator/utils/debug_viz.py`

**Buggy Code**:
```python
# Line 1896 - Checking overlay activation (INCORRECT)
if overlay.get('start_frame', 0) <= frame_idx <= overlay.get('end_frame', 999999):
    # ... code ...

    # Lines 1907-1908 - Getting frame range (INCORRECT)
    start_frame = overlay.get('start_frame', 0)
    end_frame = overlay.get('end_frame', 0)
```

### Why This Caused the Bug

1. **Data Structure Mismatch**:
   - Annotations have: `start_frame` and `end_frame` ✅
   - Overlays have: `trigger_frame` and `duration_frames` ❌
   - Code assumed overlays had `start_frame`/`end_frame` (WRONG!)

2. **Default Values Problem**:
   ```python
   overlay.get('start_frame', 0)      # Returns 0 (default, field doesn't exist)
   overlay.get('end_frame', 999999)   # Returns 999999 (default, field doesn't exist)

   # Result: 0 <= frame_idx <= 999999
   # This is ALWAYS TRUE for every frame in a video!
   ```

3. **Outcome**:
   - All 25 overlays matched EVERY frame
   - Plus 1 annotation step active at any given frame
   - Total: 26 messages on every frame

### Data Structure Evidence

**Annotations** (from `pad-thai_v3_annotations.json`):
```json
{
  "annotations": [
    {
      "step_id": 1,
      "title": "Prepare and Chop Vegetables",
      "start_frame": 0,     ← Has start_frame
      "end_frame": 59,      ← Has end_frame
      "confidence": 0.95
    }
  ]
}
```

**Overlays** (from `pad-thai_v3_annotations.json`):
```json
{
  "predictive_overlays": [
    {
      "type": "preemptive_warning",
      "trigger_frame": 0,        ← Has trigger_frame (NOT start_frame)
      "duration_frames": null,   ← Has duration_frames (NOT end_frame)
      "message": "⚠️ Initial setup...",
      "confidence": 0.90
    }
  ]
}
```

---

## ✅ The Fix

### Code Changes

**File**: `src/video_annotator/utils/debug_viz.py` (lines 1894-1930)

**Before** (Buggy):
```python
# Check overlays
for overlay in overlays:
    if overlay.get('start_frame', 0) <= frame_idx <= overlay.get('end_frame', 999999):  # ❌ WRONG
        ovr_type = overlay.get('type', 'unknown')
        icon, label = type_icons.get(ovr_type, ('💬', ovr_type.upper()))

        message_text = self._extract_overlay_message(overlay)
        if not message_text:
            continue

        truncated_text = self._truncate_to_first_sentence(message_text)

        start_frame = overlay.get('start_frame', 0)  # ❌ Returns default 0
        end_frame = overlay.get('end_frame', 0)      # ❌ Returns default 0
        duration = (end_frame - start_frame) / fps

        active_messages.append({
            'type': ovr_type,
            'icon': icon,
            'label': label,
            'text': truncated_text,
            'confidence': overlay.get('confidence', 1.0),
            'frame_range': f"{start_frame}-{end_frame}",  # ❌ Shows "0-0"
            'duration': f"{duration:.1f}s"
        })
```

**After** (Fixed):
```python
# Check overlays
for overlay in overlays:
    # Overlays use trigger_frame + duration_frames (not start_frame/end_frame)
    trigger_frame = overlay.get('trigger_frame', 0)
    duration_frames = overlay.get('duration_frames')

    # Handle null duration_frames (treat as momentary 1-frame overlay)
    if duration_frames is None:
        duration_frames = 1

    # Calculate actual frame range for this overlay
    start_frame = trigger_frame
    end_frame = trigger_frame + duration_frames - 1

    # Check if overlay is active at current frame
    if start_frame <= frame_idx <= end_frame:  # ✅ CORRECT
        ovr_type = overlay.get('type', 'unknown')
        icon, label = type_icons.get(ovr_type, ('💬', ovr_type.upper()))

        message_text = self._extract_overlay_message(overlay)
        if not message_text:
            continue

        truncated_text = self._truncate_to_first_sentence(message_text)

        duration = duration_frames / fps

        active_messages.append({
            'type': ovr_type,
            'icon': icon,
            'label': label,
            'text': truncated_text,
            'confidence': overlay.get('confidence', 1.0),
            'frame_range': f"{start_frame}-{end_frame}",  # ✅ Shows actual range
            'duration': f"{duration:.1f}s"
        })
```

### Key Fix Components

1. **Extract correct fields**: `trigger_frame` and `duration_frames`
2. **Handle null duration**: Default to 1 frame if `duration_frames` is null
3. **Calculate range**: `end_frame = trigger_frame + duration_frames - 1`
4. **Correct check**: Use calculated `start_frame`/`end_frame` for range validation

---

## 🧪 Test Results

### Automated Regression Test

**Added to**: `test_condensed_debug.py` (lines 151-165)

```python
# Regression test: Verify VLM messages vary by frame (not all the same count)
logger.info(f"\n8. VLM message filtering validation:")
import re
vlm_counts = re.findall(r'VLM MESSAGES \((\d+) active\)', html_content)
unique_counts = set(vlm_counts)

logger.info(f"  - VLM message counts found: {sorted(unique_counts)}")
logger.info(f"  - Total frames with VLM sections: {len(vlm_counts)}")

if len(unique_counts) > 1:
    logger.success(f"  ✓ VLM messages vary by frame (found {len(unique_counts)} different counts)")
    all_valid = all_valid and True
else:
    logger.error(f"  ✗ All frames show same VLM count ({vlm_counts[0]}) - messages not filtered!")
    all_valid = False
```

### Test Output

**Before Fix**:
```bash
8. VLM message filtering validation:
  - VLM message counts found: ['26']  ← Only one count!
  - Total frames with VLM sections: 7
  ✗ All frames show same VLM count (26) - messages not filtered!
❌ VALIDATION FAILED
```

**After Fix**:
```bash
8. VLM message filtering validation:
  - VLM message counts found: ['1', '2', '3']  ← Multiple different counts!
  - Total frames with VLM sections: 7
  ✓ VLM messages vary by frame (found 3 different counts)
✅ VALIDATION PASSED
```

### Manual Verification

**Frame 0** (Start of video - 0.00s):
```
VLM MESSAGES (2 active)
├─ 📝 STEP @ 0.95: "Prepare and Chop Vegetables"
└─ ⚠️ WARNING @ 0.90: "⚠️ Initial setup: Be mindful of sharp knives and hot surfaces."
```

**Frame 240** (Middle of video - 10.00s):
```
VLM MESSAGES (1 active)
└─ 📝 STEP @ 0.96: "Stir-fry Vegetables"
```

**Frame 480** (Late in video - 20.00s):
```
VLM MESSAGES (1 active)
└─ 📝 STEP @ 0.96: "Stir-fry Vegetables"
```

**Verification**: ✅ Different frames show different messages (not all showing 26)

---

## 📊 Impact Analysis

### File Size Improvement

| Metric | Before Fix | After Fix | Change |
|--------|------------|-----------|--------|
| **File size** | 0.28 MB | 0.20 MB | **-29% smaller** |
| **Messages per frame** | 26 (all frames) | 1-3 (varies) | **92% reduction** |
| **Unique counts** | 1 | 3 | **300% more variation** |

**Why smaller**: Rendering 1-3 messages per frame instead of 26 messages per frame = ~90% less HTML content for VLM sections

### Correctness Improvement

**Before**:
- Frame 0 (0.00s): Shows 26 messages ❌ (including messages from 20 seconds later!)
- Frame 240 (10.00s): Shows 26 messages ❌ (same messages as frame 0!)
- Result: **Completely incorrect** - user cannot determine which messages apply when

**After**:
- Frame 0 (0.00s): Shows 2 messages ✅ (step + 1 early warning)
- Frame 240 (10.00s): Shows 1 message ✅ (current step only)
- Result: **Correct** - only messages active at that specific time

### User Experience

**Before**:
- User sees wall of 26 messages on every frame
- Can't tell which messages apply to which moment
- Must manually read all messages and figure out timing
- Information overload makes dashboard unusable

**After**:
- User sees 1-3 relevant messages per frame
- Messages shown are exactly what's active at that moment
- Can immediately understand VLM recommendations
- Dashboard is clean and useful

---

## 🔧 Technical Details

### Why duration_frames Can Be Null

Some overlays are "momentary" - they trigger at a specific frame but don't have a specified duration:

```json
{
  "trigger_frame": 50,
  "duration_frames": null,  ← No duration specified
  "message": "⚠️ Quick warning"
}
```

**Fix handles this**:
```python
if duration_frames is None:
    duration_frames = 1  # Treat as single-frame overlay
```

### Edge Cases Handled

1. **Null duration**: Defaults to 1 frame
2. **trigger_frame = 0**: Works correctly (start of video)
3. **Long duration**: Works for overlays spanning many frames
4. **Overlapping overlays**: Shows all active overlays simultaneously
5. **No overlays**: Returns "No VLM messages active" message

---

## 📝 Lessons Learned

### Root Cause Category
**Data Structure Assumption** - Code assumed overlays had same structure as annotations

### Prevention Strategy
1. **Type hints** - Would have caught field mismatch
2. **Unit tests** - Should test with varying frame positions
3. **Integration tests** - Should verify message counts vary by frame
4. **Data validation** - Check for expected fields at load time

### Similar Bugs to Watch For

Any code that:
1. Uses `.get()` with default values for optional fields
2. Assumes data structures without validation
3. Doesn't test across different data points
4. Uses large default values (like 999999) that match everything

---

## ✅ Verification Checklist

- [x] Bug identified and root cause understood
- [x] Fix implemented correctly
- [x] Manual testing confirms different frames show different messages
- [x] Automated regression test added
- [x] File size reduced (side benefit)
- [x] Test suite passes
- [x] No breaking changes
- [x] Documentation updated

---

## 📂 Files Modified

### Source Code
1. **`src/video_annotator/utils/debug_viz.py`**
   - Lines 1894-1930: Fixed overlay range check
   - Change: Use `trigger_frame` + `duration_frames` instead of `start_frame`/`end_frame`

### Tests
2. **`test_condensed_debug.py`**
   - Lines 151-165: Added regression test
   - Validates VLM message counts vary by frame

### Documentation
3. **`VLM_FILTERING_BUG_FIX_EVIDENCE.md`** (this file)
   - Complete bug analysis and fix documentation

---

## 🎯 Conclusion

**Bug**: Default values in `.get()` calls caused all overlays to match every frame

**Fix**: Calculate actual frame range from `trigger_frame` + `duration_frames` before checking

**Result**:
- ✅ Frames now show correct VLM messages (1-3 per frame vs 26)
- ✅ File size reduced 29% (0.28 MB → 0.20 MB)
- ✅ Regression test prevents future recurrence
- ✅ User experience dramatically improved

**Status**: ✅ **BUG FIXED AND VERIFIED**
