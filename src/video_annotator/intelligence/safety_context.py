"""
Safety Context Module for Hazard Detection and Risk Analysis

This module identifies safety hazards, checks PPE (Personal Protective Equipment) compliance,
and analyzes risk proximity in instructional videos. It's particularly important for
DIY/repair content where safety warnings are critical.

Third-party packages:
- pydantic: https://docs.pydantic.dev/
- numpy: https://numpy.org/doc/stable/

Sample input: Object detections + frame contexts
Expected output: SafetyAnalysis with hazard zones, PPE status, and risk warnings
"""

import sys
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Set, Tuple
from collections import defaultdict
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger


class HazardZone(BaseModel):
    """Identified hazard zone in frame."""
    hazard_type: str = Field(..., description="hot_surface, sharp_edge, electrical, chemical, moving_part, height, noise")
    bbox: List[float] = Field(..., description="[x1, y1, x2, y2] hazard zone")
    centroid: List[float] = Field(..., description="[x, y] center of hazard")
    severity: str = Field(..., description="low, moderate, high, critical")
    confidence: float = Field(..., ge=0.0, le=1.0)
    source_object: Optional[str] = Field(None, description="Object ID that is hazardous")
    description: str = Field(..., description="Human-readable hazard description")


class PPEItem(BaseModel):
    """Personal Protective Equipment item."""
    ppe_type: str = Field(..., description="gloves, goggles, respirator, helmet, ear_protection, apron")
    detected: bool = Field(..., description="Is this PPE currently being worn?")
    bbox: Optional[List[float]] = Field(None, description="Bounding box if detected")
    confidence: float = Field(..., ge=0.0, le=1.0)
    required: bool = Field(..., description="Is this PPE required for current hazards?")


class RiskProximity(BaseModel):
    """Proximity analysis between hands/person and hazards."""
    hazard_id: str = Field(..., description="Identifier for the hazard")
    hand_or_person_id: str = Field(..., description="Object ID of hand/person")
    distance_pixels: float = Field(..., description="Distance in pixels")
    risk_level: str = Field(..., description="safe, caution, warning, danger")
    proximity_score: float = Field(..., ge=0.0, le=1.0, description="0=far, 1=touching")
    warning_recommended: bool = Field(default=False)
    warning_text: Optional[str] = Field(None, description="Recommended warning message")


class SafetyRecommendation(BaseModel):
    """Safety recommendation or warning."""
    recommendation_type: str = Field(..., description="warning, tip, requirement, best_practice")
    priority: str = Field(..., description="low, medium, high, critical")
    message: str = Field(..., description="Warning/recommendation text")
    frame_range: List[int] = Field(..., description="[start_frame, end_frame] when relevant")
    related_hazard: Optional[str] = Field(None, description="Hazard type if related")
    related_object: Optional[str] = Field(None, description="Object ID if related")


class FrameSafetyContext(BaseModel):
    """Safety analysis for a single frame."""
    frame_id: int = Field(..., description="Frame number")
    hazard_zones: List[HazardZone] = Field(default_factory=list)
    ppe_status: List[PPEItem] = Field(default_factory=list)
    risk_proximities: List[RiskProximity] = Field(default_factory=list)
    overall_risk_level: str = Field(..., description="safe, low, moderate, high, critical")
    active_warnings: List[str] = Field(default_factory=list, description="Warning messages for this frame")


class VideoSafetyAnalysis(BaseModel):
    """Complete safety analysis for entire video."""
    video_path: str = Field(..., description="Path to analyzed video")
    total_frames: int = Field(..., description="Total frames analyzed")

    # Frame-by-frame safety
    frame_safety: List[FrameSafetyContext] = Field(..., description="Safety context per frame")

    # Aggregated analysis
    all_hazards: List[Dict[str, Any]] = Field(default_factory=list, description="All unique hazards found")
    ppe_compliance_rate: float = Field(..., ge=0.0, le=1.0, description="% of required PPE detected")
    high_risk_moments: List[int] = Field(default_factory=list, description="Frame IDs with high/critical risk")
    safety_recommendations: List[SafetyRecommendation] = Field(default_factory=list)


