"""
Context Enrichment Module for Enhanced VLM Recommendations

This module extracts rich contextual information from video frames and object detections
to provide VLMs with comprehensive scene understanding. It builds tool interaction graphs,
tracks hand positions, analyzes motion patterns, and creates frame-by-frame context
embeddings for context-aware prompting.

Third-party packages:
- pydantic: https://docs.pydantic.dev/
- numpy: https://numpy.org/doc/stable/
- networkx: https://networkx.org/documentation/stable/

Sample input: Object detection JSON + video frames
Expected output: FrameContext objects with tool interactions, motion patterns, and scene state
"""

import sys
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Set
from collections import defaultdict, deque
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger

try:
    import networkx as nx
except ImportError:
    logger.warning("networkx not installed - tool interaction graphs will be limited")
    nx = None


class HandPosition(BaseModel):
    """Hand position and state information."""
    hand_type: str = Field(..., description="left, right, or both")
    bbox: List[float] = Field(..., description="[x1, y1, x2, y2] bounding box")
    centroid: List[float] = Field(..., description="[x, y] center point")
    confidence: float = Field(..., ge=0.0, le=1.0)
    holding_object: Optional[str] = Field(None, description="Object ID if holding something")
    gesture: Optional[str] = Field(None, description="reaching, gripping, pointing, resting, etc.")


class ToolInteraction(BaseModel):
    """Interaction between a tool and other objects/hands."""
    tool_id: str = Field(..., description="Object ID of the tool")
    tool_name: str = Field(..., description="Tool class name")
    interacting_with: List[str] = Field(default_factory=list, description="Object IDs being interacted with")
    interaction_type: str = Field(..., description="using, holding, approaching, contacting")
    proximity_score: float = Field(..., ge=0.0, le=1.0, description="How close objects are (1=touching)")
    duration_frames: int = Field(default=1, description="How many frames this interaction has lasted")
    confidence: float = Field(..., ge=0.0, le=1.0)


class MotionPattern(BaseModel):
    """Motion analysis for objects in the scene."""
    object_id: str = Field(..., description="Object being tracked")
    object_name: str = Field(..., description="Object class name")
    velocity: float = Field(..., description="Pixels per frame movement speed")
    direction: List[float] = Field(..., description="[dx, dy] motion vector")
    motion_type: str = Field(..., description="static, slow, medium, fast, rapid")
    trajectory: List[List[float]] = Field(default_factory=list, description="Recent centroid positions")
    acceleration: float = Field(default=0.0, description="Change in velocity")


class SceneState(BaseModel):
    """Overall scene state and context."""
    active_objects: List[str] = Field(default_factory=list, description="Object IDs currently visible")
    dominant_objects: List[str] = Field(default_factory=list, description="Most prominent/important objects")
    scene_complexity: float = Field(..., ge=0.0, le=1.0, description="0=simple, 1=very complex")
    spatial_layout: str = Field(..., description="centered, left_heavy, right_heavy, scattered")
    lighting_quality: str = Field(default="unknown", description="bright, dim, normal, unknown")
    stability_score: float = Field(..., ge=0.0, le=1.0, description="How stable the scene is")


class FrameContext(BaseModel):
    """Complete contextual information for a single frame."""
    frame_id: int = Field(..., description="Frame number")
    timestamp: float = Field(..., description="Time in seconds")

    # Detected entities
    hand_positions: List[HandPosition] = Field(default_factory=list)
    tool_interactions: List[ToolInteraction] = Field(default_factory=list)
    motion_patterns: List[MotionPattern] = Field(default_factory=list)

    # Scene analysis
    scene_state: SceneState = Field(...)

    # Context embeddings
    active_tools: List[str] = Field(default_factory=list, description="Tools currently being used")
    recent_actions: List[str] = Field(default_factory=list, description="Actions in last 3 seconds")
    context_summary: str = Field(..., description="Human-readable summary for VLM prompting")

    # User intent
    user_intent: Optional[str] = Field(None, description="User's stated goal or intent for learning this task")
    intent_relevance_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="How relevant is this frame to user's goal (for future filtering)")


