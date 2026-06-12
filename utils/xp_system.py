# -*- coding: utf-8 -*-
"""
📊 多维经验值分配系统 (Multi-Dimensional XP Allocator)
负责管理双分支经验值系统和状态机
"""

import json
import os
from typing import Dict, Any, Tuple

class XPSystem:
    """RPG经验值系统"""
    
    # 分支名称
    BRANCH_PET_INTIMACY = "branch_pet_intimacy"      # 仿生情感分支
    BRANCH_HUMAN_COGNITION = "branch_human_cognition" # 人类认知分支
    
    # 工具类型
    TOOL_VOCAL_MOTHERESE = "tool_vocal_motherese"
    TOOL_EXPLICIT_TEACHING = "tool_explicit_teaching"
    TOOL_AMBIENT_EAVESDROPPING = "tool_ambient_eavesdropping"
    
    def __init__(self, config_path: str = "save_configs/rpg_matrix_config.json"):
        self.config_path = config_path
        self.config = self._load_config()
        self._init_branches()
    
    def _load_config(self) -> Dict[str, Any]:
        """加载或创建配置文件"""
        default_config = {
            "system_class": "Yuanbao_Acoustic_Agent",
            "growth_branches": {
                self.BRANCH_PET_INTIMACY: {
                    "branch_level": 1,
                    "current_xp": 0,
                    "level_up_thresholds": [100, 300, 800],
                    "unlocked_nodes": ["non_verbal_humming"]
                },
                self.BRANCH_HUMAN_COGNITION: {
                    "branch_level": 1,
                    "current_xp": 0,
                    "level_up_thresholds": [150, 400, 1000],
                    "unlocked_nodes": ["explicit_echo"]
                }
            },
            "interaction_tools_matrix": {
                self.TOOL_VOCAL_MOTHERESE: {
                    "target_branch_allocation": {
                        self.BRANCH_PET_INTIMACY: 0.8,
                        self.BRANCH_HUMAN_COGNITION: 0.2
                    }
                },
                self.TOOL_EXPLICIT_TEACHING: {
                    "target_branch_allocation": {
                        self.BRANCH_PET_INTIMACY: 0.1,
                        self.BRANCH_HUMAN_COGNITION: 0.9
                    }
                },
                self.TOOL_AMBIENT_EAVESDROPPING: {
                    "target_branch_allocation": {
                        self.BRANCH_PET_INTIMACY: 0.3,
                        self.BRANCH_HUMAN_COGNITION: 0.7
                    }
                }
            }
        }
        
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                print(f"⚠️ 加载配置失败，使用默认配置: {e}")
                return default_config
        else:
            self._save_config(default_config)
            return default_config
    
    def _save_config(self, config: Dict[str, Any]):
        """保存配置文件"""
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    
    def _init_branches(self):
        """初始化分支数据"""
        # 确保speaking_xp存在
        if 'speaking_xp' not in self.config:
            self.config['speaking_xp'] = 0

        if self.BRANCH_PET_INTIMACY not in self.config["growth_branches"]:
            self.config["growth_branches"][self.BRANCH_PET_INTIMACY] = {
                "branch_level": 1,
                "current_xp": 0,
                "level_up_thresholds": [100, 300, 800],
                "unlocked_nodes": ["non_verbal_humming"]
            }
        
        if self.BRANCH_HUMAN_COGNITION not in self.config["growth_branches"]:
            self.config["growth_branches"][self.BRANCH_HUMAN_COGNITION] = {
                "branch_level": 1,
                "current_xp": 0,
                "level_up_thresholds": [150, 400, 1000],
                "unlocked_nodes": ["explicit_echo"]
            }

    def get_speaking_xp(self) -> int:
        """获取说话XP"""
        return self.config.get('speaking_xp', 0)

    def set_speaking_xp(self, speaking_xp: int):
        """设置说话XP"""
        self.config['speaking_xp'] = speaking_xp
        self._save_config(self.config)
    
    def calculate_base_xp(self, text_length: int, interaction_duration: float = 1.0) -> int:
        """
        计算基础经验值
        
        Args:
            text_length: 文本长度
            interaction_duration: 交互时长（秒）
        
        Returns:
            基础XP值
        """
        # 基础分 = 字数奖励 + 时长奖励
        word_bonus = min(text_length // 5, 10)  # 每5字+1分，最高10分
        time_bonus = min(int(interaction_duration), 5)  # 每秒+1分，最高5分
        base_xp = 5 + word_bonus + time_bonus  # 基础5分
        return base_xp
    
    def allocate_xp(self, tool_type: str, text: str) -> Dict[str, int]:
        """
        根据工具类型分配经验值
        
        Args:
            tool_type: 交互工具类型
            text: 用户输入文本
        
        Returns:
            各分支获得的XP
        """
        base_xp = self.calculate_base_xp(len(text))
        
        # 获取分配权重
        if tool_type in self.config["interaction_tools_matrix"]:
            weights = self.config["interaction_tools_matrix"][tool_type]["target_branch_allocation"]
        else:
            # 默认分配
            weights = {
                self.BRANCH_PET_INTIMACY: 0.5,
                self.BRANCH_HUMAN_COGNITION: 0.5
            }
        
        # 分配XP
        pet_xp = int(base_xp * weights.get(self.BRANCH_PET_INTIMACY, 0.5))
        cog_xp = int(base_xp * weights.get(self.BRANCH_HUMAN_COGNITION, 0.5))
        
        # 确保至少有1点XP
        if pet_xp == 0 and base_xp > 0:
            pet_xp = 1
        if cog_xp == 0 and base_xp > 0:
            cog_xp = 1
        
        # 更新分支XP
        self.config["growth_branches"][self.BRANCH_PET_INTIMACY]["current_xp"] += pet_xp
        self.config["growth_branches"][self.BRANCH_HUMAN_COGNITION]["current_xp"] += cog_xp
        
        # 检查等级提升
        self._check_level_up()
        
        # 保存配置
        self._save_config(self.config)
        
        return {
            self.BRANCH_PET_INTIMACY: pet_xp,
            self.BRANCH_HUMAN_COGNITION: cog_xp,
            "base_xp": base_xp
        }
    
    def _check_level_up(self):
        """检查并处理等级提升"""
        for branch_name, branch_data in self.config["growth_branches"].items():
            current_level = branch_data["branch_level"]
            current_xp = branch_data["current_xp"]
            thresholds = branch_data["level_up_thresholds"]
            
            # 检查是否可以升级
            for idx, threshold in enumerate(thresholds):
                target_level = idx + 1
                if current_level <= target_level and current_xp >= threshold:
                    branch_data["branch_level"] = target_level + 1
                    print(f"🎉 {self.get_branch_name(branch_name)} 升级到 Lv.{target_level + 1}!")
    
    def get_branch_level(self, branch_name: str) -> int:
        """获取分支等级"""
        return self.config["growth_branches"].get(branch_name, {}).get("branch_level", 1)
    
    def get_branch_xp(self, branch_name: str) -> int:
        """获取分支当前XP"""
        return self.config["growth_branches"].get(branch_name, {}).get("current_xp", 0)
    
    def get_branch_threshold(self, branch_name: str) -> int:
        """获取下一级所需XP"""
        branch_data = self.config["growth_branches"].get(branch_name, {})
        current_level = branch_data.get("branch_level", 1) - 1
        thresholds = branch_data.get("level_up_thresholds", [])
        
        if current_level < len(thresholds):
            return thresholds[current_level]
        return float('inf')  # 已满级
    
    def get_total_xp(self) -> int:
        """获取总XP"""
        pet_xp = self.get_branch_xp(self.BRANCH_PET_INTIMACY)
        cog_xp = self.get_branch_xp(self.BRANCH_HUMAN_COGNITION)
        return pet_xp + cog_xp
    
    def get_global_stage(self) -> Tuple[int, str]:
        """获取全局发育阶段"""
        total_xp = self.get_total_xp()
        
        if total_xp < 100:
            return 1, "非语义拟声期"
        elif total_xp < 400:
            return 2, "语言学语期"
        else:
            return 3, "全能表达期"
    
    def get_branch_name(self, branch_name: str) -> str:
        """获取分支中文名称"""
        names = {
            self.BRANCH_PET_INTIMACY: "仿生情感",
            self.BRANCH_HUMAN_COGNITION: "人类认知"
        }
        return names.get(branch_name, branch_name)
    
    def get_tool_name(self, tool_type: str) -> str:
        """获取工具中文名称"""
        names = {
            self.TOOL_VOCAL_MOTHERESE: "音调拟态流",
            self.TOOL_EXPLICIT_TEACHING: "显性教学流",
            self.TOOL_AMBIENT_EAVESDROPPING: "隐性旁听流"
        }
        return names.get(tool_type, tool_type)
    
    def get_status(self) -> Dict[str, Any]:
        """获取当前状态摘要"""
        stage, stage_name = self.get_global_stage()
        
        return {
            "stage": stage,
            "stage_name": stage_name,
            "total_xp": self.get_total_xp(),
            "branches": {
                self.BRANCH_PET_INTIMACY: {
                    "name": self.get_branch_name(self.BRANCH_PET_INTIMACY),
                    "level": self.get_branch_level(self.BRANCH_PET_INTIMACY),
                    "current_xp": self.get_branch_xp(self.BRANCH_PET_INTIMACY),
                    "next_threshold": self.get_branch_threshold(self.BRANCH_PET_INTIMACY),
                    "unlocked_nodes": self.config["growth_branches"][self.BRANCH_PET_INTIMACY]["unlocked_nodes"]
                },
                self.BRANCH_HUMAN_COGNITION: {
                    "name": self.get_branch_name(self.BRANCH_HUMAN_COGNITION),
                    "level": self.get_branch_level(self.BRANCH_HUMAN_COGNITION),
                    "current_xp": self.get_branch_xp(self.BRANCH_HUMAN_COGNITION),
                    "next_threshold": self.get_branch_threshold(self.BRANCH_HUMAN_COGNITION),
                    "unlocked_nodes": self.config["growth_branches"][self.BRANCH_HUMAN_COGNITION]["unlocked_nodes"]
                }
            }
        }
    
    def reset(self):
        """重置所有进度"""
        self.config["growth_branches"][self.BRANCH_PET_INTIMACY] = {
            "branch_level": 1,
            "current_xp": 0,
            "level_up_thresholds": [100, 300, 800],
            "unlocked_nodes": ["non_verbal_humming"]
        }
        self.config["growth_branches"][self.BRANCH_HUMAN_COGNITION] = {
            "branch_level": 1,
            "current_xp": 0,
            "level_up_thresholds": [150, 400, 1000],
            "unlocked_nodes": ["explicit_echo"]
        }
        self._save_config(self.config)
        print("🔄 经验值系统已重置")


# 测试代码
if __name__ == "__main__":
    xp_system = XPSystem()
    
    print("📊 初始状态:")
    status = xp_system.get_status()
    print(json.dumps(status, ensure_ascii=False, indent=2))
    print()
    
    # 模拟不同工具类型的交互
    interactions = [
        ("tool_vocal_motherese", "啊~ 小宝贝真乖~"),
        ("tool_explicit_teaching", "叫爸爸"),
        ("tool_ambient_eavesdropping", "明天我要去公园玩，天气真好"),
        ("tool_vocal_motherese", "哇哦，太棒了！"),
        ("tool_explicit_teaching", "说你好"),
    ]
    
    for tool_type, text in interactions:
        result = xp_system.allocate_xp(tool_type, text)
        print(f"🔄 交互: {xp_system.get_tool_name(tool_type)}")
        print(f"   输入: {text}")
        print(f"   XP分配: 基础={result['base_xp']}, 情感+{result['branch_pet_intimacy']}, 认知+{result['branch_human_cognition']}")
        print()
    
    print("📊 更新后状态:")
    status = xp_system.get_status()
    print(json.dumps(status, ensure_ascii=False, indent=2))