# Hazardous object classes (common tools/objects that pose risks)
HAZARDOUS_OBJECTS = {
    # Sharp tools
    'knife': {'hazard_type': 'sharp_edge', 'severity': 'high', 'ppe_required': ['gloves']},
    'scissors': {'hazard_type': 'sharp_edge', 'severity': 'moderate', 'ppe_required': ['gloves']},
    'saw': {'hazard_type': 'sharp_edge', 'severity': 'high', 'ppe_required': ['gloves', 'goggles']},

    # Hot objects
    'oven': {'hazard_type': 'hot_surface', 'severity': 'high', 'ppe_required': ['gloves']},
    'stove': {'hazard_type': 'hot_surface', 'severity': 'high', 'ppe_required': ['gloves']},
    'iron': {'hazard_type': 'hot_surface', 'severity': 'moderate', 'ppe_required': ['gloves']},
    'toaster': {'hazard_type': 'hot_surface', 'severity': 'moderate', 'ppe_required': []},

    # Power tools
    'drill': {'hazard_type': 'moving_part', 'severity': 'high', 'ppe_required': ['goggles', 'gloves']},
    'power_drill': {'hazard_type': 'moving_part', 'severity': 'high', 'ppe_required': ['goggles', 'gloves']},
    'grinder': {'hazard_type': 'moving_part', 'severity': 'high', 'ppe_required': ['goggles', 'gloves', 'respirator']},

    # Electrical
    'hair_dryer': {'hazard_type': 'electrical', 'severity': 'moderate', 'ppe_required': []},
    'laptop': {'hazard_type': 'electrical', 'severity': 'low', 'ppe_required': []},

    # Chemical (inferred from containers)
    'bottle': {'hazard_type': 'chemical', 'severity': 'low', 'ppe_required': []},  # Could be cleaning product
}


# PPE Detection (YOLO11 doesn't natively detect PPE, but we can look for proxies)
PPE_PROXY_CLASSES = {
    'gloves': ['glove', 'hand'],  # Would need specialized detector
    'goggles': ['glasses', 'sunglasses'],  # Proxy
    'helmet': ['hat', 'helmet'],
    'mask': ['mask', 'respirator'],
}


def detect_hazard_zones(
    detections: List[Dict[str, Any]],
    frame_id: int
) -> List[HazardZone]:
    """
    Identify hazard zones from object detections.

    Args:
        detections: Object detections for frame
        frame_id: Current frame number

    Returns:
        list: Detected hazard zones
    """
    hazards = []

    for obj in detections:
        class_name = obj.get('class_name', '').lower()

        # Check if object is in hazardous objects list
        if class_name in HAZARDOUS_OBJECTS:
            hazard_info = HAZARDOUS_OBJECTS[class_name]

            hazard = HazardZone(
                hazard_type=hazard_info['hazard_type'],
                bbox=obj['bbox'],
                centroid=obj.get('centroid', [
                    (obj['bbox'][0] + obj['bbox'][2]) / 2,
                    (obj['bbox'][1] + obj['bbox'][3]) / 2
                ]),
                severity=hazard_info['severity'],
                confidence=obj['confidence'],
                source_object=obj['object_id'],
                description=f"{class_name.title()} - {hazard_info['hazard_type'].replace('_', ' ')}"
            )
            hazards.append(hazard)

    return hazards


def detect_ppe(
    detections: List[Dict[str, Any]],
    required_ppe: Set[str]
) -> List[PPEItem]:
    """
    Detect PPE usage from object detections.

    Args:
        detections: Object detections for frame
        required_ppe: Set of required PPE types based on hazards

    Returns:
        list: PPE detection status
    """
    ppe_items = []

    # Check each required PPE type
    for ppe_type in required_ppe:
        detected = False
        bbox = None
        confidence = 0.0

        # Look for proxy classes
        if ppe_type in PPE_PROXY_CLASSES:
            proxy_classes = PPE_PROXY_CLASSES[ppe_type]

            for obj in detections:
                class_name = obj.get('class_name', '').lower()
                if class_name in proxy_classes:
                    detected = True
                    bbox = obj['bbox']
                    confidence = obj['confidence']
                    break

        ppe = PPEItem(
            ppe_type=ppe_type,
            detected=detected,
            bbox=bbox,
            confidence=confidence,
            required=True
        )
        ppe_items.append(ppe)

    return ppe_items


