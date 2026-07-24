# -*- coding: utf-8 -*-
"""
多维经验值系统 v3

四维属性：
- affection    亲密度
- comprehension 理解力
- expression   表达力
- memory       记忆力

参考设计文档：
- docs/2026-07-23-design-game-like-xp-system-v2.md
- docs/2026-07-23-design-xp-monthly-calibration.md
"""

import json
import os
from typing import Dict, Any, Tuple, List


class XPSystem:
    """四维经验值系统。"""

    BRANCH_AFFECTION = "affection"
    BRANCH_COMPREHENSION = "comprehension"
    BRANCH_EXPRESSION = "expression"
    BRANCH_MEMORY = "memory"

    def __init__(self, config: Dict[str, Any], save_path: str = "save_configs/xp_state.json", xp_multiplier: float = 1.0):
        self.config = config
        self.save_path = save_path
        self.xp_multiplier = xp_multiplier
        self.state = self._load_state()
        self._ensure_state()

    def _default_state(self) -> Dict[str, Any]:
        growth = self.config.get("growth", {})
        branches = growth.get("branches", {})
        return {
            "stage": 1,
            "stage_name": "非语义拟声期",
            "total_xp": 0,
            "branches": {
                name: {
                    "name": info.get("name", name),
                    "level": 1,
                    "current_xp": 0,
                    "next_threshold": info.get("thresholds", [0, 0, 0])[0] if info.get("thresholds") else None,
                    "thresholds": info.get("thresholds", []),
                }
                for name, info in branches.items()
            },
            "unlocked_nodes": [],
        }

    def _load_state(self) -> Dict[str, Any]:
        if os.path.exists(self.save_path):
            try:
                with open(self.save_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                print(f"[XPSystem] 加载状态失败: {e}，使用默认状态")
        return self._default_state()

    def _save_state(self):
        os.makedirs(os.path.dirname(self.save_path), exist_ok=True)
        with open(self.save_path, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)

    def _ensure_state(self):
        """确保状态结构与当前配置一致。"""
        growth = self.config.get("growth", {})
        branches_cfg = growth.get("branches", {})
        branches_state = self.state.setdefault("branches", {})

        for name, info in branches_cfg.items():
            if name not in branches_state:
                branches_state[name] = {
                    "name": info.get("name", name),
                    "level": 1,
                    "current_xp": 0,
                    "thresholds": info.get("thresholds", []),
                    "next_threshold": info.get("thresholds", [None, None, None])[0] if info.get("thresholds") else None,
                }

    def calculate_base_xp(self, text_length: int, interaction_duration: float = 1.0) -> int:
        """计算基础 XP，应用 multiplier。"""
        word_bonus = min(text_length // 5, 10)
        time_bonus = min(int(interaction_duration), 5)
        base = 5 + word_bonus + time_bonus
        return int(base * self.xp_multiplier)

    def allocate_xp(self, tool_type: str, text: str, duration: float = 1.0) -> Dict[str, Any]:
        """根据工具类型分配 XP。"""
        growth = self.config.get("growth", {})
        tools = growth.get("tools", {})

        base_xp = self.calculate_base_xp(len(text), duration)

        if tool_type in tools:
            weights = tools[tool_type].get("allocation", {})
        else:
            weights = {self.BRANCH_AFFECTION: 0.25, self.BRANCH_COMPREHENSION: 0.25,
                       self.BRANCH_EXPRESSION: 0.25, self.BRANCH_MEMORY: 0.25}

        # 分配并确保每个分支至少 1 XP（如果 base_xp > 0）
        allocation = {}
        for branch in [self.BRANCH_AFFECTION, self.BRANCH_COMPREHENSION,
                       self.BRANCH_EXPRESSION, self.BRANCH_MEMORY]:
            xp = int(base_xp * weights.get(branch, 0.0))
            allocation[branch] = max(1, xp) if base_xp > 0 else 0

        # 修正四舍五入导致的总额差异
        total_allocated = sum(allocation.values())
        if base_xp > 0 and total_allocated != base_xp:
            diff = base_xp - total_allocated
            # 把差额加到权重最大的分支
            primary_branch = max(weights, key=weights.get) if weights else self.BRANCH_AFFECTION
            allocation[primary_branch] += diff

        # 更新状态
        level_ups = []
        for branch, xp in allocation.items():
            if branch in self.state["branches"]:
                self.state["branches"][branch]["current_xp"] += xp
                new_level = self._check_level_up(branch)
                if new_level:
                    level_ups.append((branch, new_level))

        self.state["total_xp"] = sum(
            b["current_xp"] for b in self.state["branches"].values()
        )
        self.state["stage"], self.state["stage_name"] = self._get_stage()
        self._save_state()

        return {
            "base_xp": base_xp,
            "allocation": allocation,
            "level_ups": level_ups,
        }

    def _check_level_up(self, branch: str) -> int:
        """检查某分支是否升级，返回新等级或 0。"""
        branch_state = self.state["branches"][branch]
        current_level = branch_state["level"]
        current_xp = branch_state["current_xp"]
        thresholds = branch_state.get("thresholds", [])

        new_level = current_level
        for idx, threshold in enumerate(thresholds):
            target_level = idx + 2  # 阈值对应升级到 Lv.2, Lv.3...
            if current_level < target_level and current_xp >= threshold:
                new_level = target_level

        if new_level != current_level:
            branch_state["level"] = new_level
            branch_state["next_threshold"] = (
                thresholds[new_level - 1] if new_level - 1 < len(thresholds) else None
            )
            return new_level
        return 0

    def _get_stage(self) -> Tuple[int, str]:
        """根据总 XP 计算阶段。"""
        growth = self.config.get("growth", {})
        thresholds = growth.get("stage_thresholds", [1000, 3200])
        total = self.state["total_xp"]

        if total < thresholds[0]:
            return 1, "非语义拟声期"
        elif total < thresholds[1]:
            return 2, "语言学语期"
        else:
            return 3, "全能表达期"

    def get_status(self) -> Dict[str, Any]:
        """获取当前成长状态摘要。"""
        status = {
            "stage": self.state["stage"],
            "stage_name": self.state["stage_name"],
            "total_xp": self.state["total_xp"],
            "branches": {},
        }
        for name, branch in self.state["branches"].items():
            status["branches"][name] = {
                "name": branch["name"],
                "level": branch["level"],
                "current_xp": branch["current_xp"],
                "next_threshold": branch.get("next_threshold"),
            }
        return status

    def get_branch_level(self, branch: str) -> int:
        return self.state["branches"].get(branch, {}).get("level", 1)

    def get_total_xp(self) -> int:
        return self.state["total_xp"]

    def get_stage(self) -> Tuple[int, str]:
        return self.state["stage"], self.state["stage_name"]

    def reset(self):
        """重置成长进度。"""
        self.state = self._default_state()
        self._save_state()
        print("[XPSystem] 成长进度已重置")
