"""
Confidence Scoring and Validation Module

This module implements multi-factor confidence scoring for video annotations,
combining signals from multiple sources to determine annotation reliability.

Confidence Sources:
- VLM confidence (from Gemini): How confident the AI is in its understanding
- Detection confidence (from YOLO): How confident object detection is
- Temporal consistency: How consistent the annotation is across frames
- Position accuracy: How well the annotation aligns with detected objects

Third-party packages:
- pydantic: https://docs.pydantic.dev/
- numpy: https://numpy.org/doc/

Sample input: Annotation with multiple confidence signals
Expected output: Aggregated confidence score with approval decision
"""

from typing import Dict, List, Any, Optional, Literal
from pydantic import BaseModel, Field
import numpy as np
from loguru import logger


# Confidence thresholds
CONFIDENCE_THRESHOLDS = {
    "auto_approve": 0.85,      # Automatically render without review
    "manual_review": 0.70,     # Flag for human review but include
    "auto_reject": 0.50        # Discard completely
}

# Confidence weights (sum to 1.0)
CONFIDENCE_WEIGHTS = {
    "vlm_confidence": 0.4,        # VLM understanding is most important
    "detection_confidence": 0.3,   # Object detection quality matters
    "temporal_consistency": 0.2,   # Consistency across frames
    "position_accuracy": 0.1       # Alignment with detected objects
}


class ConfidenceSignals(BaseModel):
    """
    Raw confidence signals from multiple sources.

    Attributes:
        vlm_confidence: Confidence from VLM (0-1)
        detection_confidence: Object detection confidence (0-1)
        temporal_consistency: Consistency across frames (0-1)
        position_accuracy: IoU with detected objects (0-1)
    """
    vlm_confidence: float = Field(..., ge=0.0, le=1.0, description="VLM confidence score")
    detection_confidence: float = Field(default=0.5, ge=0.0, le=1.0, description="YOLO detection confidence")
    temporal_consistency: float = Field(default=0.5, ge=0.0, le=1.0, description="Frame-to-frame consistency")
    position_accuracy: float = Field(default=0.5, ge=0.0, le=1.0, description="Position alignment accuracy")


class ConfidenceScore(BaseModel):
    """
    Aggregated confidence score with decision.

    Attributes:
        aggregate_score: Weighted average of all signals (0-1)
        decision: auto_approve, manual_review, or auto_reject
        signals: Breakdown of individual confidence signals
        reasoning: Explanation of decision
    """
    aggregate_score: float = Field(..., ge=0.0, le=1.0, description="Final confidence score")
    decision: Literal["auto_approve", "manual_review", "auto_reject"] = Field(..., description="Approval decision")
    signals: ConfidenceSignals = Field(..., description="Individual confidence signals")
    reasoning: str = Field(..., description="Explanation of decision")
    weights_used: Dict[str, float] = Field(..., description="Weights used in calculation")


class RejectionReport(BaseModel):
    """
    Report for rejected annotations.

    Attributes:
        total_annotations: Total number of annotations processed
        approved_count: Number of auto-approved annotations
        review_count: Number flagged for manual review
        rejected_count: Number auto-rejected
        approval_rate: Percentage approved (approved + review)
        rejection_reasons: Breakdown of why annotations were rejected
    """
    total_annotations: int = Field(..., description="Total annotations processed")
    approved_count: int = Field(..., description="Auto-approved annotations")
    review_count: int = Field(..., description="Manual review required")
    rejected_count: int = Field(..., description="Auto-rejected annotations")
    approval_rate: float = Field(..., ge=0.0, le=1.0, description="Approval rate")
    rejection_reasons: Dict[str, int] = Field(default_factory=dict, description="Rejection reason counts")
    low_confidence_details: List[Dict[str, Any]] = Field(default_factory=list, description="Details of low-confidence annotations")


