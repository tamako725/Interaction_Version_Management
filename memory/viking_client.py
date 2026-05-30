#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Viking 记忆库客户端
管理显性记忆、隐性记忆、RPG 数据
"""

import json
import time
import os
import glob
import shutil
import requests
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime


class VikingMemoryClient:
    """火山引擎 Viking 记忆库客户端"""

    DEFAULT_USER_ID = "user_A"

    def __init__(self, config: Dict[str, Any]):
        self.api_key = config.get("api_key", "")
        self.collection_name = config.get("collection_name", "Memory_for_Yuanbao")
        self.endpoint = config.get("endpoint", "https://api-knowledgebase.mlp.cn-beijing.volces.com")
        self.enabled = bool(self.api_key)

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

    def _write_session(self, user_id: str, content: str, conversation_id: str = "default") -> bool:
        """写入会话记忆"""
        if not self.enabled:
            return False

        url = f"{self.endpoint}/api/memory/session/streaming_write"
        data = {
            "collection_name": self.collection_name,
            "project_name": "default",
            "conversation_id": conversation_id,
            "messages": [{
                "role": "user",
                "role_name": "user",
                "role_id": user_id,
                "content": content,
                "time": int(time.time() * 1000)
            }],
            "extract_trigger": {
                "token_count": 1000,
                "wait_timeout": 86400,
                "message_count": 1
            }
        }

        try:
            response = requests.post(url, headers=self.headers, json=data, timeout=5)
            return response.status_code == 200
        except Exception as e:
            print(f"❌ Viking 写入失败: {e}")
            return False

    def search_event(self, query: str, user_id: str = "user001", limit: int = 10) -> List[Dict]:
        """搜索事件记忆"""
        if not self.enabled:
            return []

        url = f"{self.endpoint}/api/memory/event/search"
        data = {
            "collection_name": self.collection_name,
            "project_name": "default",
            "query": query,
            "filter": {
                "user_id": user_id,
                "memory_type": ["event_v1"]
            },
            "limit": limit,
            "time_decay_config": {
                "weight": 0.5,
                "no_decay_period": 1
            }
        }

        try:
            response = requests.post(url, headers=self.headers, json=data, timeout=5)
            if response.status_code == 200:
                result = json.loads(response.content.decode('utf-8'))
                return result.get("data", {}).get("result_list", [])
            return []
        except Exception as e:
            print(f"❌ Viking 事件搜索失败: {e}")
            return []

    def search_profile(self, query: str, user_id: str = "user001", limit: int = 10) -> List[Dict]:
        """搜索画像记忆"""
        if not self.enabled:
            return []

        url = f"{self.endpoint}/api/memory/profile/search"
        data = {
            "collection_name": self.collection_name,
            "project_name": "default",
            "query": query,
            "filter": {
                "user_id": user_id,
                "memory_type": ["profile_v1"]
            },
            "limit": limit
        }

        try:
            response = requests.post(url, headers=self.headers, json=data, timeout=5)
            if response.status_code == 200:
                result = json.loads(response.content.decode('utf-8'))
                return result.get("data", {}).get("result_list", [])
            return []
        except Exception as e:
            print(f"❌ Viking 画像搜索失败: {e}")
            return []

    def save_rpg_status(self, user_id: str, rpg_data: Dict[str, Any]) -> bool:
        """保存 RPG 状态"""
        if not self.enabled:
            return False

        url = f"{self.endpoint}/api/memory/session/streaming_write"
        data = {
            "collection_name": self.collection_name,
            "project_name": "default",
            "conversation_id": f"rpg_{user_id}",
            "messages": [{
                "role": "system",
                "role_name": "system",
                "role_id": "system",
                "content": json.dumps(rpg_data, ensure_ascii=False),
                "time": int(time.time() * 1000)
            }],
            "extract_trigger": {
                "token_count": 100,
                "wait_timeout": 86400,
                "message_count": 1
            }
        }

        try:
            response = requests.post(url, headers=self.headers, json=data, timeout=5)
            return response.status_code == 200
        except Exception as e:
            print(f"❌ Viking RPG 保存失败: {e}")
            return False

    def get_rpg_status(self, user_id: str) -> Optional[Dict[str, Any]]:
        """获取 RPG 状态"""
        results = self.search_profile(f"RPG状态_{user_id}", user_id, limit=1)
        if results:
            try:
                content = results[0].get("memory_info", {}).get("user_profile", "")
                return json.loads(content)
            except:
                pass
        return None

    def save_explicit_word(self, user_id: str, word: str, category: str = "general") -> bool:
        """保存显性词汇（用户直接教导的）"""
        return self._write_session(user_id, f"[显性词汇] {word} (类别: {category})", f"explicit_{user_id}")

    def save_implicit_text(self, user_id: str, text: str) -> bool:
        """保存隐性文本（旁听的内容）"""
        return self._write_session(user_id, f"[隐性旁听] {text}", f"implicit_{user_id}")

    def get_explicit_words(self, user_id: str, limit: int = 20) -> List[str]:
        """获取显性词汇列表"""
        results = self.search_event("显性词汇", user_id, limit)
        words = []
        for item in results:
            content = item.get("memory_info", {}).get("original_messages", "")
            if "[显性词汇]" in content:
                word = content.split("[显性词汇]")[1].split("(类别")[0].strip()
                words.append(word)
        return words[:limit]

    def get_recent_memories(self, user_id: str, limit: int = 10) -> List[str]:
        """获取最近记忆"""
        results = self.search_event("", user_id, limit)
        memories = []
        for item in results:
            content = item.get("memory_info", {}).get("original_messages", "")
            if content:
                memories.append(content)
        return memories[:limit]


class XPSystem:
    """经验值系统（支持存档切换，参考 t/system.py 的实现）"""

    BRANCH_PET_INTIMACY = "branch_pet_intimacy"
    BRANCH_HUMAN_COGNITION = "branch_human_cognition"

    TOOL_VOCAL_MOTHERESE = "tool_vocal_motherese"
    TOOL_EXPLICIT_TEACHING = "tool_explicit_teaching"
    TOOL_AMBIENT_EAVESDROPPING = "tool_ambient_eavesdropping"

    DEFAULT_CONFIG = {
        "system_class": "Yuanbao_Acoustic_Agent",
        "speaking_xp": 0,
        "growth_branches": {
            "branch_pet_intimacy": {
                "branch_level": 1,
                "current_xp": 0,
                "level_up_thresholds": [100, 300, 800],
                "unlocked_nodes": ["non_verbal_humming"]
            },
            "branch_human_cognition": {
                "branch_level": 1,
                "current_xp": 0,
                "level_up_thresholds": [150, 400, 1000],
                "unlocked_nodes": ["explicit_echo"]
            }
        },
        "interaction_tools_matrix": {
            "tool_vocal_motherese": {
                "target_branch_allocation": {
                    "branch_pet_intimacy": 0.8,
                    "branch_human_cognition": 0.2
                }
            },
            "tool_explicit_teaching": {
                "target_branch_allocation": {
                    "branch_pet_intimacy": 0.1,
                    "branch_human_cognition": 0.9
                }
            },
            "tool_ambient_eavesdropping": {
                "target_branch_allocation": {
                    "branch_pet_intimacy": 0.3,
                    "branch_human_cognition": 0.7
                }
            }
        }
    }

    def __init__(self, config: Dict[str, Any], viking_client: Optional[VikingMemoryClient] = None, saves_dir: str = None):
        self.viking = viking_client
        self.user_id = "user_A"
        self.saves_dir = saves_dir
        self.config_path = "rpg_matrix_config.json" if not saves_dir else os.path.join(saves_dir, "..", "rpg_matrix_config.json")
        self.config = self._load_or_create_config(config)

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return self.DEFAULT_CONFIG.copy()

    def _load_or_create_config(self, initial_config: Dict[str, Any] = None) -> Dict[str, Any]:
        """加载或创建配置文件"""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    print(f"📂 从 {self.config_path} 加载配置")
                    return config
            except Exception as e:
                print(f"⚠️ 加载配置失败: {e}")

        config = initial_config if initial_config else self._get_default_config()
        self._save_config(config)
        return config

    def _save_config(self, config: Dict[str, Any] = None):
        """保存配置文件"""
        if config is None:
            config = self.config
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"❌ 保存配置失败: {e}")

    @staticmethod
    def list_save_files(saves_dir: str) -> List[Tuple[str, int]]:
        """列出所有存档文件（返回名称和speaking_xp）"""
        save_files = []
        pattern = os.path.join(saves_dir, "rpg_matrix_config_*.json")
        for file_path in glob.glob(pattern):
            filename = os.path.basename(file_path)
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    speaking_xp = data.get('speaking_xp', 0)
                    save_files.append((filename, speaking_xp))
            except:
                save_files.append((filename, 0))
        save_files.sort(key=lambda x: x[1])
        return save_files

    @staticmethod
    def select_save_file(saves_dir: str) -> str:
        """让用户选择存档文件"""
        save_files = XPSystem.list_save_files(saves_dir)

        if not save_files:
            print("⚠️ 没有找到存档文件")
            return None

        print("\n" + "=" * 50)
        print("📂 可用的存档文件:")
        print("=" * 50)

        for idx, (filename, speaking_xp) in enumerate(save_files):
            stage_desc = XPSystem._get_stage_description(speaking_xp)
            print(f"  {idx + 1}. {filename}")
            print(f"     说话XP: {speaking_xp} - {stage_desc}")
            print()

        print(f"  0. 继续使用当前存档")
        print("=" * 50)

        while True:
            try:
                choice = input("请选择存档 (0-{}): ".format(len(save_files)))
                choice_num = int(choice)
                if 0 <= choice_num <= len(save_files):
                    break
            except ValueError:
                pass
            print("无效选择，请重新输入")

        if choice_num == 0:
            return None
        return save_files[choice_num - 1][0]

    @staticmethod
    def _get_stage_description(speaking_xp: int) -> str:
        """根据 speaking_xp 获取阶段描述"""
        if speaking_xp < 50:
            return "非语义拟声期 (完全不会说话)"
        elif speaking_xp < 100:
            return "开始学说话 (偶尔蹦词)"
        elif speaking_xp < 200:
            return "鹦鹉学舌期 (能模仿短句)"
        elif speaking_xp < 400:
            return "语言学语期 (能说完整句子)"
        else:
            return "全能表达期 (流畅对话)"

    def load_save(self, save_filename: str) -> bool:
        """加载指定存档"""
        if not self.saves_dir:
            print("⚠️ 未设置存档目录")
            return False

        save_path = os.path.join(self.saves_dir, save_filename)
        if not os.path.exists(save_path):
            print(f"❌ 存档文件不存在: {save_path}")
            return False

        try:
            with open(save_path, 'r', encoding='utf-8') as f:
                new_config = json.load(f)

            backup_path = self.config_path + ".backup"
            if os.path.exists(self.config_path):
                shutil.copy(self.config_path, backup_path)
                print(f"📁 已备份当前存档到 {backup_path}")

            shutil.copy(save_path, self.config_path)
            self.config = new_config
            print(f"✅ 成功加载存档: {save_filename}")
            return True
        except Exception as e:
            print(f"❌ 加载存档失败: {e}")
            return False

    def get_speaking_xp(self) -> int:
        """获取说话XP"""
        return self.config.get('speaking_xp', 0)

    def set_speaking_xp(self, speaking_xp: int):
        """设置说话XP"""
        self.config['speaking_xp'] = speaking_xp
        self._save_config()

    def add_speaking_xp(self, xp_amount: int):
        """增加说话XP"""
        self.config['speaking_xp'] = self.get_speaking_xp() + xp_amount
        self._save_config()

    def get_speaking_level(self) -> int:
        """获取说话等级 (0-4)"""
        speaking_xp = self.get_speaking_xp()
        if speaking_xp < 50:
            return 0
        elif speaking_xp < 100:
            return 1
        elif speaking_xp < 200:
            return 2
        elif speaking_xp < 400:
            return 3
        else:
            return 4

    def get_speaking_probability(self) -> float:
        """获取说话概率（基于 speaking_xp）"""
        speaking_xp = self.get_speaking_xp()
        if speaking_xp < 50:
            return 0.0
        elif speaking_xp < 100:
            return 0.3
        elif speaking_xp < 200:
            return 0.6
        elif speaking_xp < 400:
            return 0.8
        else:
            return 0.95

    def get_branch_xp(self, branch_name: str) -> int:
        """获取分支当前XP"""
        return self.config.get("growth_branches", {}).get(branch_name, {}).get("current_xp", 0)

    def get_branch_level(self, branch_name: str) -> int:
        """获取分支等级"""
        return self.config.get("growth_branches", {}).get(branch_name, {}).get("branch_level", 1)

    def get_total_xp(self) -> int:
        """获取总经验值"""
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

    def allocate_xp(self, tool_type: str, text: str) -> Dict[str, int]:
        """分配经验值"""
        text_length = len(text)
        base_xp = 5 + min(text_length // 5, 10)

        weights = {
            self.BRANCH_PET_INTIMACY: 0.3,
            self.BRANCH_HUMAN_COGNITION: 0.7
        }

        pet_xp = int(base_xp * weights.get(self.BRANCH_PET_INTIMACY, 0.5))
        cog_xp = int(base_xp * weights.get(self.BRANCH_HUMAN_COGNITION, 0.5))

        if pet_xp == 0 and base_xp > 0:
            pet_xp = 1
        if cog_xp == 0 and base_xp > 0:
            cog_xp = 1

        pet_branch = self.config.setdefault("growth_branches", {}).setdefault(self.BRANCH_PET_INTIMACY, {"current_xp": 0, "branch_level": 1})
        cog_branch = self.config.setdefault("growth_branches", {}).setdefault(self.BRANCH_HUMAN_COGNITION, {"current_xp": 0, "branch_level": 1})

        pet_branch["current_xp"] = pet_branch.get("current_xp", 0) + pet_xp
        cog_branch["current_xp"] = cog_branch.get("current_xp", 0) + cog_xp

        self._check_level_up()
        self._save_config()
        self._save_to_cloud()

        return {
            self.BRANCH_PET_INTIMACY: pet_xp,
            self.BRANCH_HUMAN_COGNITION: cog_xp,
            "base_xp": base_xp
        }

    def _check_level_up(self):
        """检查等级提升"""
        for branch_name in [self.BRANCH_PET_INTIMACY, self.BRANCH_HUMAN_COGNITION]:
            branch = self.config.setdefault("growth_branches", {}).setdefault(branch_name, {})
            current_level = branch.get("branch_level", 1)
            current_xp = branch.get("current_xp", 0)
            thresholds = branch.get("level_up_thresholds", [100, 300, 800])

            for idx, threshold in enumerate(thresholds):
                target_level = idx + 1
                if current_level <= target_level and current_xp >= threshold:
                    branch["branch_level"] = target_level + 1
                    print(f"🎉 {self.get_branch_name(branch_name)} 升级到 Lv.{target_level + 1}!")

    def get_status(self) -> Dict[str, Any]:
        """获取当前状态"""
        stage, stage_name = self.get_global_stage()
        speaking_xp = self.get_speaking_xp()
        speaking_level = self.get_speaking_level()

        pet_branch = self.config.get("growth_branches", {}).get(self.BRANCH_PET_INTIMACY, {})
        cog_branch = self.config.get("growth_branches", {}).get(self.BRANCH_HUMAN_COGNITION, {})

        return {
            "stage": stage,
            "stage_name": stage_name,
            "total_xp": self.get_total_xp(),
            "speaking_xp": speaking_xp,
            "speaking_level": speaking_level,
            "speaking_probability": self.get_speaking_probability(),
            "branches": {
                self.BRANCH_PET_INTIMACY: {
                    "name": self.get_branch_name(self.BRANCH_PET_INTIMACY),
                    "level": pet_branch.get("branch_level", 1),
                    "current_xp": pet_branch.get("current_xp", 0),
                    "next_threshold": pet_branch.get("level_up_thresholds", [100, 300, 800])[pet_branch.get("branch_level", 1) - 1] if pet_branch.get("branch_level", 1) <= 3 else float('inf')
                },
                self.BRANCH_HUMAN_COGNITION: {
                    "name": self.get_branch_name(self.BRANCH_HUMAN_COGNITION),
                    "level": cog_branch.get("branch_level", 1),
                    "current_xp": cog_branch.get("current_xp", 0),
                    "next_threshold": cog_branch.get("level_up_thresholds", [150, 400, 1000])[cog_branch.get("branch_level", 1) - 1] if cog_branch.get("branch_level", 1) <= 3 else float('inf')
                }
            }
        }

    def _save_to_cloud(self):
        """保存到云端"""
        if self.viking:
            rpg_data = {
                "type": "rpg_status",
                "user_id": self.user_id,
                "total_xp": self.get_total_xp(),
                "speaking_xp": self.get_speaking_xp(),
                "stage": self.get_global_stage()[0],
                "stage_name": self.get_global_stage()[1],
                "config": self.config
            }
            self.viking.save_rpg_status(self.user_id, rpg_data)

    def load_from_cloud(self) -> bool:
        """从云端加载"""
        if not self.viking:
            return False

        data = self.viking.get_rpg_status(self.user_id)
        if data and "config" in data:
            self.config = data["config"]
            self._save_config()
            return True
        return False
