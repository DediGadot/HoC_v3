"""
Task Template Data Models

This module defines Pydantic models for task templates that specify
how to annotate tutorial videos with overlays, arrows, callouts, and effects.

Third-party packages:
- pydantic: https://docs.pydantic.dev/

Sample input: YAML template file
Expected output: Validated TaskTemplate object
"""

from pathlib import Path
from typing import List, Optional, Literal
from pydantic import BaseModel, Field

from loguru import logger


class VisualStyle(BaseModel):
    """
    Visual styling configuration for overlays.

    Defines the default visual appearance of annotations including
    colors, fonts, and layout preferences.

    Example:
        >>> style = VisualStyle(
        ...     arrow_color="#FF6B6B",
        ...     text_size=36,
        ...     use_spotlight_effect=True
        ... )
    """
    arrow_color: str = "#FF6B6B"
    text_font: str = "Arial Bold"
    text_size: int = 36
    text_color: str = "#FFFFFF"
    callout_style: Literal["rounded_rectangle", "speech_bubble", "simple_box"] = "rounded_rectangle"
    callout_bg_color: str = "#000000AA"
    progress_bar_position: Literal["top_left", "top_right", "bottom_left", "bottom_right"] = "top_right"
    use_spotlight_effect: bool = True
    use_step_counter: bool = True


class TemplateObject(BaseModel):
    """
    Object to detect and annotate in a step.

    Specifies what object to look for (using YOLO class),
    how to annotate it (action), and what label to show.

    Attributes:
        name: Human-readable object name
        yolo_class: YOLO class name for detection
        action: Type of annotation to apply
        label: Text label to display (optional)
        position: Label position relative to object
        motion_hint: Expected motion description (optional)

    Example:
        >>> obj = TemplateObject(
        ...     name="rice noodles",
        ...     yolo_class="bowl",
        ...     action="point",
        ...     label="Soak in warm water",
        ...     position="above"
        ... )
    """
    name: str
    yolo_class: str
    action: Literal["point", "highlight", "track", "count", "spotlight", "track_motion"]
    label: Optional[str] = None
    position: Literal["above", "below", "left", "right"] = "above"
    motion_hint: Optional[str] = None


class StepEffect(BaseModel):
    """
    Visual effect applied during a step.

    Defines post-processing effects like background blur,
    motion trails, or zoom effects.

    Attributes:
        type: Type of effect to apply
        intensity: Effect strength (0.0 to 1.0)
        object: Target object for effect (optional)
        trail_length: Length of motion trail in frames (optional)
        exclude_object: Object to exclude from effect (optional)

    Example:
        >>> effect = StepEffect(
        ...     type="blur_background",
        ...     intensity=0.3,
        ...     exclude_object="shrimp"
        ... )
    """
    type: Literal["blur_background", "motion_trail", "zoom_in", "zoom_out"]
    intensity: Optional[float] = Field(None, ge=0.0, le=1.0)
    object: Optional[str] = None
    trail_length: Optional[int] = None
    exclude_object: Optional[str] = None


class TemplateStep(BaseModel):
    """
    Single step in a task template.

    Represents one logical step in the tutorial with associated
    objects, effects, and visual style.

    Attributes:
        id: Step number (1-based)
        title: Short step title
        duration_estimate: Estimated duration (e.g., "30s", "2min")
        description: Detailed step description
        objects: List of objects to annotate
        effects: List of visual effects to apply
        overlay_style: Visual style preset

    Example:
        >>> step = TemplateStep(
        ...     id=1,
        ...     title="Soak noodles",
        ...     duration_estimate="5min",
        ...     description="Soak rice noodles in warm water",
        ...     objects=[obj],
        ...     effects=[],
        ...     overlay_style="standard"
        ... )
    """
    id: int
    title: str
    duration_estimate: str
    description: str
    objects: List[TemplateObject]
    effects: Optional[List[StepEffect]] = []
    overlay_style: Literal["minimal", "standard", "professional"] = "standard"