def calculate_annotation_confidence(
    vlm_confidence: float,
    detection_confidence: Optional[float] = None,
    temporal_consistency: Optional[float] = None,
    position_accuracy: Optional[float] = None,
    weights: Optional[Dict[str, float]] = None
) -> ConfidenceScore:
    """
    Calculate aggregate confidence score from multiple sources.

    This function combines confidence signals from different sources using
    a weighted average. Missing signals default to 0.5 (neutral).

    Args:
        vlm_confidence: Confidence from VLM (required, 0-1)
        detection_confidence: Object detection confidence (optional, 0-1)
        temporal_consistency: Frame-to-frame consistency (optional, 0-1)
        position_accuracy: Alignment with detections (optional, 0-1)
        weights: Custom weights (optional, defaults to CONFIDENCE_WEIGHTS)

    Returns:
        ConfidenceScore: Aggregated score with approval decision

    Example:
        >>> score = calculate_annotation_confidence(
        ...     vlm_confidence=0.9,
        ...     detection_confidence=0.85,
        ...     temporal_consistency=0.8,
        ...     position_accuracy=0.75
        ... )
        >>> print(f"Score: {score.aggregate_score:.2f}, Decision: {score.decision}")
        Score: 0.85, Decision: auto_approve
    """
    # Use default weights if not provided
    if weights is None:
        weights = CONFIDENCE_WEIGHTS

    # Create signals with defaults for missing values
    signals = ConfidenceSignals(
        vlm_confidence=vlm_confidence,
        detection_confidence=detection_confidence if detection_confidence is not None else 0.5,
        temporal_consistency=temporal_consistency if temporal_consistency is not None else 0.5,
        position_accuracy=position_accuracy if position_accuracy is not None else 0.5
    )

    # Calculate weighted average
    aggregate_score = (
        signals.vlm_confidence * weights["vlm_confidence"] +
        signals.detection_confidence * weights["detection_confidence"] +
        signals.temporal_consistency * weights["temporal_consistency"] +
        signals.position_accuracy * weights["position_accuracy"]
    )

    # Determine decision based on thresholds
    if aggregate_score >= CONFIDENCE_THRESHOLDS["auto_approve"]:
        decision = "auto_approve"
        reasoning = f"High confidence ({aggregate_score:.2f}) - auto-approved"
    elif aggregate_score >= CONFIDENCE_THRESHOLDS["manual_review"]:
        decision = "manual_review"
        reasoning = f"Moderate confidence ({aggregate_score:.2f}) - requires human review"
    else:
        decision = "auto_reject"
        # Identify weakest signal for reasoning
        weakest_signal = min([
            ("VLM", signals.vlm_confidence),
            ("detection", signals.detection_confidence),
            ("temporal", signals.temporal_consistency),
            ("position", signals.position_accuracy)
        ], key=lambda x: x[1])
        reasoning = f"Low confidence ({aggregate_score:.2f}) - rejected due to weak {weakest_signal[0]} signal ({weakest_signal[1]:.2f})"

    logger.debug(f"Confidence score: {aggregate_score:.3f} (VLM={signals.vlm_confidence:.2f}, "
                f"detection={signals.detection_confidence:.2f}, temporal={signals.temporal_consistency:.2f}, "
                f"position={signals.position_accuracy:.2f}) → {decision}")

    return ConfidenceScore(
        aggregate_score=aggregate_score,
        decision=decision,
        signals=signals,
        reasoning=reasoning,
        weights_used=weights
    )


def filter_annotations(
    annotations: List[Dict[str, Any]],
    confidence_threshold: float = 0.70
) -> tuple:
    """
    Filter annotations based on confidence threshold.

    This function separates annotations into approved and rejected lists
    based on their confidence scores. Also generates a rejection report.

    Args:
        annotations: List of annotations with confidence scores
        confidence_threshold: Minimum confidence for approval (default: 0.70)

    Returns:
        tuple: (approved_annotations, rejected_annotations, rejection_report)

    Example:
        >>> annotations = [
        ...     {"id": 1, "confidence": 0.9},
        ...     {"id": 2, "confidence": 0.6}
        ... ]
        >>> approved, rejected, report = filter_annotations(annotations)
        >>> print(f"Approved: {len(approved)}, Rejected: {len(rejected)}")
        Approved: 1, Rejected: 1
    """
    approved = []
    rejected = []
    rejection_reasons = {}
    low_confidence_details = []

    for annotation in annotations:
        confidence = annotation.get("confidence", 0.0)

        if confidence >= confidence_threshold:
            approved.append(annotation)
        else:
            rejected.append(annotation)

            # Track rejection reason
            if confidence < CONFIDENCE_THRESHOLDS["auto_reject"]:
                reason = "very_low_confidence"
            else:
                reason = "below_threshold"

            rejection_reasons[reason] = rejection_reasons.get(reason, 0) + 1

            # Add to low confidence details
            low_confidence_details.append({
                "annotation_id": annotation.get("step_id", "unknown"),
                "confidence": confidence,
                "title": annotation.get("title", ""),
                "reason": reason
            })

    # Calculate rates
    total = len(annotations)
    approved_count = len(approved)
    rejected_count = len(rejected)

    # Count manual review items (approved but below auto-approve threshold)
    review_count = sum(1 for ann in approved
                      if ann.get("confidence", 0) < CONFIDENCE_THRESHOLDS["auto_approve"])

    approval_rate = approved_count / total if total > 0 else 0.0

    report = RejectionReport(
        total_annotations=total,
        approved_count=approved_count,
        review_count=review_count,
        rejected_count=rejected_count,
        approval_rate=approval_rate,
        rejection_reasons=rejection_reasons,
        low_confidence_details=low_confidence_details
    )

    logger.info(f"Annotation filtering complete: {approved_count} approved, {rejected_count} rejected "
               f"(approval rate: {approval_rate:.1%})")

    return approved, rejected, report


