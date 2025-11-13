"""
Overlay generators for NEXTGEN predictive features.

This package contains overlay generators for:
- Next-step hints (subtle callouts before actions)
- Pre-emptive warnings (attention-grabbing alerts before danger)
- Skill indicators (difficulty badges)
- Technique highlights (pro tips for advanced users)
"""

from .next_step_hints import NextStepHintGenerator
from .preemptive_warnings import PreemptiveWarningGenerator
from .skill_indicators import SkillIndicatorGenerator
from .technique_highlights import TechniqueHighlightGenerator

__all__ = [
    "NextStepHintGenerator",
    "PreemptiveWarningGenerator",
    "SkillIndicatorGenerator",
    "TechniqueHighlightGenerator",
]