class ToolInteractionGraph(BaseModel):
    """Temporal graph of tool usage and transitions."""
    nodes: Dict[str, Dict[str, Any]] = Field(default_factory=dict, description="tool_name -> metadata")
    edges: List[Dict[str, Any]] = Field(default_factory=list, description="Tool transition edges")
    usage_sequences: List[List[str]] = Field(default_factory=list, description="Common tool usage patterns")
    total_transitions: int = Field(default=0, description="Total tool transitions observed")


class VideoContext(BaseModel):
    """Complete contextual analysis for entire video."""
    video_path: str = Field(..., description="Path to analyzed video")
    total_frames: int = Field(..., description="Total frames analyzed")
    fps: float = Field(..., description="Video frame rate")

    # Frame-by-frame context
    frame_contexts: List[FrameContext] = Field(..., description="Context for each frame")

    # Global analysis
    tool_interaction_graph: ToolInteractionGraph = Field(...)
    dominant_tools: List[str] = Field(default_factory=list, description="Most frequently used tools")
    average_scene_complexity: float = Field(..., ge=0.0, le=1.0)


def compute_proximity_score(bbox1: List[float], bbox2: List[float]) -> float:
    """
    Compute proximity between two bounding boxes (0=far, 1=touching/overlapping).

    Args:
        bbox1: First bounding box [x1, y1, x2, y2]
        bbox2: Second bounding box [x1, y1, x2, y2]

    Returns:
        float: Proximity score (0.0 to 1.0)
    """
    # Compute centroids
    c1_x, c1_y = (bbox1[0] + bbox1[2]) / 2, (bbox1[1] + bbox1[3]) / 2
    c2_x, c2_y = (bbox2[0] + bbox2[2]) / 2, (bbox2[1] + bbox2[3]) / 2

    # Compute distance between centroids
    distance = np.sqrt((c2_x - c1_x)**2 + (c2_y - c1_y)**2)

    # Compute average bbox size (as a scale reference)
    size1 = ((bbox1[2] - bbox1[0]) + (bbox1[3] - bbox1[1])) / 2
    size2 = ((bbox2[2] - bbox2[0]) + (bbox2[3] - bbox2[1])) / 2
    avg_size = (size1 + size2) / 2

    # Normalize distance by average size
    if avg_size > 0:
        normalized_distance = distance / avg_size
    else:
        normalized_distance = 10.0  # Large distance if size is 0

    # Convert to proximity score (inverse)
    # Objects within 1 bbox length = high proximity
    proximity = max(0.0, min(1.0, 1.0 - (normalized_distance / 2.0)))

    return proximity


def detect_hand_positions(detections: List[Dict[str, Any]]) -> List[HandPosition]:
    """
    Detect hand positions from object detections.

    Args:
        detections: Object detections for a frame

    Returns:
        list: Detected hand positions
    """
    hands = []

    for obj in detections:
        class_name = obj.get('class_name', '').lower()

        # Check for hand-related classes
        # YOLO11 doesn't have explicit hand detection, but we can infer from person detection
        # This is a placeholder - would need a specialized hand detector for production
        if 'hand' in class_name or 'person' in class_name:
            hand = HandPosition(
                hand_type="unknown",  # Would need pose estimation for left/right
                bbox=obj['bbox'],
                centroid=obj.get('centroid', [(obj['bbox'][0] + obj['bbox'][2])/2,
                                             (obj['bbox'][1] + obj['bbox'][3])/2]),
                confidence=obj['confidence'],
                holding_object=None,  # Would need to check proximity to tools
                gesture=None
            )
            hands.append(hand)

    return hands


