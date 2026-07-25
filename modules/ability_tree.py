# -*- coding: utf-8 -*-
"""
能力树（15 节点）

参考设计文档中的 15 个发展节点，根据成长阶段和分支等级解锁。

节点列表：
1. non_verbal_humming       非语义哼鸣
2. emotional_mirroring      情绪镜像
3. gaze_following           目光跟随
4. social_smile             社交微笑
5. protodeclarative_pointing 陈述性指物
6. explicit_echo            显性仿说
7. joint_attention          共同注意
8. first_words              首批词汇
9. symbolic_play            象征性游戏
10. telegraphic_speech      电报句
11. question_asking         主动提问
12. recursive_language      递归语言
13. narrative_telling       叙事表达
14. theory_of_mind          心理理论
15. metaphor_abstraction    隐喻抽象
"""

from typing import Dict, Any, List


class AbilityTree:
    """能力树：管理节点的解锁条件与状态。"""

    NODES = [
        {"id": "non_verbal_humming", "name": "非语义哼鸣", "stage": 1,
         "requirements": {"affection": 1, "expression": 1}},
        {"id": "emotional_mirroring", "name": "情绪镜像", "stage": 1,
         "requirements": {"affection": 2}},
        {"id": "social_smile", "name": "社交微笑", "stage": 1,
         "requirements": {"affection": 2, "expression": 1}},
        {"id": "gaze_following", "name": "目光跟随", "stage": 1,
         "requirements": {"comprehension": 2}},
        {"id": "melodic_listening", "name": "音乐感知", "stage": 1,
         "requirements": {"affection": 1}},
        {"id": "explicit_echo", "name": "显性仿说", "stage": 2,
         "requirements": {"comprehension": 2, "expression": 2}},
        {"id": "first_words", "name": "首批词汇", "stage": 2,
         "requirements": {"comprehension": 2, "memory": 2}},
        {"id": "joint_attention", "name": "共同注意", "stage": 2,
         "requirements": {"affection": 2, "comprehension": 3}},
        {"id": "protodeclarative_pointing", "name": "陈述性指物", "stage": 2,
         "requirements": {"expression": 3}},
        {"id": "humming_response", "name": "哼唱回应", "stage": 2,
         "requirements": {"affection": 2, "expression": 2}},
        {"id": "symbolic_play", "name": "象征性游戏", "stage": 3,
         "requirements": {"comprehension": 3, "memory": 3}},
        {"id": "telegraphic_speech", "name": "电报句", "stage": 3,
         "requirements": {"expression": 3, "memory": 3}},
        {"id": "question_asking", "name": "主动提问", "stage": 3,
         "requirements": {"comprehension": 4}},
        {"id": "recursive_language", "name": "递归语言", "stage": 3,
         "requirements": {"comprehension": 4, "expression": 4}},
        {"id": "narrative_telling", "name": "叙事表达", "stage": 3,
         "requirements": {"expression": 4, "memory": 4}},
        {"id": "song_echoing", "name": "拟声跟唱", "stage": 3,
         "requirements": {"expression": 3, "affection": 2}},
        {"id": "theory_of_mind", "name": "心理理论", "stage": 3,
         "requirements": {"affection": 4, "comprehension": 4}},
        {"id": "metaphor_abstraction", "name": "隐喻抽象", "stage": 3,
         "requirements": {"comprehension": 5, "memory": 5}},
        {"id": "lyric_composition", "name": "拟声创编", "stage": 3,
         "requirements": {"expression": 4, "memory": 3}},
    ]

    def __init__(self, xp_system):
        self.xp_system = xp_system
        self.unlocked = set()
        self._check_unlocks()

    def _check_unlocks(self) -> List[Dict[str, Any]]:
        """检查并解锁满足条件的节点，返回新解锁节点列表。"""
        status = self.xp_system.get_status()
        stage = status["stage"]
        branches = status["branches"]

        newly_unlocked = []
        for node in self.NODES:
            if node["id"] in self.unlocked:
                continue
            if stage < node["stage"]:
                continue
            meets = all(
                branches.get(branch, {}).get("level", 1) >= level
                for branch, level in node["requirements"].items()
            )
            if meets:
                self.unlocked.add(node["id"])
                newly_unlocked.append(node)

        return newly_unlocked

    def update(self) -> List[Dict[str, Any]]:
        """XP 变化后调用，检查新解锁节点。"""
        return self._check_unlocks()

    def reset(self) -> None:
        """重置能力树解锁状态。"""
        self.unlocked = set()
        self._check_unlocks()

    def is_unlocked(self, node_id: str) -> bool:
        return node_id in self.unlocked

    def get_unlocked_nodes(self) -> List[str]:
        return list(self.unlocked)

    def get_status(self) -> Dict[str, Any]:
        return {
            "total": len(self.NODES),
            "unlocked_count": len(self.unlocked),
            "unlocked": self.get_unlocked_nodes(),
        }