def calculate_temporal_consistency(
    annotation_frames: List[int],
    detection_frames: List[int],
    window_size: int = 10
) -> float:
    """
    Calculate temporal consistency of an annotation.

    This measures how consistent an annotation is across consecutive frames.
    Higher consistency means the annotation is stable and reliable.

    Args:
        annotation_frames: Frames where annotation appears
        detection_frames: Frames where object is detected
        window_size: Number of frames to consider for consistency

    Returns:
        float: Consistency score (0-1)

    Example:
        >>> annotation_frames = [10, 11, 12, 13, 14, 15]
        >>> detection_frames = [10, 11, 12, 13, 14, 15, 16, 17]
        >>> consistency = calculate_temporal_consistency(annotation_frames, detection_frames)
        >>> print(f"Consistency: {consistency:.2f}")
        Consistency: 1.00
    """
    if not annotation_frames or not detection_frames:
        return 0.0

    # Convert to sets for efficient intersection
    ann_set = set(annotation_frames)
    det_set = set(detection_frames)

    # Calculate overlap ratio
    overlap = len(ann_set.intersection(det_set))
    total = len(ann_set.union(det_set))

    if total == 0:
        return 0.0

    consistency = overlap / total

    # Bonus for consecutive frames (temporal smoothness)
    consecutive_runs = 0
    prev_frame = None
    for frame in sorted(annotation_frames):
        if prev_frame is not None and frame == prev_frame + 1:
            consecutive_runs += 1
        prev_frame = frame

    # Add smoothness bonus (up to 0.1)
    smoothness_bonus = min(0.1, consecutive_runs / len(annotation_frames) * 0.1)
    consistency = min(1.0, consistency + smoothness_bonus)

    return consistency


def calculate_position_accuracy(
    annotation_bbox: tuple,
    detection_bbox: tuple
) -> float:
    """
    Calculate position accuracy using IoU (Intersection over Union).

    This measures how well an annotation's bounding box aligns with
    the detected object's bounding box.

    Args:
        annotation_bbox: (x1, y1, x2, y2) for annotation
        detection_bbox: (x1, y1, x2, y2) for detection

    Returns:
        float: IoU score (0-1), 1.0 means perfect alignment

    Example:
        >>> ann_bbox = (100, 100, 200, 200)
        >>> det_bbox = (110, 110, 210, 210)
        >>> iou = calculate_position_accuracy(ann_bbox, det_bbox)
        >>> print(f"IoU: {iou:.2f}")
        IoU: 0.68
    """
    # Unpack bounding boxes
    ax1, ay1, ax2, ay2 = annotation_bbox
    dx1, dy1, dx2, dy2 = detection_bbox

    # Calculate intersection
    ix1 = max(ax1, dx1)
    iy1 = max(ay1, dy1)
    ix2 = min(ax2, dx2)
    iy2 = min(ay2, dy2)

    # Check if there's an intersection
    if ix2 <= ix1 or iy2 <= iy1:
        return 0.0

    # Calculate areas
    intersection_area = (ix2 - ix1) * (iy2 - iy1)
    annotation_area = (ax2 - ax1) * (ay2 - ay1)
    detection_area = (dx2 - dx1) * (dy2 - dy1)
    union_area = annotation_area + detection_area - intersection_area

    # Calculate IoU
    if union_area == 0:
        return 0.0

    iou = intersection_area / union_area

    return iou


