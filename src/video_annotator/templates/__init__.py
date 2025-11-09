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

__all__ = [
    'VisualStyle',
    'TemplateObject',
    'StepEffect',
    'TemplateStep',
    'SafetyWarning',
    'TaskTemplate'
]