def analyze_tool_interactions(
    detections: List[Dict[str, Any]],
    tool_classes: Set[str],
    previous_interactions: Dict[str, int]
) -> Tuple[List[ToolInteraction], Dict[str, int]]:
    """
    Analyze interactions between tools and other objects.

    Args:
        detections: Object detections for a frame
        tool_classes: Set of class names considered tools
        previous_interactions: Dict tracking interaction durations

    Returns:
        tuple: (List of tool interactions, Updated interaction durations)
    """
    interactions = []
    current_interactions = {}

    # Find all tools in frame
    tools = [obj for obj in detections if obj.get('class_name', '').lower() in tool_classes]

    for tool in tools:
        tool_id = tool['object_id']
        tool_name = tool['class_name']

        # Find objects near this tool
        nearby_objects = []
        for obj in detections:
            if obj['object_id'] == tool_id:
                continue

            proximity = compute_proximity_score(tool['bbox'], obj['bbox'])

            if proximity > 0.3:  # Threshold for interaction
                nearby_objects.append((obj['object_id'], proximity))

        if nearby_objects:
            # Determine interaction type based on proximity
            max_proximity = max(p for _, p in nearby_objects)
            if max_proximity > 0.7:
                interaction_type = "contacting"
            elif max_proximity > 0.5:
                interaction_type = "using"
            else:
                interaction_type = "approaching"

            # Track duration
            interaction_key = f"{tool_id}_{interaction_type}"
            duration = previous_interactions.get(interaction_key, 0) + 1
            current_interactions[interaction_key] = duration

            interaction = ToolInteraction(
                tool_id=tool_id,
                tool_name=tool_name,
                interacting_with=[obj_id for obj_id, _ in nearby_objects],
                interaction_type=interaction_type,
                proximity_score=max_proximity,
                duration_frames=duration,
                confidence=tool['confidence']
            )
            interactions.append(interaction)

    return interactions, current_interactions


def analyze_motion_patterns(
    current_detections: List[Dict[str, Any]],
    previous_positions: Dict[str, deque]
) -> Tuple[List[MotionPattern], Dict[str, deque]]:
    """
    Analyze motion patterns for objects.

    Args:
        current_detections: Detections for current frame
        previous_positions: Deque of previous centroid positions per object

    Returns:
        tuple: (List of motion patterns, Updated position history)
    """
    patterns = []

    for obj in current_detections:
        obj_id = obj['object_id']
        current_centroid = obj.get('centroid', [
            (obj['bbox'][0] + obj['bbox'][2]) / 2,
            (obj['bbox'][1] + obj['bbox'][3]) / 2
        ])

        # Initialize or update position history
        if obj_id not in previous_positions:
            previous_positions[obj_id] = deque(maxlen=10)  # Keep last 10 positions

        previous_positions[obj_id].append(current_centroid)

        # Compute motion if we have history
        if len(previous_positions[obj_id]) >= 2:
            prev_centroid = previous_positions[obj_id][-2]

            # Compute velocity
            dx = current_centroid[0] - prev_centroid[0]
            dy = current_centroid[1] - prev_centroid[1]
            velocity = np.sqrt(dx**2 + dy**2)

            # Classify motion type
            if velocity < 2:
                motion_type = "static"
            elif velocity < 5:
                motion_type = "slow"
            elif velocity < 15:
                motion_type = "medium"
            elif velocity < 30:
                motion_type = "fast"
            else:
                motion_type = "rapid"

            # Compute acceleration if we have 3+ positions
            acceleration = 0.0
            if len(previous_positions[obj_id]) >= 3:
                prev2_centroid = previous_positions[obj_id][-3]
                prev_dx = prev_centroid[0] - prev2_centroid[0]
                prev_dy = prev_centroid[1] - prev2_centroid[1]
                prev_velocity = np.sqrt(prev_dx**2 + prev_dy**2)
                acceleration = velocity - prev_velocity

            pattern = MotionPattern(
                object_id=obj_id,
                object_name=obj['class_name'],
                velocity=float(velocity),
                direction=[float(dx), float(dy)],
                motion_type=motion_type,
                trajectory=list(previous_positions[obj_id]),
                acceleration=float(acceleration)
            )
            patterns.append(pattern)

    return patterns, previous_positions


