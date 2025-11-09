"""
Template Loader and Registry

This module provides a registry for loading and caching task templates
from YAML files with automatic directory scanning.

Third-party packages:
- pydantic: https://docs.pydantic.dev/

Sample input: Template name (e.g., "pad_thai")
Expected output: Loaded and validated TaskTemplate object
"""

from pathlib import Path
from typing import Dict, List, Optional
from loguru import logger

from .base import TaskTemplate


class TemplateRegistry:
    """
    Registry for loading and caching task templates.

    This class manages template loading from YAML files with automatic
    caching to avoid repeated file I/O.

    Attributes:
        templates_dir: Base directory containing template subdirectories
        cache: Dictionary mapping template names to loaded templates

    Example:
        >>> registry = TemplateRegistry(Path("templates"))
        >>> template = registry.load("pad_thai")
        >>> print(f"Loaded: {template.name} with {len(template.steps)} steps")
    """

    def __init__(self, templates_dir: Path):
        """
        Initialize template registry.

        Args:
            templates_dir: Path to templates directory (containing cooking/, repair/, etc.)
        """
        self.templates_dir = Path(templates_dir)
        self.cache: Dict[str, TaskTemplate] = {}

        if not self.templates_dir.exists():
            logger.warning(f"Templates directory does not exist: {self.templates_dir}")
            logger.info("Creating templates directory...")
            self.templates_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Template registry initialized: {self.templates_dir}")

    def load(self, template_name: str, force_reload: bool = False) -> TaskTemplate:
        """
        Load template by name.

        Searches for template in category subdirectories (cooking/, repair/).
        Caches loaded templates for subsequent calls.

        Args:
            template_name: Template name without extension (e.g., "pad_thai")
            force_reload: If True, reload from disk even if cached

        Returns:
            TaskTemplate: Loaded and validated template

        Raises:
            FileNotFoundError: If template file not found
            ValueError: If template fails validation

        Example:
            >>> template = registry.load("coffee_machine")
            >>> template = registry.load("pad_thai", force_reload=True)
        """
        # Check cache first (unless force reload)
        if not force_reload and template_name in self.cache:
            logger.debug(f"Loading template '{template_name}' from cache")
            return self.cache[template_name]

        # Search in category subdirectories
        categories = ['cooking', 'repair']

        for category in categories:
            template_path = self.templates_dir / category / f"{template_name}.yaml"

            if template_path.exists():
                logger.info(f"Loading template '{template_name}' from {category}/")

                try:
                    template = TaskTemplate.from_yaml(template_path)

                    # Cache the loaded template
                    self.cache[template_name] = template

                    logger.success(
                        f"Loaded template '{template_name}': "
                        f"{len(template.steps)} steps, {template.difficulty} difficulty"
                    )

                    return template

                except Exception as e:
                    logger.error(f"Failed to load template '{template_name}': {e}")
                    raise

        # Template not found
        raise FileNotFoundError(
            f"Template '{template_name}' not found in {categories}. "
            f"Available templates: {self.list_template_names()}"
        )

    def list_templates(self) -> Dict[str, List[str]]:
        """
        List all available templates by category.

        Returns:
            dict: Mapping of category -> list of template names

        Example:
            >>> templates = registry.list_templates()
            >>> print(f"Cooking: {templates['cooking']}")
            >>> print(f"Repair: {templates['repair']}")
        """
        templates = {'cooking': [], 'repair': []}

        for category in templates.keys():
            category_dir = self.templates_dir / category

            if category_dir.exists() and category_dir.is_dir():
                # Find all .yaml files
                yaml_files = sorted(category_dir.glob("*.yaml"))

                for yaml_file in yaml_files:
                    templates[category].append(yaml_file.stem)

        return templates

    def list_template_names(self) -> List[str]:
        """
        Get flat list of all available template names.

        Returns:
            list: All template names (without category)

        Example:
            >>> names = registry.list_template_names()
            >>> print(f"Available: {', '.join(names)}")
        """
        all_templates = []
        templates_by_category = self.list_templates()

        for templates in templates_by_category.values():
            all_templates.extend(templates)

        return sorted(all_templates)

    def get_template_path(self, template_name: str) -> Optional[Path]:
        """
        Get file path for a template.

        Args:
            template_name: Template name

        Returns:
            Path or None if not found
        """
        categories = ['cooking', 'repair']

        for category in categories:
            template_path = self.templates_dir / category / f"{template_name}.yaml"

            if template_path.exists():
                return template_path

        return None

    def clear_cache(self) -> None:
        """
        Clear the template cache.

        Useful for forcing reload of all templates from disk.

        Example:
            >>> registry.clear_cache()
            >>> template = registry.load("pad_thai")  # Reloads from disk
        """
        self.cache.clear()
        logger.info("Template cache cleared")

    def preload_all(self) -> int:
        """
        Preload all available templates into cache.

        Returns:
            int: Number of templates loaded

        Example:
            >>> count = registry.preload_all()
            >>> print(f"Preloaded {count} templates")
        """
        count = 0

        for template_name in self.list_template_names():
            try:
                self.load(template_name)
                count += 1
            except Exception as e:
                logger.warning(f"Failed to preload template '{template_name}': {e}")

        logger.success(f"Preloaded {count} templates into cache")
        return count


# Global registry instance (can be configured by application)
_default_registry: Optional[TemplateRegistry] = None


