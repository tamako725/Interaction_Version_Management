# -*- coding: utf-8 -*-
"""
📂 RPG风格存档系统
包含经验值、等级、多存档槽位功能
"""

import os
import json
from datetime import datetime


class SaveSlot:
    """存档槽位"""
    
    def __init__(self, slot_id: int):
        self.slot_id = slot_id
        self.current_level = 1
        self.current_exp = 0
        self.dialogue_count = 0
        self.unlocked_features = ["emotion"]
        self.achievements = []
        self.last_played = None
        self.player_name = f"玩家{slot_id}"
    
    def is_empty(self) -> bool:
        """检查是否为空存档"""
        return self.current_level == 1 and self.current_exp == 0 and self.dialogue_count == 0
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "slot_id": self.slot_id,
            "current_level": self.current_level,
            "current_exp": self.current_exp,
            "dialogue_count": self.dialogue_count,
            "unlocked_features": self.unlocked_features,
            "achievements": self.achievements,
            "last_played": self.last_played,
            "player_name": self.player_name
        }
    
    @classmethod
    def from_dict(cls, data: dict):
        """从字典恢复"""
        slot = cls(data["slot_id"])
        slot.current_level = data.get("current_level", 1)
        slot.current_exp = data.get("current_exp", 0)
        slot.dialogue_count = data.get("dialogue_count", 0)
        slot.unlocked_features = data.get("unlocked_features", ["emotion"])
        slot.achievements = data.get("achievements", [])
        slot.last_played = data.get("last_played")
        slot.player_name = data.get("player_name", f"玩家{data['slot_id']}")
        return slot


