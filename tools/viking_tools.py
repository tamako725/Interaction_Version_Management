#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
火山引擎 LLM Tool Calling 接口
将 t 的 system 功能封装成 tool 给 LLM 调用
"""

import json
import time
import os
import requests
from typing import Dict, Any, List, Optional
from datetime import datetime


class VikingTools:
    """Viking 记忆库 Tool Calling 接口"""

    def __init__(self, config: Dict[str, Any]):
        self.api_key = config.get("api_key", "")
        self.collection_name = config.get("collection_name", "Memory_for_Yuanbao")
        self.endpoint = config.get("endpoint", "https://api-knowledgebase.mlp.cn-beijing.volces.com")
        self.enabled = bool(self.api_key)

        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        self.user_id = "user_A"

    def tool_save_explicit_word(self, word: str, category: str = "general") -> Dict[str, Any]:
        """
        保存显性词汇到记忆库
        LLM 调用：tool_save_explicit_word(word="黄河", category="古诗词")
        """
        if not self.enabled:
            return {"success": False, "error": "Viking API 未启用"}

        url = f"{self.endpoint}/api/memory/session/streaming_write"
        data = {
            "collection_name": self.collection_name,
            "project_name": "default",
            "conversation_id": f"explicit_{self.user_id}",
            "messages": [{
                "role": "user",
                "role_name": "user",
                "role_id": self.user_id,
                "content": f"[显性词汇] {word} (类别: {category})",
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
            if response.status_code == 200:
                return {"success": True, "message": f"显性词汇已保存: {word}"}
            return {"success": False, "error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def tool_save_implicit_text(self, text: str) -> Dict[str, Any]:
        """
        保存隐性旁听内容到记忆库
        LLM 调用：tool_save_implicit_text(text="今天天气真好")
        """
        if not self.enabled:
            return {"success": False, "error": "Viking API 未启用"}

        url = f"{self.endpoint}/api/memory/session/streaming_write"
        data = {
            "collection_name": self.collection_name,
            "project_name": "default",
            "conversation_id": f"implicit_{self.user_id}",
            "messages": [{
                "role": "user",
                "role_name": "user",
                "role_id": self.user_id,
                "content": f"[隐性旁听] {text}",
                "time": int(time.time() * 1000)
            }],
            "extract_trigger": {
                "token_count": 500,
                "wait_timeout": 86400,
                "message_count": 1
            }
        }

        try:
            response = requests.post(url, headers=self.headers, json=data, timeout=5)
            if response.status_code == 200:
                return {"success": True, "message": f"隐性旁听已保存"}
            return {"success": False, "error": f"HTTP {response.status_code}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def tool_get_recent_memories(self, limit: int = 10) -> List[str]:
        """
        获取最近的记忆内容
        LLM 调用：tool_get_recent_memories(limit=10)
        """
        if not self.enabled:
            return []

        results = self._search_event("", limit=limit)
        memories = []
        for item in results:
            content = item.get("memory_info", {}).get("original_messages", "")
            if content:
                memories.append(content)
        return memories[:limit]

    def tool_get_high_frequency_words(self, top_k: int = 5) -> List[str]:
        """
        获取高频共现词汇
        LLM 调用：tool_get_high_frequency_words(top_k=5)
        """
        if not self.enabled:
            return []

        memories = self.tool_get_recent_memories(limit=50)

        word_freq = {}
        for memory in memories:
            if "[显性词汇]" in memory:
                word = memory.split("[显性词汇]")[1].split("(类别")[0].strip()
                word_freq[word] = word_freq.get(word, 0) + 3
            elif "[隐性旁听]" in memory:
                text = memory.split("[隐性旁听]")[1].strip()
                words = self._simple_tokenize(text)
                for w in words:
                    if len(w) >= 2:
                        word_freq[w] = word_freq.get(w, 0) + 1

        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        return [w[0] for w in sorted_words[:top_k]]

    def _simple_tokenize(self, text: str) -> List[str]:
        """简单分词"""
        COMMON_BIGRAMS = {
            "圆宝", "宝贝", "宝宝", "今天", "明天", "公园", "爸爸", "妈妈",
            "哥哥", "姐姐", "吃饭", "睡觉", "喜欢", "快乐", "开心", "巧克力",
            "风筝", "游泳", "玩耍", "故事", "电视", "上学", "漂亮", "什么"
        }

        words = []
        i = 0
        text_len = len(text)

        while i < text_len:
            char = text[i]
            if '\u4e00' <= char <= '\u9fff':
                matched = False
                if i + 1 < text_len:
                    bigram = text[i:i+2]
                    if bigram in COMMON_BIGRAMS:
                        words.append(bigram)
                        i += 2
                        matched = True
                if not matched:
                    words.append(char)
                    i += 1
            else:
                i += 1

        return words

    def _search_event(self, query: str, limit: int = 10) -> List[Dict]:
        """搜索事件记忆"""
        url = f"{self.endpoint}/api/memory/event/search"
        data = {
            "collection_name": self.collection_name,
            "project_name": "default",
            "query": query,
            "filter": {
                "user_id": self.user_id,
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

    def tool_get_rpg_status(self) -> Dict[str, Any]:
        """
        获取当前 RPG 状态
        LLM 调用：tool_get_rpg_status()
        """
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "rpg_matrix_config.json")

        try:
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)

                speaking_xp = config.get("speaking_xp", 0)
                branches = config.get("growth_branches", {})
                total_xp = (
                    branches.get("branch_pet_intimacy", {}).get("current_xp", 0) +
                    branches.get("branch_human_cognition", {}).get("current_xp", 0)
                )

                return {
                    "success": True,
                    "speaking_xp": speaking_xp,
                    "total_xp": total_xp,
                    "branches": {
                        "branch_pet_intimacy": {
                            "level": branches.get("branch_pet_intimacy", {}).get("branch_level", 1),
                            "xp": branches.get("branch_pet_intimacy", {}).get("current_xp", 0)
                        },
                        "branch_human_cognition": {
                            "level": branches.get("branch_human_cognition", {}).get("branch_level", 1),
                            "xp": branches.get("branch_human_cognition", {}).get("current_xp", 0)
                        }
                    }
                }
        except Exception as e:
            print(f"❌ 读取 RPG 状态失败: {e}")

        return {
            "success": False,
            "speaking_xp": 0,
            "total_xp": 0,
            "branches": {
                "branch_pet_intimacy": {"level": 1, "xp": 0},
                "branch_human_cognition": {"level": 1, "xp": 0}
            }
        }

    def tool_allocate_xp(self, tool_type: str, base_xp: int = 10) -> Dict[str, Any]:
        """
        分配经验值到指定分支
        LLM 调用：tool_allocate_xp(tool_type="tool_explicit_teaching", base_xp=10)

        tool_type 可选值：
        - tool_vocal_motherese（音调拟态流）：80%情感 / 20%认知
        - tool_explicit_teaching（显性教学流）：10%情感 / 90%认知
        - tool_ambient_eavesdropping（隐性旁听流）：30%情感 / 70%认知
        """
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "rpg_matrix_config.json")

        ALLOCATION = {
            "tool_vocal_motherese": {"branch_pet_intimacy": 0.8, "branch_human_cognition": 0.2},
            "tool_explicit_teaching": {"branch_pet_intimacy": 0.1, "branch_human_cognition": 0.9},
            "tool_ambient_eavesdropping": {"branch_pet_intimacy": 0.3, "branch_human_cognition": 0.7}
        }

        weights = ALLOCATION.get(tool_type, ALLOCATION["tool_ambient_eavesdropping"])

        pet_xp = int(base_xp * weights.get("branch_pet_intimacy", 0.3))
        cog_xp = int(base_xp * weights.get("branch_human_cognition", 0.7))

        if pet_xp == 0 and base_xp > 0:
            pet_xp = 1
        if cog_xp == 0 and base_xp > 0:
            cog_xp = 1

        try:
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
            else:
                config = self._default_config()

            branches = config.setdefault("growth_branches", {})
            pet_branch = branches.setdefault("branch_pet_intimacy", {"branch_level": 1, "current_xp": 0})
            cog_branch = branches.setdefault("branch_human_cognition", {"branch_level": 1, "current_xp": 0})

            pet_branch["current_xp"] = pet_branch.get("current_xp", 0) + pet_xp
            cog_branch["current_xp"] = cog_branch.get("current_xp", 0) + cog_xp

            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)

            return {
                "success": True,
                "message": f"XP 分配完成：情感 +{pet_xp}，认知 +{cog_xp}",
                "pet_xp_added": pet_xp,
                "cog_xp_added": cog_xp
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _default_config(self) -> Dict[str, Any]:
        return {
            "system_class": "Yuanbao_Acoustic_Agent",
            "speaking_xp": 0,
            "growth_branches": {
                "branch_pet_intimacy": {
                    "branch_level": 1,
                    "current_xp": 0,
                    "level_up_thresholds": [100, 300, 800]
                },
                "branch_human_cognition": {
                    "branch_level": 1,
                    "current_xp": 0,
                    "level_up_thresholds": [150, 400, 1000]
                }
            }
        }


TOOLS_DEFINITION = [
    {
        "name": "tool_save_explicit_word",
        "description": "保存显性词汇到记忆库。用户直接教导的词汇应该用这个保存。",
        "parameters": {
            "type": "object",
            "properties": {
                "word": {
                    "type": "string",
                    "description": "要保存的词汇"
                },
                "category": {
                    "type": "string",
                    "description": "词汇类别，如 '古诗词'、'日常'、'称呼' 等",
                    "default": "general"
                }
            },
            "required": ["word"]
        }
    },
    {
        "name": "tool_save_implicit_text",
        "description": "保存隐性旁听内容到记忆库。用户日常对话中听到的内容应该用这个保存。",
        "parameters": {
            "type": "object",
            "properties": {
                "text": {
                    "type": "string",
                    "description": "要保存的旁听内容"
                }
            },
            "required": ["text"]
        }
    },
    {
        "name": "tool_get_recent_memories",
        "description": "获取最近的记忆内容列表。",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "返回的记忆数量上限",
                    "default": 10
                }
            }
        }
    },
    {
        "name": "tool_get_high_frequency_words",
        "description": "获取高频共现词汇。用于生成涌现句子。",
        "parameters": {
            "type": "object",
            "properties": {
                "top_k": {
                    "type": "integer",
                    "description": "返回的词汇数量",
                    "default": 5
                }
            }
        }
    },
    {
        "name": "tool_get_rpg_status",
        "description": "获取当前 RPG 状态，包括阶段、经验值、分支等级等。"
    },
    {
        "name": "tool_allocate_xp",
        "description": "分配经验值到情感或认知分支。根据交互类型决定分配比例。",
        "parameters": {
            "type": "object",
            "properties": {
                "tool_type": {
                    "type": "string",
                    "enum": ["tool_vocal_motherese", "tool_explicit_teaching", "tool_ambient_eavesdropping"],
                    "description": "交互类型：tool_vocal_motherese(音调逗弄)、tool_explicit_teaching(显性教学)、tool_ambient_eavesdropping(隐性旁听)"
                },
                "base_xp": {
                    "type": "integer",
                    "description": "基础经验值数量",
                    "default": 10
                }
            },
            "required": ["tool_type"]
        }
    }
]


def get_tools_instance(config: Dict[str, Any]) -> VikingTools:
    """获取 VikingTools 实例"""
    return VikingTools(config)