def generate_confidence_report(
    annotations: List[Dict[str, Any]],
    output_file: Optional[str] = None
) -> Dict[str, Any]:
    """
    Generate comprehensive confidence report for annotations.

    This creates a detailed report with statistics, distributions,
    and recommendations for improving annotation quality.

    Args:
        annotations: List of annotations with confidence scores
        output_file: Optional path to save report as JSON

    Returns:
        dict: Comprehensive confidence report

    Example:
        >>> annotations = [{"confidence": 0.9}, {"confidence": 0.7}]
        >>> report = generate_confidence_report(annotations)
        >>> print(f"Mean confidence: {report['statistics']['mean']:.2f}")
        Mean confidence: 0.80
    """
    if not annotations:
        return {"error": "No annotations provided"}

    # Extract confidence scores
    confidences = [ann.get("confidence", 0.0) for ann in annotations]

    # Calculate statistics
    statistics = {
        "count": len(confidences),
        "mean": float(np.mean(confidences)),
        "median": float(np.median(confidences)),
        "std": float(np.std(confidences)),
        "min": float(np.min(confidences)),
        "max": float(np.max(confidences)),
        "q25": float(np.percentile(confidences, 25)),
        "q75": float(np.percentile(confidences, 75))
    }

    # Distribution analysis
    distribution = {
        "auto_approve": sum(1 for c in confidences if c >= CONFIDENCE_THRESHOLDS["auto_approve"]),
        "manual_review": sum(1 for c in confidences if CONFIDENCE_THRESHOLDS["manual_review"] <= c < CONFIDENCE_THRESHOLDS["auto_approve"]),
        "auto_reject": sum(1 for c in confidences if c < CONFIDENCE_THRESHOLDS["manual_review"])
    }

    # Quality assessment
    quality_score = statistics["mean"] * 0.6 + (1 - statistics["std"]) * 0.4

    if quality_score >= 0.8:
        quality_rating = "excellent"
        recommendation = "Annotations are high quality. Proceed with rendering."
    elif quality_score >= 0.7:
        quality_rating = "good"
        recommendation = "Annotations are good quality. Review low-confidence items."
    elif quality_score >= 0.6:
        quality_rating = "fair"
        recommendation = "Annotations need improvement. Consider re-running analysis or adjusting parameters."
    else:
        quality_rating = "poor"
        recommendation = "Annotations are low quality. Re-run analysis with different settings or higher-quality video."

    report = {
        "statistics": statistics,
        "distribution": distribution,
        "quality_score": quality_score,
        "quality_rating": quality_rating,
        "recommendation": recommendation,
        "thresholds_used": CONFIDENCE_THRESHOLDS,
        "weights_used": CONFIDENCE_WEIGHTS
    }

    # Save to file if requested
    if output_file:
        import json
        with open(output_file, 'w') as f:
            json.dump(report, f, indent=2)
        logger.info(f"Confidence report saved: {output_file}")

    return report