class SafetyWarning(BaseModel):
    """
    Safety warning to display during a step.

    Used for important safety information that should be
    prominently displayed.

    Attributes:
        step_id: Step number where warning applies
        warning: Warning message text
        position: Screen position for warning
        duration: Display duration in seconds

    Example:
        >>> warning = SafetyWarning(
        ...     step_id=2,
        ...     warning="⚠️ Hot oil - use caution",
        ...     position="top_center",
        ...     duration=5.0
        ... )
    """
    step_id: int
    warning: str
    position: Literal["top_center", "bottom_center", "overlay"]
    duration: float = 5.0


class TaskTemplate(BaseModel):
    """
    Complete task template definition.

    Represents a full tutorial template with metadata, steps,
    styling, and safety information.

    Attributes:
        name: Template name (e.g., "pad_thai", "coffee_machine")
        category: Task category
        duration_estimate: Total estimated duration
        difficulty: Difficulty level
        description: Full task description
        visual_style: Default visual styling
        steps: List of task steps
        safety_warnings: List of safety warnings (optional)

    Example:
        >>> template = TaskTemplate(
        ...     name="pad_thai",
        ...     category="cooking",
        ...     duration_estimate="30min",
        ...     difficulty="intermediate",
        ...     description="Traditional Thai stir-fried rice noodles",
        ...     visual_style=VisualStyle(),
        ...     steps=[step1, step2],
        ...     safety_warnings=[]
        ... )
    """
    name: str
    category: Literal["cooking", "repair"]
    duration_estimate: str
    difficulty: Literal["beginner", "intermediate", "advanced"]
    description: str
    visual_style: VisualStyle
    steps: List[TemplateStep]
    safety_warnings: Optional[List[SafetyWarning]] = []

    @classmethod
    def from_yaml(cls, path: Path) -> "TaskTemplate":
        """
        Load template from YAML file.

        Args:
            path: Path to YAML template file

        Returns:
            TaskTemplate: Validated template object

        Raises:
            FileNotFoundError: If template file doesn't exist
            ValueError: If YAML is invalid or fails validation

        Example:
            >>> template = TaskTemplate.from_yaml(Path("templates/cooking/pad_thai.yaml"))
            >>> print(f"Loaded template: {template.name}")
        """
        import yaml

        path = Path(path)

        if not path.exists():
            raise FileNotFoundError(f"Template file not found: {path}")

        logger.info(f"Loading template from {path}")

        try:
            with open(path, 'r') as f:
                data = yaml.safe_load(f)

            template = cls(**data)

            logger.success(f"Loaded template '{template.name}' with {len(template.steps)} steps")

            return template

        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML in template {path}: {e}")
        except Exception as e:
            raise ValueError(f"Failed to validate template {path}: {e}")

    def to_yaml(self, path: Path) -> None:
        """
        Save template to YAML file.

        Args:
            path: Output YAML file path

        Example:
            >>> template.to_yaml(Path("output/my_template.yaml"))
        """
        import yaml

        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, 'w') as f:
            # Convert to dict and dump as YAML
            yaml.dump(self.model_dump(), f, default_flow_style=False, sort_keys=False)

        logger.info(f"Saved template to {path}")

    def get_step(self, step_id: int) -> Optional[TemplateStep]:
        """
        Get step by ID.

        Args:
            step_id: Step number (1-based)

        Returns:
            TemplateStep or None if not found
        """
        for step in self.steps:
            if step.id == step_id:
                return step
        return None

    def get_all_objects(self) -> List[TemplateObject]:
        """
        Get all unique objects across all steps.

        Returns:
            list: All template objects
        """
        all_objects = []
        seen = set()

        for step in self.steps:
            for obj in step.objects:
                if obj.name not in seen:
                    all_objects.append(obj)
                    seen.add(obj.name)

        return all_objects

    def get_yolo_classes(self) -> List[str]:
        """
        Get all unique YOLO classes needed for detection.

        Returns:
            list: Unique YOLO class names
        """
        classes = set()
        for step in self.steps:
            for obj in step.objects:
                classes.add(obj.yolo_class)

        return sorted(list(classes))


