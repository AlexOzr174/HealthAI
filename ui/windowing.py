"""Совместимость: показ окна вынесен в core.gui_platform."""
from core.gui_platform import ensure_visible_gui_platform, present_window

__all__ = ["ensure_visible_gui_platform", "present_window"]