def analyze_risk_proximity(
    hazards: List[HazardZone],
    detections: List[Dict[str, Any]],
    proximity_threshold: float = 0.4
) -> List[RiskProximity]:
    """
    Analyze proximity between hands/people and hazards.

    Args:
        hazards: Detected hazards in frame
        detections: All object detections
        proximity_threshold: Threshold for warning (default: 0.4)

    Returns:
        list: Risk proximity analyses
    """
    from .context_enrichment import compute_proximity_score

    risk_analyses = []

    # Find hands and people
    hands_and_people = [
        obj for obj in detections
        if 'person' in obj.get('class_name', '').lower() or
           'hand' in obj.get('class_name', '').lower()
    ]

    for hazard in hazards:
        for entity in hands_and_people:
            proximity = compute_proximity_score(hazard.bbox, entity['bbox'])

            # Determine risk level based on proximity and hazard severity
            if proximity > 0.8:
                risk_level = "danger"
                warning_recommended = True
                warning_text = f"DANGER: Hand very close to {hazard.description}!"
            elif proximity > 0.6:
                risk_level = "warning"
                warning_recommended = hazard.severity in ['high', 'critical']
                warning_text = f"Warning: Approaching {hazard.description}"
            elif proximity > proximity_threshold:
                risk_level = "caution"
                warning_recommended = hazard.severity == 'critical'
                warning_text = f"Caution: {hazard.description} nearby"
            else:
                risk_level = "safe"
                warning_recommended = False
                warning_text = None

            if proximity > proximity_threshold:  # Only record significant proximities
                # Compute actual distance
                h_cx, h_cy = hazard.centroid
                e_cx = (entity['bbox'][0] + entity['bbox'][2]) / 2
                e_cy = (entity['bbox'][1] + entity['bbox'][3]) / 2
                distance = np.sqrt((e_cx - h_cx)**2 + (e_cy - h_cy)**2)

                risk = RiskProximity(
                    hazard_id=hazard.source_object or "unknown",
                    hand_or_person_id=entity['object_id'],
                    distance_pixels=float(distance),
                    risk_level=risk_level,
                    proximity_score=proximity,
                    warning_recommended=warning_recommended,
                    warning_text=warning_text
                )
                risk_analyses.append(risk)

    return risk_analyses


def determine_overall_risk_level(
    hazards: List[HazardZone],
    risk_proximities: List[RiskProximity],
    ppe_status: List[PPEItem]
) -> str:
    """
    Determine overall risk level for frame.

    Args:
        hazards: Detected hazards
        risk_proximities: Risk proximity analyses
        ppe_status: PPE detection status

    Returns:
        str: Overall risk level (safe, low, moderate, high, critical)
    """
    # Check for danger-level proximities
    if any(r.risk_level == "danger" for r in risk_proximities):
        return "critical"

    # Check for warning-level proximities with high severity hazards
    if any(r.risk_level == "warning" for r in risk_proximities):
        for risk in risk_proximities:
            if risk.risk_level == "warning":
                # Find corresponding hazard
                matching_hazard = next(
                    (h for h in hazards if h.source_object == risk.hazard_id),
                    None
                )
                if matching_hazard and matching_hazard.severity in ['high', 'critical']:
                    return "high"
        return "moderate"

    # Check for missing required PPE
    missing_ppe = [p for p in ppe_status if p.required and not p.detected]
    if missing_ppe and hazards:
        # Severity depends on hazard severity
        max_severity = max(
            (h.severity for h in hazards),
            key=lambda s: {'low': 0, 'moderate': 1, 'high': 2, 'critical': 3}.get(s, 0)
        )
        if max_severity in ['high', 'critical']:
            return "high"
        else:
            return "moderate"

    # Check for any hazards present
    if hazards:
        return "low"

    return "safe"


