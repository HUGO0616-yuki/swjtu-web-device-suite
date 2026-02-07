"""
恢复模块包 - 提供自动恢复和系统状态管理功能
"""

from .auto_recovery import RecoveryManager
from .state_manager import StateManager

__all__ = ['RecoveryManager', 'StateManager']