class SaveSystem:
    """存档系统"""
    
    # 等级配置
    LEVELS = {
        1: {"name": "婴儿", "exp_required": 0, "color": "🟢", "unlock": ["emotion"]},
        2: {"name": "牙牙学语", "exp_required": 50, "color": "🔵", "unlock": ["parrot"]},
        3: {"name": "小歌唱家", "exp_required": 150, "color": "🟡", "unlock": ["sing"]},
        4: {"name": "语言天才", "exp_required": 300, "color": "🔴", "unlock": ["all"]},
    }
    
    # 成就配置
    ACHIEVEMENTS = {
        "first_word": {"name": "第一句话", "desc": "完成第一次对话"},
        "emotion_master": {"name": "情感专家", "desc": "识别10种不同情绪"},
        "parrot_pro": {"name": "鹦鹉大师", "desc": "成功模仿50次"},
        "song_star": {"name": "小歌星", "desc": "完成10次唱歌跟唱"},
    }
    
    def __init__(self, save_dir: str = "saves"):
        self.save_dir = save_dir
        self.slots = [SaveSlot(i + 1) for i in range(3)]  # 3个存档槽位
        self.current_slot = None
        self.load_all_slots()
    
    def get_save_path(self, slot_id: int) -> str:
        """获取存档文件路径"""
        os.makedirs(self.save_dir, exist_ok=True)
        return os.path.join(self.save_dir, f"save_{slot_id}.json")
    
    def load_slot(self, slot_id: int) -> SaveSlot:
        """加载单个存档槽位"""
        path = self.get_save_path(slot_id)
        
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return SaveSlot.from_dict(data)
            except Exception as e:
                print(f"⚠️ 读取存档失败: {e}")
        
        return SaveSlot(slot_id)
    
    def load_all_slots(self):
        """加载所有存档槽位"""
        for i, slot in enumerate(self.slots):
            self.slots[i] = self.load_slot(i + 1)
    
    def save_slot(self, slot: SaveSlot):
        """保存单个存档槽位"""
        path = self.get_save_path(slot.slot_id)
        
        try:
            slot.last_played = datetime.now().isoformat()
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(slot.to_dict(), f, ensure_ascii=False, indent=2)
            print(f"✅ 存档已保存到槽位 {slot.slot_id}")
        except Exception as e:
            print(f"⚠️ 保存存档失败: {e}")
    
    def select_slot(self) -> SaveSlot:
        """显示存档选择界面"""
        print("\n📂 选择存档槽位：")
        
        for i, slot in enumerate(self.slots):
            if slot.is_empty():
                status = "空槽位"
            else:
                level_info = self.LEVELS.get(slot.current_level, {})
                status = f"{level_info.get('color', '⚪')} Lv.{slot.current_level} {level_info.get('name', '未知')}"
            
            print(f"  {i + 1}. {status}")
        
        while True:
            try:
                choice = int(input("请选择存档槽位 (1-3): "))
                if 1 <= choice <= 3:
                    self.current_slot = self.slots[choice - 1]
                    
                    if self.current_slot.is_empty():
                        name = input("请输入玩家名称 (回车使用默认): ").strip()
                        if name:
                            self.current_slot.player_name = name
                    
                    return self.current_slot
                else:
                    print("❌ 请输入1-3")
            except ValueError:
                print("❌ 请输入数字")
    
    def add_exp(self, points: int) -> bool:
        """增加经验值"""
        if not self.current_slot:
            return False
        
        self.current_slot.current_exp += points
        self.current_slot.dialogue_count += 1
        
        # 检查升级
        for level, config in self.LEVELS.items():
            if (self.current_slot.current_exp >= config["exp_required"] and 
                level > self.current_slot.current_level):
                
                self.current_slot.current_level = level
                
                # 解锁新功能
                for feature in config.get("unlock", []):
                    if feature not in self.current_slot.unlocked_features:
                        self.current_slot.unlocked_features.append(feature)
                
                print(f"\n🎉 {config['color']} 升级！当前等级：{config['name']} (Lv.{level})")
                self.save_slot(self.current_slot)
                return True
        
        return False
    
    def check_achievements(self):
        """检查成就解锁"""
        if not self.current_slot:
            return
        
        dialogue_count = self.current_slot.dialogue_count
        
        if dialogue_count == 1 and "first_word" not in self.current_slot.achievements:
            self.current_slot.achievements.append("first_word")
            self._show_achievement("first_word")
        
        if dialogue_count >= 10 and "emotion_master" not in self.current_slot.achievements:
            self.current_slot.achievements.append("emotion_master")
            self._show_achievement("emotion_master")
        
        if dialogue_count >= 50 and "parrot_pro" not in self.current_slot.achievements:
            self.current_slot.achievements.append("parrot_pro")
            self._show_achievement("parrot_pro")
        
        if dialogue_count >= 100 and "song_star" not in self.current_slot.achievements:
            self.current_slot.achievements.append("song_star")
            self._show_achievement("song_star")
    
    def _show_achievement(self, achievement_id: str):
        """显示成就解锁信息"""
        achievement = self.ACHIEVEMENTS.get(achievement_id)
        if achievement:
            print(f"\n🏆 成就解锁！【{achievement['name']}】- {achievement['desc']}")
    
    def get_progress(self) -> str:
        """获取进度信息"""
        if not self.current_slot:
            return ""
        
        level = self.current_slot.current_level
        exp = self.current_slot.current_exp
        
        # 计算当前等级进度
        current_config = self.LEVELS.get(level, {})
        current_exp_required = current_config.get("exp_required", 0)
        
        # 计算下一级所需经验
        next_level = min(level + 1, max(self.LEVELS.keys()))
        next_config = self.LEVELS.get(next_level, {})
        next_exp_required = next_config.get("exp_required", current_exp_required)
        
        progress = (exp - current_exp_required) / (next_exp_required - current_exp_required + 1)
        bar_length = 20
        filled = int(bar_length * progress)
        bar = "█" * filled + "░" * (bar_length - filled)
        
        return (f"{current_config.get('color', '⚪')} Lv.{level} {current_config.get('name', '未知')}\n"
                f"经验值 [{bar}] {exp}/{next_exp_required}\n"
                f"对话次数: {self.current_slot.dialogue_count}")
    
    def get_phase(self) -> int:
        """获取当前学习阶段"""
        if not self.current_slot:
            return 1
        
        dialogue_count = self.current_slot.dialogue_count
        
        if dialogue_count < 10:
            return 1
        elif dialogue_count < 20:
            return 2
        else:
            return 3