def analyze_scene_state(
    detections: List[Dict[str, Any]],
    motion_patterns: List[MotionPattern],
    video_dimensions: Tuple[int, int]
) -> SceneState:
    """
    Analyze overall scene state and complexity.

    Args:
        detections: Object detections for frame
        motion_patterns: Motion analysis results
        video_dimensions: (width, height) of video

    Returns:
        SceneState: Scene analysis
    """
    if not detections:
        return SceneState(
            active_objects=[],
            dominant_objects=[],
            scene_complexity=0.0,
            spatial_layout="empty",
            stability_score=1.0
        )

    # Extract active objects
    active_objects = [obj['object_id'] for obj in detections]

    # Find dominant objects (largest bboxes, highest confidence)
    scored_objects = []
    for obj in detections:
        bbox_area = (obj['bbox'][2] - obj['bbox'][0]) * (obj['bbox'][3] - obj['bbox'][1])
        score = bbox_area * obj['confidence']
        scored_objects.append((obj['object_id'], score))

    scored_objects.sort(key=lambda x: x[1], reverse=True)
    dominant_objects = [obj_id for obj_id, _ in scored_objects[:3]]

    # Compute scene complexity (based on object count and motion)
    num_objects = len(detections)
    moving_objects = sum(1 for p in motion_patterns if p.motion_type != "static")

    complexity = min(1.0, (num_objects / 10.0) * 0.6 + (moving_objects / max(1, num_objects)) * 0.4)

    # Analyze spatial layout
    width, height = video_dimensions
    left_count = sum(1 for obj in detections if (obj['bbox'][0] + obj['bbox'][2])/2 < width/2)
    right_count = len(detections) - left_count

    if left_count > right_count * 1.5:
        layout = "left_heavy"
    elif right_count > left_count * 1.5:
        layout = "right_heavy"
    elif num_objects <= 2:
        layout = "centered"
    else:
        layout = "scattered"

    # Compute stability (inverse of average motion)
    if motion_patterns:
        avg_velocity = sum(p.velocity for p in motion_patterns) / len(motion_patterns)
        stability = max(0.0, 1.0 - (avg_velocity / 50.0))
    else:
        stability = 1.0

    return SceneState(
        active_objects=active_objects,
        dominant_objects=dominant_objects,
        scene_complexity=complexity,
        spatial_layout=layout,
        stability_score=stability
    )


def build_tool_interaction_graph(frame_contexts: List[FrameContext]) -> ToolInteractionGraph:
    """
    Build temporal graph of tool usage and transitions.

    Args:
        frame_contexts: List of frame contexts

    Returns:
        ToolInteractionGraph: Tool usage graph
    """
    if nx is None:
        logger.warning("networkx not available - using simplified graph")
        # Simplified version without networkx
        nodes = {}
        edges = []
        sequences = []
        transitions = 0

        return ToolInteractionGraph(
            nodes=nodes,
            edges=edges,
            usage_sequences=sequences,
            total_transitions=transitions
        )

    # Build directed graph
    G = nx.DiGraph()

    # Track tool sequences
    tool_sequence = []
    previous_tools = set()

    for ctx in frame_contexts:
        current_tools = set(ctx.active_tools)

        # Add nodes for new tools
        for tool in current_tools:
            if tool not in G:
                G.add_node(tool, count=0, first_seen=ctx.frame_id)
            G.nodes[tool]['count'] += 1

        # Add edges for tool transitions
        for prev_tool in previous_tools:
            for curr_tool in current_tools:
                if prev_tool != curr_tool:
                    if G.has_edge(prev_tool, curr_tool):
                        G[prev_tool][curr_tool]['weight'] += 1
                    else:
                        G.add_edge(prev_tool, curr_tool, weight=1)

        # Track sequence
        if current_tools != previous_tools and current_tools:
            tool_sequence.append(list(current_tools))

        previous_tools = current_tools

    # Extract nodes and edges for serialization
    nodes = {
        node: {
            'count': data.get('count', 0),
            'first_seen': data.get('first_seen', 0)
        }
        for node, data in G.nodes(data=True)
    }

    edges = [
        {
            'from': u,
            'to': v,
            'weight': data['weight']
        }
        for u, v, data in G.edges(data=True)
    ]

    total_transitions = sum(e['weight'] for e in edges)

    return ToolInteractionGraph(
        nodes=nodes,
        edges=edges,
        usage_sequences=tool_sequence,
        total_transitions=total_transitions
    )


