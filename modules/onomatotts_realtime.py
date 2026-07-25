# -*- coding: utf-8 -*-
"""
Onomatotts 实时合成兜底（Phase 5.3）

当离线资产未命中时，通过 onomatotts 的 generate_carrier + Synthesizer 实时生成拟声词。
"""

import sys
import asyncio
import tempfile
import os
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, List

# 把 onomatotts 仓库加入 path（条件导入）
ONOMATOTTS_REPO_PATH = "/home/ubuntu/codes/onomatotts"


def _try_import_onomatotts():
    """尝试导入 onomatotts 模块，失败时返回 None"""
    try:
        if ONOMATOTTS_REPO_PATH not in sys.path:
            sys.path.insert(0, ONOMATOTTS_REPO_PATH)
        from voice_skill.config import load_config
        from voice_skill.emotion_map import EmotionMap
        from voice_skill.synthesizer import Synthesizer
        from voice_skill.llm_carrier import generate_carrier
        return load_config, EmotionMap, Synthesizer, generate_carrier
    except Exception as e:
        print(f"[OnomatottsRealtimeSynthesizer] 导入 onomatotts 失败: {e}")
        return None


# 延迟导入
_load_config, _EmotionMap, _Synthesizer, _generate_carrier = _try_import_onomatotts()


class OnomatottsRealtimeSynthesizer:
    """
    onomatotts 实时合成器。

    链路：用户文本 → generate_carrier(上下文→情绪/carrier) → Synthesizer.synthesize() → 音频
    """

    def __init__(self, config: Any, backend: str = "http"):
        """
        Args:
            config: engine_v2 配置对象
            backend: "http"（调用豆包 API）或 "mock"（测试用）
        """
        self._config = config
        self._backend = backend

        self._synthesizer: Optional[Any] = None
        self._emotion_map: Optional[Any] = None

        if _load_config is None:
            print("[OnomatottsRealtimeSynthesizer] onomatotts 模块不可用")
            return

        try:
            onomatotts_config_path = config.get(
                "onomatotts.realtime.config_path",
                os.path.join(ONOMATOTTS_REPO_PATH, "config.yaml")
            )
            onomatotts_cfg = _load_config(onomatotts_config_path)
            self._emotion_map = _EmotionMap(onomatotts_cfg.emotions)
            self._synthesizer = _Synthesizer(
                config=onomatotts_cfg,
                emotion_map=self._emotion_map,
                backend=backend,
            )
            print(f"[OnomatottsRealtimeSynthesizer] 实时合成器就绪 (backend={backend})")
        except Exception as e:
            print(f"[OnomatottsRealtimeSynthesizer] 初始化失败: {e}")

    def is_available(self) -> bool:
        return self._synthesizer is not None

    async def synthesize_from_context(
        self,
        context: str,
        emotion_bias: float = 0.5,
        stage: int = 1,
    ) -> Tuple[bytes, Dict[str, Any]]:
        """
        根据上下文实时合成拟声词音频。

        Args:
            context: 用户输入文本或对话上下文
            emotion_bias: 情感倾向（0-1）
            stage: 成长阶段

        Returns:
            (audio_bytes, meta_dict)
        """
        if not self.is_available():
            raise RuntimeError("OnomatottsRealtimeSynthesizer 不可用")

        # 1. 情绪路由：上下文 → (emotion, variant, carrier)
        emotion, variant, carrier = self._route_emotion(context, emotion_bias, stage)

        # 2. 合成音频
        audio_bytes, meta = self._synthesizer.synthesize(
            emotion=emotion,
            text=carrier,
            variant=variant,
        )

        meta["emotion"] = emotion
        meta["carrier"] = carrier
        meta["variant"] = variant
        return audio_bytes, meta

    def _route_emotion(
        self,
        context: str,
        emotion_bias: float,
        stage: int,
    ) -> Tuple[str, int, str]:
        """情绪路由：LLM 优先，失败时关键词启发式"""
        if _generate_carrier is not None:
            try:
                result = _generate_carrier(
                    context=context,
                    known_emotions=self._emotion_map.known_emotions if self._emotion_map else [],
                )
                return (
                    result.get("emotion", "Calmness"),
                    int(result.get("variant", 0)),
                    result.get("carrier", ""),
                )
            except Exception as e:
                print(f"[OnomatottsRealtimeSynthesizer] LLM 路由失败: {e}，使用启发式")

        # 启发式兜底
        return self._heuristic_fallback(context, emotion_bias, stage)

    def _heuristic_fallback(
        self,
        context: str,
        emotion_bias: float,
        stage: int,
    ) -> Tuple[str, int, str]:
        """关键词启发式情绪分类"""
        # 简单的关键词映射
        keyword_map = [
            (["哈哈", "笑", "开心", "高兴"], "Amusement", 0),
            (["哭", "难过", "伤心"], "Sadness", 0),
            (["怕", "害怕", "惊"], "Fear", 0),
            (["啊", "呀", "哦", "哇"], "Excitement", 0),
            (["嗯", "安静"], "Calmness", 0),
            (["咦", "什么", "为什么"], "Curiosity", 0),
            (["妈妈", "抱", "亲"], "Adoration", 0),
            (["不要", "不行", "不对"], "Disappointment", 0),
        ]

        for keywords, emotion, variant in keyword_map:
            if any(kw in context for kw in keywords):
                if self._emotion_map:
                    carrier = self._emotion_map.carrier(emotion)
                    return emotion, variant, carrier or ""
                return emotion, variant, ""

        # 默认
        default = "Calmness" if emotion_bias < 0.5 else "Contentment"
        if self._emotion_map:
            carrier = self._emotion_map.carrier(default)
            return default, 0, carrier or ""
        return default, 0, ""

    async def synthesize(
        self,
        emotion: str,
        carrier: str,
        variant: int = 0,
    ) -> Tuple[bytes, Dict[str, Any]]:
        """直接用指定情绪和 carrier 合成"""
        if not self.is_available():
            raise RuntimeError("OnomatottsRealtimeSynthesizer 不可用")

        audio_bytes, meta = self._synthesizer.synthesize(
            emotion=emotion,
            text=carrier,
            variant=variant,
        )
        meta["emotion"] = emotion
        meta["carrier"] = carrier
        meta["variant"] = variant
        return audio_bytes, meta
