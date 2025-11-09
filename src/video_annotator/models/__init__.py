"""
Models package for object detection and analysis.

This package contains model wrappers and utilities for running inference
on video frames.
"""

from .yolo_detector import YOLODetector, setup_yolo_model, benchmark_batch_size
from .gemini_client import GeminiClient

__all__ = ['YOLODetector', 'setup_yolo_model', 'benchmark_batch_size', 'GeminiClient']
