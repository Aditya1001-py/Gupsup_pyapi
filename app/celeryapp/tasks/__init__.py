"""
Celery Tasks Module

This module automatically registers all task classes for Celery discovery.
Import all task modules here to ensure they are registered with Celery.
"""

from .image_bg_removal import ImageBgRemovalTask

# Export tasks for external use
__all__ = [
    "ImageBgRemovalTask",
]