if __name__ == "__main__":
    """
    Validation: Test template models with synthetic data.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Template Models Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Create VisualStyle
        total_tests += 1
        logger.info("\n[Test 1] Creating VisualStyle...")

        style = VisualStyle()

        if style.arrow_color != "#FF6B6B":
            all_validation_failures.append(
                f"Test 1: Expected arrow_color='#FF6B6B', got '{style.arrow_color}'"
            )
        else:
            logger.success("✓ VisualStyle created with defaults")

        # Test 2: Create TemplateObject
        total_tests += 1
        logger.info("\n[Test 2] Creating TemplateObject...")

        obj = TemplateObject(
            name="rice noodles",
            yolo_class="bowl",
            action="point",
            label="Soak in warm water",
            position="above"
        )

        if obj.name != "rice noodles" or obj.yolo_class != "bowl":
            all_validation_failures.append(
                "Test 2: TemplateObject fields not set correctly"
            )
        else:
            logger.success(f"✓ TemplateObject created: {obj.name} ({obj.yolo_class})")

        # Test 3: Create TemplateStep
        total_tests += 1
        logger.info("\n[Test 3] Creating TemplateStep...")

        step = TemplateStep(
            id=1,
            title="Soak noodles",
            duration_estimate="5min",
            description="Soak rice noodles in warm water",
            objects=[obj],
            effects=[],
            overlay_style="standard"
        )

        if step.id != 1 or len(step.objects) != 1:
            all_validation_failures.append(
                "Test 3: TemplateStep fields not set correctly"
            )
        else:
            logger.success(f"✓ TemplateStep created: {step.title} ({len(step.objects)} objects)")

        # Test 4: Create TaskTemplate
        total_tests += 1
        logger.info("\n[Test 4] Creating TaskTemplate...")

        template = TaskTemplate(
            name="test_template",
            category="cooking",
            duration_estimate="30min",
            difficulty="beginner",
            description="Test template for validation",
            visual_style=style,
            steps=[step],
            safety_warnings=[]
        )

        if template.name != "test_template" or len(template.steps) != 1:
            all_validation_failures.append(
                "Test 4: TaskTemplate fields not set correctly"
            )
        else:
            logger.success(f"✓ TaskTemplate created: {template.name} ({len(template.steps)} steps)")

        # Test 5: Template helper methods
        total_tests += 1
        logger.info("\n[Test 5] Testing template helper methods...")

        # Test get_step
        retrieved_step = template.get_step(1)
        if retrieved_step is None or retrieved_step.id != 1:
            all_validation_failures.append(
                "Test 5: get_step() failed"
            )

        # Test get_all_objects
        all_objects = template.get_all_objects()
        if len(all_objects) != 1:
            all_validation_failures.append(
                f"Test 5: get_all_objects() returned {len(all_objects)}, expected 1"
            )

        # Test get_yolo_classes
        yolo_classes = template.get_yolo_classes()
        if yolo_classes != ['bowl']:
            all_validation_failures.append(
                f"Test 5: get_yolo_classes() returned {yolo_classes}, expected ['bowl']"
            )

        if not all_validation_failures or len(all_validation_failures) == 0:
            logger.success("✓ All helper methods working correctly")

        # Test 6: Pydantic validation
        total_tests += 1
        logger.info("\n[Test 6] Testing Pydantic validation...")

        # Test invalid category
        try:
            invalid_template = TaskTemplate(
                name="invalid",
                category="invalid_category",  # Should fail
                duration_estimate="30min",
                difficulty="beginner",
                description="Test",
                visual_style=style,
                steps=[step]
            )
            all_validation_failures.append(
                "Test 6: Pydantic should reject invalid category"
            )
        except Exception:
            # Expected - validation should fail
            logger.success("✓ Pydantic validation correctly rejects invalid values")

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
        logger.success("Template models are validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
