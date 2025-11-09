"""
Templates package for task template management.

This package contains template data models and loaders for defining
tutorial annotation specifications.
"""

from .base import (
    VisualStyle,
    TemplateObject,
    StepEffect,
    TemplateStep,
    SafetyWarning,
    TaskTemplate
)
from .loader import (
    TemplateRegistry,
    get_default_registry,
    set_default_registry
)

__all__ = [
    # Data models
    'VisualStyle',
    'TemplateObject',
    'StepEffect',
    'TemplateStep',
    'SafetyWarning',
    'TaskTemplate',
    # Loader
    'TemplateRegistry',
    'get_default_registry',
    'set_default_registry'
]