def get_default_registry() -> TemplateRegistry:
    """
    Get or create the default global template registry.

    Returns:
        TemplateRegistry: Default registry instance

    Example:
        >>> registry = get_default_registry()
        >>> template = registry.load("pad_thai")
    """
    global _default_registry

    if _default_registry is None:
        # Default to 'templates' directory in project root
        templates_dir = Path(__file__).parent.parent.parent.parent / "templates"
        _default_registry = TemplateRegistry(templates_dir)

    return _default_registry


def set_default_registry(registry: TemplateRegistry) -> None:
    """
    Set the default global template registry.

    Args:
        registry: TemplateRegistry instance to use as default

    Example:
        >>> custom_registry = TemplateRegistry(Path("/custom/templates"))
        >>> set_default_registry(custom_registry)
    """
    global _default_registry
    _default_registry = registry
    logger.info("Default template registry updated")


if __name__ == "__main__":
    """
    Validation: Test template registry with real templates.
    """
    import sys
    from ..utils.log_config import setup_logging

    # Setup logging for validation
    setup_logging(level="INFO")

    logger.info("=" * 70)
    logger.info("Template Registry Validation")
    logger.info("=" * 70)

    # Track all validation failures
    all_validation_failures = []
    total_tests = 0

    try:
        # Test 1: Create registry
        total_tests += 1
        logger.info("\n[Test 1] Creating TemplateRegistry...")

        templates_dir = Path(__file__).parent.parent.parent.parent / "templates"
        registry = TemplateRegistry(templates_dir)

        if not registry.templates_dir.exists():
            all_validation_failures.append(
                f"Test 1: Templates directory not found: {registry.templates_dir}"
            )
        else:
            logger.success(f"✓ Registry created: {registry.templates_dir}")

        # Test 2: List templates
        total_tests += 1
        logger.info("\n[Test 2] Listing available templates...")

        templates = registry.list_templates()

        if not isinstance(templates, dict):
            all_validation_failures.append(
                f"Test 2: Expected dict, got {type(templates)}"
            )
        elif 'cooking' not in templates or 'repair' not in templates:
            all_validation_failures.append(
                "Test 2: Missing 'cooking' or 'repair' categories"
            )
        else:
            logger.success(f"✓ Found templates:")
            for category, names in templates.items():
                logger.info(f"  {category}: {', '.join(names) if names else '(none)'}")

        # Test 3: Load pad_thai template
        total_tests += 1
        logger.info("\n[Test 3] Loading pad_thai template...")

        if 'pad_thai' in registry.list_template_names():
            template = registry.load("pad_thai")

            if template.name != "pad_thai":
                all_validation_failures.append(
                    f"Test 3: Expected name='pad_thai', got '{template.name}'"
                )
            elif template.category != "cooking":
                all_validation_failures.append(
                    f"Test 3: Expected category='cooking', got '{template.category}'"
                )
            else:
                logger.success(f"✓ Loaded pad_thai: {len(template.steps)} steps")
        else:
            logger.warning("⚠ pad_thai template not found - skipping test")

        # Test 4: Cache functionality
        total_tests += 1
        logger.info("\n[Test 4] Testing template caching...")

        if 'pad_thai' in registry.list_template_names():
            # Load again (should come from cache)
            template2 = registry.load("pad_thai")

            # Should be same object (cached)
            if template2 is not template:
                all_validation_failures.append(
                    "Test 4: Cache not working (different object returned)"
                )
            else:
                logger.success("✓ Cache working correctly")

                # Check cache size
                if len(registry.cache) != 1:
                    all_validation_failures.append(
                        f"Test 4: Expected cache size 1, got {len(registry.cache)}"
                    )
        else:
            logger.warning("⚠ Skipping cache test (no templates)")

        # Test 5: Force reload
        total_tests += 1
        logger.info("\n[Test 5] Testing force reload...")

        if 'pad_thai' in registry.list_template_names():
            template3 = registry.load("pad_thai", force_reload=True)

            # Should be different object (reloaded)
            if template3 is template:
                all_validation_failures.append(
                    "Test 5: Force reload not working (same object returned)"
                )
            else:
                logger.success("✓ Force reload working correctly")
        else:
            logger.warning("⚠ Skipping force reload test")

        # Test 6: Clear cache
        total_tests += 1
        logger.info("\n[Test 6] Testing cache clear...")

        registry.clear_cache()

        if len(registry.cache) != 0:
            all_validation_failures.append(
                f"Test 6: Cache not cleared (size: {len(registry.cache)})"
            )
        else:
            logger.success("✓ Cache cleared successfully")

        # Test 7: Preload all templates
        total_tests += 1
        logger.info("\n[Test 7] Testing preload_all()...")

        count = registry.preload_all()

        if count == 0:
            logger.warning("⚠ No templates to preload")
        else:
            logger.success(f"✓ Preloaded {count} templates")

            if len(registry.cache) != count:
                all_validation_failures.append(
                    f"Test 7: Cache size ({len(registry.cache)}) doesn't match preload count ({count})"
                )

        # Test 8: Template not found error
        total_tests += 1
        logger.info("\n[Test 8] Testing error handling...")

        try:
            registry.load("nonexistent_template")
            all_validation_failures.append(
                "Test 8: Should raise FileNotFoundError for missing template"
            )
        except FileNotFoundError as e:
            logger.success(f"✓ Correctly raised FileNotFoundError: {e}")
        except Exception as e:
            all_validation_failures.append(
                f"Test 8: Wrong exception type: {type(e).__name__}"
            )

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
        logger.success("Template registry is validated and ready for use")
        logger.info("=" * 70)
        sys.exit(0)
