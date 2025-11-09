"""
Utilities package for video annotation.

This package contains helper modules for video I/O, logging, and signal smoothing.
"""

from .video_io import (
    VideoReader,
    VideoWriter,
    get_video_info,
    extract_keyframes,
    check_gpu_available
)
from .log_config import setup_logging, progress_bar, ProgressLogger
from .smoothing import OneEuroFilter, BBoxSmoother, compute_jitter

__all__ = [
    # Video I/O
    'VideoReader',
    'VideoWriter',
    'get_video_info',
    'extract_keyframes',
    'check_gpu_available',
    # Logging
    'setup_logging',
    'progress_bar',
    'ProgressLogger',
    # Smoothing
    'OneEuroFilter',
    'BBoxSmoother',
    'compute_jitter'
]