def analyze_video_safety(
    detections_path: Path
) -> VideoSafetyAnalysis:
    """
    Perform comprehensive safety analysis on video.

    This is the main function for safety context extraction. It analyzes every frame
    for hazards, PPE compliance, and risk proximity, generating safety recommendations
    and warnings.

    Args:
        detections_path: Path to detections JSON from Stage 2

    Returns:
        VideoSafetyAnalysis: Complete safety analysis

    Example:
        >>> safety = analyze_video_safety(Path("work/video_detections.json"))
        >>> print(f"High risk moments: {len(safety.high_risk_moments)}")
        >>> print(f"PPE compliance: {safety.ppe_compliance_rate:.1%}")
        >>> for rec in safety.safety_recommendations:
        ...     if rec.priority == "critical":
        ...         print(f"⚠️ {rec.message}")
    """
    logger.info(f"Analyzing safety from detections: {detections_path}")

    # Load detections
    with open(detections_path, 'r') as f:
        data = json.load(f)

    video_path = data['video_path']
    total_frames = data['total_frames']
    detections = data['detections']

    logger.info(f"Processing {len(detections)} frames for safety analysis")

    frame_safety = []
    all_hazards_set = set()
    high_risk_moments = []
    required_ppe_frames = defaultdict(int)
    detected_ppe_frames = defaultdict(int)

    # Process each frame
    for frame_data in detections:
        frame_id = frame_data['frame_id']
        frame_objects = frame_data['objects']

        # Detect hazards
        hazards = detect_hazard_zones(frame_objects, frame_id)

        # Determine required PPE
        required_ppe = set()
        for hazard in hazards:
            # Find which object caused this hazard
            class_name = None
            for obj in frame_objects:
                if obj['object_id'] == hazard.source_object:
                    class_name = obj.get('class_name', '').lower()
                    break

            if class_name and class_name in HAZARDOUS_OBJECTS:
                required_ppe.update(HAZARDOUS_OBJECTS[class_name]['ppe_required'])

        # Detect PPE
        ppe_status = detect_ppe(frame_objects, required_ppe)

        # Analyze risk proximity
        risk_proximities = analyze_risk_proximity(hazards, frame_objects)

        # Determine overall risk
        overall_risk = determine_overall_risk_level(hazards, risk_proximities, ppe_status)

        # Collect active warnings
        active_warnings = [
            risk.warning_text
            for risk in risk_proximities
            if risk.warning_recommended and risk.warning_text
        ]

        # Create frame safety context
        safety_ctx = FrameSafetyContext(
            frame_id=frame_id,
            hazard_zones=hazards,
            ppe_status=ppe_status,
            risk_proximities=risk_proximities,
            overall_risk_level=overall_risk,
            active_warnings=active_warnings
        )
        frame_safety.append(safety_ctx)

        # Track aggregates
        for hazard in hazards:
            all_hazards_set.add((hazard.hazard_type, hazard.description))

        if overall_risk in ['high', 'critical']:
            high_risk_moments.append(frame_id)

        # Track PPE compliance
        for ppe in ppe_status:
            if ppe.required:
                required_ppe_frames[ppe.ppe_type] += 1
                if ppe.detected:
                    detected_ppe_frames[ppe.ppe_type] += 1

    logger.success(f"Analyzed {len(frame_safety)} frames for safety")

    # Compute PPE compliance rate
    if required_ppe_frames:
        total_required = sum(required_ppe_frames.values())
        total_detected = sum(detected_ppe_frames.values())
        ppe_compliance_rate = total_detected / total_required if total_required > 0 else 1.0
    else:
        ppe_compliance_rate = 1.0

    # Convert hazards set to list
    all_hazards = [
        {'hazard_type': h_type, 'description': desc}
        for h_type, desc in all_hazards_set
    ]

    # Generate safety recommendations
    recommendations = []

    # Recommendation 1: High risk moments
    if high_risk_moments:
        recommendations.append(SafetyRecommendation(
            recommendation_type="warning",
            priority="critical",
            message=f"⚠️ {len(high_risk_moments)} high-risk moments detected. Extra caution required.",
            frame_range=[high_risk_moments[0], high_risk_moments[-1]],
            related_hazard=None,
            related_object=None
        ))

    # Recommendation 2: PPE compliance
    if ppe_compliance_rate < 0.8:
        missing_ppe = [
            ppe_type for ppe_type, required_count in required_ppe_frames.items()
            if detected_ppe_frames[ppe_type] / required_count < 0.5
        ]
        if missing_ppe:
            recommendations.append(SafetyRecommendation(
                recommendation_type="requirement",
                priority="high",
                message=f"Required PPE not consistently detected: {', '.join(missing_ppe)}. Always wear proper protection.",
                frame_range=[0, total_frames - 1],
                related_hazard=None,
                related_object=None
            ))

    # Recommendation 3: Specific hazards
    for hazard_type, description in all_hazards_set:
        if hazard_type == 'sharp_edge':
            recommendations.append(SafetyRecommendation(
                recommendation_type="tip",
                priority="medium",
                message="When working with sharp tools, always cut away from yourself and keep fingers clear.",
                frame_range=[0, total_frames - 1],
                related_hazard=hazard_type,
                related_object=None
            ))
        elif hazard_type == 'hot_surface':
            recommendations.append(SafetyRecommendation(
                recommendation_type="warning",
                priority="high",
                message="⚠️ Hot surfaces present. Use heat-resistant gloves and allow adequate cooling time.",
                frame_range=[0, total_frames - 1],
                related_hazard=hazard_type,
                related_object=None
            ))
        elif hazard_type == 'electrical':
            recommendations.append(SafetyRecommendation(
                recommendation_type="tip",
                priority="medium",
                message="Ensure electrical devices are unplugged when not in use and keep away from water.",
                frame_range=[0, total_frames - 1],
                related_hazard=hazard_type,
                related_object=None
            ))

    logger.info(f"Identified {len(all_hazards)} unique hazard types")
    logger.info(f"PPE compliance rate: {ppe_compliance_rate:.1%}")
    logger.info(f"High-risk moments: {len(high_risk_moments)} frames")
    logger.info(f"Generated {len(recommendations)} safety recommendations")

    return VideoSafetyAnalysis(
        video_path=video_path,
        total_frames=total_frames,
        frame_safety=frame_safety,
        all_hazards=all_hazards,
        ppe_compliance_rate=ppe_compliance_rate,
        high_risk_moments=high_risk_moments,
        safety_recommendations=recommendations
    )