def enrich_video_context(
    detections_path: Path,
    tool_classes: Optional[Set[str]] = None
) -> VideoContext:
    """
    Extract rich contextual information from video detections.

    This is the main function for context enrichment. It processes object detections
    to extract hand positions, tool interactions, motion patterns, and scene state
    for every frame, building a comprehensive context for VLM analysis.

    Args:
        detections_path: Path to detections JSON from Stage 2
        tool_classes: Set of class names considered tools (auto-detect if None)

    Returns:
        VideoContext: Complete contextual analysis

    Example:
        >>> context = enrich_video_context(
        ...     Path("work/video_detections.json"),
        ...     tool_classes={'knife', 'spatula', 'wok', 'pan'}
        ... )
        >>> print(f"Analyzed {len(context.frame_contexts)} frames")
        >>> print(f"Dominant tools: {context.dominant_tools}")
    """
    logger.info(f"Enriching context from detections: {detections_path}")

    # Load detections
    with open(detections_path, 'r') as f:
        data = json.load(f)

    video_path = data['video_path']
    fps = data['fps']
    total_frames = data['total_frames']
    video_width = data.get('width', 1920)
    video_height = data.get('height', 1080)
    detections = data['detections']

    logger.info(f"Processing {len(detections)} frames @ {fps:.1f} fps")

    # Auto-detect tool classes if not provided
    if tool_classes is None:
        # Common DIY/repair tools
        tool_classes = {
            'knife', 'scissors', 'screwdriver', 'hammer', 'wrench', 'pliers',
            'drill', 'saw', 'spatula', 'spoon', 'fork', 'bottle', 'cup',
            'bowl', 'pan', 'pot', 'wok', 'laptop', 'mouse', 'keyboard',
            'cell phone', 'remote'
        }
        logger.info(f"Using {len(tool_classes)} auto-detected tool classes")

    # Initialize tracking state
    previous_positions = {}
    previous_interactions = {}
    frame_contexts = []

    # Process each frame
    for frame_data in detections:
        frame_id = frame_data['frame_id']
        timestamp = frame_data['timestamp']
        frame_objects = frame_data['objects']

        # Detect hands
        hands = detect_hand_positions(frame_objects)

        # Analyze tool interactions
        interactions, previous_interactions = analyze_tool_interactions(
            frame_objects,
            tool_classes,
            previous_interactions
        )

        # Analyze motion
        motion_patterns, previous_positions = analyze_motion_patterns(
            frame_objects,
            previous_positions
        )

        # Analyze scene
        scene_state = analyze_scene_state(
            frame_objects,
            motion_patterns,
            (video_width, video_height)
        )

        # Extract active tools (both interacting and non-interacting)
        active_tools = list(set([
            inter.tool_name for inter in interactions
            if inter.interaction_type in ['using', 'contacting']
        ]))

        # Also include visible tools even if not interacting
        visible_tools = [
            obj['class_name'] for obj in frame_objects
            if obj['class_name'].lower() in tool_classes
        ]
        active_tools.extend([t for t in visible_tools if t not in active_tools])

        # Build context summary
        tool_str = ", ".join(active_tools[:3]) if active_tools else "none"
        motion_count = sum(1 for p in motion_patterns if p.motion_type != "static")
        context_summary = (
            f"Frame {frame_id}: {len(frame_objects)} objects detected. "
            f"Active tools: {tool_str}. "
            f"{motion_count} objects in motion. "
            f"Scene complexity: {scene_state.scene_complexity:.2f}"
        )

        # Create frame context
        ctx = FrameContext(
            frame_id=frame_id,
            timestamp=timestamp,
            hand_positions=hands,
            tool_interactions=interactions,
            motion_patterns=motion_patterns,
            scene_state=scene_state,
            active_tools=active_tools,
            recent_actions=[],  # Would need temporal analysis to fill this
            context_summary=context_summary
        )

        frame_contexts.append(ctx)

    logger.success(f"Processed {len(frame_contexts)} frame contexts")

    # Build tool interaction graph
    logger.info("Building tool interaction graph...")
    tool_graph = build_tool_interaction_graph(frame_contexts)

    # Find dominant tools
    tool_usage_counts = {}
    for ctx in frame_contexts:
        for tool in ctx.active_tools:
            tool_usage_counts[tool] = tool_usage_counts.get(tool, 0) + 1

    dominant_tools = sorted(tool_usage_counts.items(), key=lambda x: x[1], reverse=True)
    dominant_tools = [tool for tool, _ in dominant_tools[:5]]

    # Compute average complexity
    avg_complexity = sum(ctx.scene_state.scene_complexity for ctx in frame_contexts) / len(frame_contexts)

    logger.success(f"Dominant tools: {dominant_tools}")
    logger.info(f"Average scene complexity: {avg_complexity:.2f}")
    logger.info(f"Total tool transitions: {tool_graph.total_transitions}")

    return VideoContext(
        video_path=video_path,
        total_frames=total_frames,
        fps=fps,
        frame_contexts=frame_contexts,
        tool_interaction_graph=tool_graph,
        dominant_tools=dominant_tools,
        average_scene_complexity=avg_complexity
    )


