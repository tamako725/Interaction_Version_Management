# -*- coding: utf-8 -*-
"""
🔧 技能基类
所有技能的抽象接口
"""

from abc import ABC, abstractmethod


class BaseSkill(ABC):
    """技能基类"""
    
    @abstractmethod
    def can_handle(self, text: str, phase: int) -> bool:
        """判断是否能处理当前请求
        
        Args:
            text: 用户输入文本（可能为None，如唱歌时）
            phase: 当前学习阶段
        
        Returns:
            bool: 是否能处理
        """
        pass
    
    @abstractmethod
    async def execute(self, text: str) -> None:
        """执行技能
        
        Args:
            text: 用户输入文本
        """
        pass
    
    @abstractmethod
    def get_name(self) -> str:
        """获取技能名称"""
        pass
    
    @abstractmethod
    def get_description(self) -> str:
        """获取技能描述"""
        pass
    
    def get_icon(self) -> str:
        """获取技能图标（可选）"""
        return "⭐"