if __name__ == "__main__":
    """
    Validation: Test safety analysis with synthetic data.
    """
    from ..utils.log_config import setup_logging
    import tempfile

    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Safety Context Module Validation")
    logger.info("=" * 70)

    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Validate Pydantic models
        total_tests += 1
        logger.info("\n[Test 1] Validating Pydantic models...")

        try:
            hazard = HazardZone(
                hazard_type="sharp_edge",
                bbox=[100, 100, 150, 150],
                centroid=[125, 125],
                severity="high",
                confidence=0.95,
                source_object="obj_1",
                description="Knife - sharp edge"
            )

            ppe = PPEItem(
                ppe_type="gloves",
                detected=True,
                bbox=[200, 200, 250, 250],
                confidence=0.90,
                required=True
            )

            risk = RiskProximity(
                hazard_id="obj_1",
                hand_or_person_id="obj_2",
                distance_pixels=50.0,
                risk_level="warning",
                proximity_score=0.7,
                warning_recommended=True,
                warning_text="Warning: Approaching knife"
            )

            safety_ctx = FrameSafetyContext(
                frame_id=0,
                hazard_zones=[hazard],
                ppe_status=[ppe],
                risk_proximities=[risk],
                overall_risk_level="moderate",
                active_warnings=["Warning: Approaching knife"]
            )

            logger.success("✓ All Pydantic models validated successfully")

        except Exception as e:
            all_validation_failures.append(f"Test 1: Model validation failed: {e}")

        # Test 2: Test hazard detection
        total_tests += 1
        logger.info("\n[Test 2] Testing hazard detection...")

        try:
            test_detections = [
                {
                    'class_name': 'knife',
                    'object_id': 'obj_0',
                    'bbox': [100, 100, 150, 150],
                    'confidence': 0.95
                },
                {
                    'class_name': 'bowl',
                    'object_id': 'obj_1',
                    'bbox': [200, 200, 300, 300],
                    'confidence': 0.90
                }
            ]

            hazards = detect_hazard_zones(test_detections, frame_id=0)

            if len(hazards) != 1:
                all_validation_failures.append(f"Test 2: Expected 1 hazard, got {len(hazards)}")
            elif hazards[0].hazard_type != 'sharp_edge':
                all_validation_failures.append(f"Test 2: Expected sharp_edge hazard, got {hazards[0].hazard_type}")
            elif hazards[0].severity != 'high':
                all_validation_failures.append(f"Test 2: Expected high severity, got {hazards[0].severity}")
            else:
                logger.success(f"✓ Hazard detection works: {hazards[0].description}")

        except Exception as e:
            all_validation_failures.append(f"Test 2: Hazard detection failed: {e}")

        # Test 3: Test safety analysis with synthetic data
        total_tests += 1
        logger.info("\n[Test 3] Testing complete safety analysis...")

        try:
            # Create synthetic detections with hazards
            synthetic_data = {
                "video_path": "test_safety.mp4",
                "fps": 30.0,
                "total_frames": 10,
                "width": 1920,
                "height": 1080,
                "detections": [
                    {
                        "frame_id": i,
                        "timestamp": i / 30.0,
                        "objects": [
                            {
                                "class_name": "knife",
                                "object_id": "obj_0",
                                "bbox": [100, 100, 150, 150],
                                "centroid": [125, 125],
                                "confidence": 0.95
                            },
                            {
                                "class_name": "person",
                                "object_id": "obj_1",
                                "bbox": [80, 80, 170, 170],  # Close to knife
                                "centroid": [125, 125],
                                "confidence": 0.92
                            }
                        ]
                    }
                    for i in range(10)
                ]
            }

            # Save to temp file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
                json.dump(synthetic_data, f)
                temp_path = Path(f.name)

            # Analyze safety
            safety = analyze_video_safety(temp_path)

            # Validate results
            if len(safety.frame_safety) != 10:
                all_validation_failures.append(f"Test 3: Expected 10 frame safety contexts, got {len(safety.frame_safety)}")
            elif len(safety.all_hazards) == 0:
                all_validation_failures.append("Test 3: Expected at least 1 hazard type")
            elif not any('sharp' in h['hazard_type'] for h in safety.all_hazards):
                all_validation_failures.append(f"Test 3: Expected sharp_edge hazard in all_hazards: {safety.all_hazards}")
            elif len(safety.safety_recommendations) == 0:
                all_validation_failures.append("Test 3: Expected at least 1 safety recommendation")
            else:
                logger.success("✓ Safety analysis produced expected results")
                logger.info(f"  Frame contexts: {len(safety.frame_safety)}")
                logger.info(f"  Hazards: {safety.all_hazards}")
                logger.info(f"  High-risk moments: {len(safety.high_risk_moments)}")
                logger.info(f"  Recommendations: {len(safety.safety_recommendations)}")

            # Cleanup
            temp_path.unlink()

        except Exception as e:
            all_validation_failures.append(f"Test 3: Safety analysis failed: {e}")
            logger.exception("Safety analysis error")

        # Test 4: Test overall risk determination
        total_tests += 1
        logger.info("\n[Test 4] Testing overall risk level determination...")

        try:
            # Scenario: High severity hazard with danger proximity
            test_hazards = [
                HazardZone(
                    hazard_type="sharp_edge",
                    bbox=[100, 100, 150, 150],
                    centroid=[125, 125],
                    severity="high",
                    confidence=0.95,
                    source_object="obj_0",
                    description="Knife"
                )
            ]

            test_risks = [
                RiskProximity(
                    hazard_id="obj_0",
                    hand_or_person_id="obj_1",
                    distance_pixels=10.0,
                    risk_level="danger",
                    proximity_score=0.9,
                    warning_recommended=True,
                    warning_text="DANGER"
                )
            ]

            test_ppe = []

            risk_level = determine_overall_risk_level(test_hazards, test_risks, test_ppe)

            if risk_level != "critical":
                all_validation_failures.append(f"Test 4: Expected critical risk level, got {risk_level}")
            else:
                logger.success(f"✓ Risk level determination works: {risk_level}")

        except Exception as e:
            all_validation_failures.append(f"Test 4: Risk level determination failed: {e}")

    except Exception as e:
        all_validation_failures.append(f"Unexpected error: {e}")
        logger.exception("Validation encountered an exception")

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
        logger.success("Safety context module is validated and ready for integration")
        logger.info("=" * 70)
        sys.exit(0)