if __name__ == "__main__":
    """
    Validation: Test context enrichment with synthetic detections data.
    """
    from ..utils.log_config import setup_logging
    import tempfile

    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Context Enrichment Module Validation")
    logger.info("=" * 70)

    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Validate Pydantic models
        total_tests += 1
        logger.info("\n[Test 1] Validating Pydantic models...")

        try:
            hand = HandPosition(
                hand_type="right",
                bbox=[100, 100, 150, 150],
                centroid=[125, 125],
                confidence=0.9
            )

            interaction = ToolInteraction(
                tool_id="obj_1",
                tool_name="knife",
                interacting_with=["obj_2"],
                interaction_type="using",
                proximity_score=0.8,
                confidence=0.95
            )

            motion = MotionPattern(
                object_id="obj_1",
                object_name="knife",
                velocity=10.5,
                direction=[5.0, 2.0],
                motion_type="medium"
            )

            scene = SceneState(
                active_objects=["obj_1", "obj_2"],
                dominant_objects=["obj_1"],
                scene_complexity=0.5,
                spatial_layout="centered",
                stability_score=0.8
            )

            ctx = FrameContext(
                frame_id=0,
                timestamp=0.0,
                hand_positions=[hand],
                tool_interactions=[interaction],
                motion_patterns=[motion],
                scene_state=scene,
                active_tools=["knife"],
                context_summary="Test frame"
            )

            logger.success("✓ All Pydantic models validated successfully")

        except Exception as e:
            all_validation_failures.append(f"Test 1: Model validation failed: {e}")

        # Test 2: Test proximity computation
        total_tests += 1
        logger.info("\n[Test 2] Testing proximity computation...")

        try:
            bbox1 = [10, 10, 50, 50]
            bbox2 = [40, 40, 80, 80]  # Overlapping
            proximity = compute_proximity_score(bbox1, bbox2)

            if not (0.0 <= proximity <= 1.0):
                all_validation_failures.append(f"Test 2: Proximity score out of range: {proximity}")
            elif proximity < 0.3:
                all_validation_failures.append(f"Test 2: Expected higher proximity for overlapping boxes: {proximity}")
            else:
                logger.success(f"✓ Proximity computation works: {proximity:.2f} (overlapping boxes)")
        except Exception as e:
            all_validation_failures.append(f"Test 2: Proximity computation failed: {e}")

        # Test 3: Test context enrichment with synthetic data
        total_tests += 1
        logger.info("\n[Test 3] Testing context enrichment with synthetic data...")

        try:
            # Create synthetic detections
            synthetic_data = {
                "video_path": "test_video.mp4",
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
                                "bbox": [100 + i*2, 100, 150 + i*2, 150],
                                "centroid": [125 + i*2, 125],
                                "confidence": 0.95
                            },
                            {
                                "class_name": "bowl",
                                "object_id": "obj_1",
                                "bbox": [200, 200, 300, 300],
                                "centroid": [250, 250],
                                "confidence": 0.90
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

            # Enrich context
            context = enrich_video_context(temp_path, tool_classes={'knife'})

            # Validate results
            if len(context.frame_contexts) != 10:
                all_validation_failures.append(f"Test 3: Expected 10 frame contexts, got {len(context.frame_contexts)}")
            elif 'knife' not in context.dominant_tools:
                all_validation_failures.append(f"Test 3: 'knife' should be in dominant_tools: {context.dominant_tools}")
            elif context.average_scene_complexity < 0 or context.average_scene_complexity > 1:
                all_validation_failures.append(f"Test 3: Invalid complexity: {context.average_scene_complexity}")
            else:
                logger.success(f"✓ Context enrichment produced expected results")
                logger.info(f"  Frame contexts: {len(context.frame_contexts)}")
                logger.info(f"  Dominant tools: {context.dominant_tools}")
                logger.info(f"  Avg complexity: {context.average_scene_complexity:.2f}")

            # Cleanup
            temp_path.unlink()

        except Exception as e:
            all_validation_failures.append(f"Test 3: Context enrichment failed: {e}")
            logger.exception("Context enrichment error")

        # Test 4: Test motion pattern analysis
        total_tests += 1
        logger.info("\n[Test 4] Testing motion pattern analysis...")

        try:
            detections1 = [
                {
                    "object_id": "obj_0",
                    "class_name": "knife",
                    "bbox": [100, 100, 150, 150],
                    "centroid": [125, 125],
                    "confidence": 0.95
                }
            ]
            detections2 = [
                {
                    "object_id": "obj_0",
                    "class_name": "knife",
                    "bbox": [110, 110, 160, 160],
                    "centroid": [135, 135],
                    "confidence": 0.95
                }
            ]

            prev_pos = {}
            patterns1, prev_pos = analyze_motion_patterns(detections1, prev_pos)
            patterns2, prev_pos = analyze_motion_patterns(detections2, prev_pos)

            if len(patterns2) != 1:
                all_validation_failures.append(f"Test 4: Expected 1 motion pattern, got {len(patterns2)}")
            elif patterns2[0].velocity <= 0:
                all_validation_failures.append(f"Test 4: Expected positive velocity, got {patterns2[0].velocity}")
            else:
                logger.success(f"✓ Motion analysis works: velocity={patterns2[0].velocity:.2f}, type={patterns2[0].motion_type}")

        except Exception as e:
            all_validation_failures.append(f"Test 4: Motion analysis failed: {e}")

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
        logger.success("Context enrichment module is validated and ready for integration")
        logger.info("=" * 70)
        sys.exit(0)
