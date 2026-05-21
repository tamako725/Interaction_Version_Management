# -*- coding: utf-8 -*-
"""
🦜 鹦鹉学舌技能
用婴儿声音重复用户的话
"""

from .base_skill import BaseSkill
import ca as parrot_sys
import re


class ParrotSkill(BaseSkill):
    """鹦鹉学舌技能"""
    
    def can_handle(self, text: str, phase: int) -> bool:
        """阶段2和阶段3可用，且必须是中文"""
        if not text:
            return False
        
        has_chinese = bool(re.search('[\u4e00-\u9fff]', text))
        return phase >= 2 and has_chinese
    
    async def execute(self, text: str) -> None:
        """执行鹦鹉学舌"""
        await parrot_sys.handle_text(text)
    
    def get_name(self) -> str:
        return "鹦鹉学舌"
    
    def get_description(self) -> str:
        return "用婴儿声音重复用户的话"
    
    def get_icon(self) -> str:
        return "🦜"