if __name__ == "__main__":
    """
    Validation: Test confidence scoring with real examples.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Confidence Scoring Module Validation")
    logger.info("=" * 70)

    # Track validation failures
    all_validation_failures = []
    total_tests = 0

    # Test 1: High confidence annotation (should auto-approve)
    total_tests += 1
    logger.info("\n[Test 1] High confidence annotation...")

    score1 = calculate_annotation_confidence(
        vlm_confidence=0.95,
        detection_confidence=0.90,
        temporal_consistency=0.85,
        position_accuracy=0.80
    )

    expected_decision1 = "auto_approve"
    if score1.decision != expected_decision1:
        all_validation_failures.append(
            f"Test 1: Expected '{expected_decision1}', got '{score1.decision}'"
        )
    elif score1.aggregate_score < 0.85:
        all_validation_failures.append(
            f"Test 1: Expected score >= 0.85, got {score1.aggregate_score:.2f}"
        )
    else:
        logger.success(f"✓ High confidence: {score1.aggregate_score:.2f} → {score1.decision}")

    # Test 2: Moderate confidence annotation (should manual review)
    total_tests += 1
    logger.info("\n[Test 2] Moderate confidence annotation...")

    score2 = calculate_annotation_confidence(
        vlm_confidence=0.75,
        detection_confidence=0.70,
        temporal_consistency=0.80,
        position_accuracy=0.65
    )

    expected_decision2 = "manual_review"
    if score2.decision != expected_decision2:
        all_validation_failures.append(
            f"Test 2: Expected '{expected_decision2}', got '{score2.decision}'"
        )
    elif score2.aggregate_score < 0.70 or score2.aggregate_score >= 0.85:
        all_validation_failures.append(
            f"Test 2: Expected score in [0.70, 0.85), got {score2.aggregate_score:.2f}"
        )
    else:
        logger.success(f"✓ Moderate confidence: {score2.aggregate_score:.2f} → {score2.decision}")

    # Test 3: Low confidence annotation (should auto-reject)
    total_tests += 1
    logger.info("\n[Test 3] Low confidence annotation...")

    score3 = calculate_annotation_confidence(
        vlm_confidence=0.45,
        detection_confidence=0.40,
        temporal_consistency=0.50,
        position_accuracy=0.35
    )

    expected_decision3 = "auto_reject"
    if score3.decision != expected_decision3:
        all_validation_failures.append(
            f"Test 3: Expected '{expected_decision3}', got '{score3.decision}'"
        )
    elif score3.aggregate_score >= 0.70:
        all_validation_failures.append(
            f"Test 3: Expected score < 0.70, got {score3.aggregate_score:.2f}"
        )
    else:
        logger.success(f"✓ Low confidence: {score3.aggregate_score:.2f} → {score3.decision}")

    # Test 4: Filter annotations
    total_tests += 1
    logger.info("\n[Test 4] Filtering annotations...")

    test_annotations = [
        {"step_id": 1, "title": "Step 1", "confidence": 0.95},
        {"step_id": 2, "title": "Step 2", "confidence": 0.75},
        {"step_id": 3, "title": "Step 3", "confidence": 0.55},
        {"step_id": 4, "title": "Step 4", "confidence": 0.85},
    ]

    approved, rejected, report = filter_annotations(test_annotations, confidence_threshold=0.70)

    expected_approved = 3  # Scores >= 0.70: 0.95, 0.75, 0.85
    expected_rejected = 1  # Scores < 0.70: 0.55

    if len(approved) != expected_approved:
        all_validation_failures.append(
            f"Test 4: Expected {expected_approved} approved, got {len(approved)}"
        )
    elif len(rejected) != expected_rejected:
        all_validation_failures.append(
            f"Test 4: Expected {expected_rejected} rejected, got {len(rejected)}"
        )
    elif report.approval_rate != 0.75:
        all_validation_failures.append(
            f"Test 4: Expected approval rate 0.75, got {report.approval_rate}"
        )
    else:
        logger.success(f"✓ Filtering: {len(approved)} approved, {len(rejected)} rejected (rate: {report.approval_rate:.1%})")

    # Test 5: Temporal consistency
    total_tests += 1
    logger.info("\n[Test 5] Temporal consistency calculation...")

    consistency = calculate_temporal_consistency(
        annotation_frames=[10, 11, 12, 13, 14, 15],
        detection_frames=[10, 11, 12, 13, 14, 15, 16, 17]
    )

    if consistency < 0.8:
        all_validation_failures.append(
            f"Test 5: Expected consistency >= 0.8 for good overlap, got {consistency:.2f}"
        )
    else:
        logger.success(f"✓ Temporal consistency: {consistency:.2f}")

    # Test 6: Position accuracy (IoU)
    total_tests += 1
    logger.info("\n[Test 6] Position accuracy (IoU) calculation...")

    iou = calculate_position_accuracy(
        annotation_bbox=(100, 100, 200, 200),
        detection_bbox=(120, 120, 220, 220)
    )

    if iou < 0.4 or iou > 0.7:
        all_validation_failures.append(
            f"Test 6: Expected IoU in range [0.4, 0.7] for partial overlap, got {iou:.2f}"
        )
    else:
        logger.success(f"✓ Position accuracy (IoU): {iou:.2f}")

    # Test 7: Confidence report generation
    total_tests += 1
    logger.info("\n[Test 7] Generating confidence report...")

    test_report = generate_confidence_report(test_annotations)

    if "statistics" not in test_report:
        all_validation_failures.append("Test 7: Missing 'statistics' in report")
    elif test_report["statistics"]["count"] != 4:
        all_validation_failures.append(
            f"Test 7: Expected count 4, got {test_report['statistics']['count']}"
        )
    elif test_report["statistics"]["mean"] != 0.775:
        all_validation_failures.append(
            f"Test 7: Expected mean 0.775, got {test_report['statistics']['mean']}"
        )
    else:
        logger.success(f"✓ Confidence report: mean={test_report['statistics']['mean']:.2f}, "
                      f"quality={test_report['quality_rating']}")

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
        logger.success("Confidence scoring module is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
