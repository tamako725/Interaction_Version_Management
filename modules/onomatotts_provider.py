# -*- coding: utf-8 -*-
"""
Onomatotts TTS Provider（Phase 5.2 + LLM 情绪检测升级）

实现 TTSProviderBase：
1. 优先播放本地离线资产（低延迟）
2. 用 onomatotts 的 generate_carrier() 做 LLM 情绪检测（包含离线 fallback）
3. 未命中则降级到 edge_tts（不阻塞对话）
"""

import os
import sys
import asyncio
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, List

from modules.tts_provider import TTSProviderBase
from modules.onomatotts_asset_store import OnomatottsAssetStore

# 尝试导入 fallback provider
try:
    from modules.tts_provider import EdgeTTSProvider
    EDGE_TTS_PROVIDER_CLASS = EdgeTTSProvider
except ImportError:
    EDGE_TTS_PROVIDER_CLASS = None

# onomatotts 路径
ONOMATOTTS_ROOT = Path("/home/ubuntu/codes/onomatotts")
if str(ONOMATOTTS_ROOT) not in sys.path:
    sys.path.insert(0, str(ONOMATOTTS_ROOT))

# onomatotts 内部组件（用于情绪检测 + 实时合成）
_emotion_map = None
_generate_carrier = None
_llm_key_injected = False


def _inject_llm_key(config: Any) -> None:
    """把 config 里的 llm.api_key 注入环境变量，供 onomatotts LLMClient 自动发现。"""
    global _llm_key_injected
    if _llm_key_injected:
        return
    key = config.get("llm.api_key", "")
    if key:
        os.environ["DASHSCOPE_API_KEY"] = key
        os.environ["LLM_API_KEY"] = key
        print(f"[OnomatottsProvider] LLM API Key 已注入 (provider=qwen)")
    _llm_key_injected = True


def _get_onomatotts_components(config: Any):
    """延迟加载 onomatotts 组件，按需初始化。"""
    global _emotion_map, _generate_carrier
    _inject_llm_key(config)
    if _emotion_map is None:
        from voice_skill.emotion_map import EmotionMap
        _emotion_map = EmotionMap()
    if _generate_carrier is None:
        from voice_skill.llm_carrier import generate_carrier
        _generate_carrier = generate_carrier
    return _emotion_map, _generate_carrier


class OnomatottsProvider(TTSProviderBase):
    """
    Onomatotts TTS Provider：
    - 优先从本地离线资产播放（低延迟）
    - 用 onomatotts LLM generate_carrier() 检测情绪（包含离线 fallback）
    - 未命中时降级到 edge_tts
    """

    def __init__(self, config: Any):
        self._config = config
        self._sample_rate = int(config.get("tts.sample_rate", 24000))

        # 资产库
        asset_dirs_raw = config.get("tts.onomatotts.asset_dirs", [])
        asset_dirs = []
        for d in asset_dirs_raw:
            p = Path(d) if isinstance(d, str) else d
            if not p.is_absolute():
                root = config.get("tts.onomatotts.repo_path", "/home/ubuntu/codes/onomatotts")
                p = Path(root) / d
            asset_dirs.append(p)

        self._asset_store: Optional[OnomatottsAssetStore] = None
        if asset_dirs:
            try:
                self._asset_store = OnomatottsAssetStore(asset_dirs)
                if self._asset_store.count() > 0:
                    print(f"[OnomatottsProvider] 离线资产已加载: {self._asset_store.count()} 条, {len(self._asset_store.list_emotions())} 种情绪")
                else:
                    print("[OnomatottsProvider] 离线资产目录为空，降级到 edge_tts")
                    self._asset_store = None
            except Exception as e:
                print(f"[OnomatottsProvider] 离线资产加载失败: {e}，降级到 edge_tts")
                self._asset_store = None

        # Fallback provider
        self._fallback_provider: Optional[TTSProviderBase] = None
        if EDGE_TTS_PROVIDER_CLASS:
            try:
                self._fallback_provider = EDGE_TTS_PROVIDER_CLASS(config)
                if not self._fallback_provider.is_available():
                    self._fallback_provider = None
            except Exception:
                self._fallback_provider = None

    def is_available(self) -> bool:
        """资产库或 fallback 可用即可"""
        return self._asset_store is not None or self._fallback_provider is not None

    async def synthesize(self, text: str, voice_params: Dict[str, Any]) -> Tuple[bytes, int]:
        """
        合成音频。
        流程：generate_carrier(情绪检测) → 按 stage 混合 carrier/语义 → 离线资产命中 → 实时合成 → edge_tts 兜底
        """
        # 1. 用 onomatotts generate_carrier() 检测情绪
        #    当 voice_params 提供 forced_emotion 时，传给 onomatotts，让 LLM 不再判断情绪、只生成 carrier
        emotion_map, generate_carrier_fn = _get_onomatotts_components(self._config)
        known_emotions = emotion_map.known_emotions()
        forced_emotion = voice_params.get("forced_emotion")
        decision = generate_carrier_fn(
            text,
            known_emotions,
            forced_emotion=forced_emotion,
        )
        emotion = decision.get("emotion", "Calmness")
        variant = int(decision.get("variant", 0))
        carrier = decision.get("carrier", "")
        source = decision.get("source", "unknown")

        # 1.5 TTSRealizer 注入（Phase 5 P2/P5）：AffectCore 是情感 SSOT。
        # onomatotts 已支持 forced_emotion 时会按该情绪生成；这里保留防御性覆盖，
        # 防止旧版 onomatotts 或未命中 forced_emotion 时情绪不一致。
        if forced_emotion:
            if emotion.lower() != forced_emotion.lower():
                print(f"[OnomatottsProvider] AffectCore 强制覆盖: {emotion} → {forced_emotion} (TTSRealizer 注入)")
                emotion = forced_emotion
        elif candidate_emotions:
            # 兼容旧路径：仅提供 candidate_emotions 时，按原候选集逻辑兜底
            candidate_set = {e.lower() for e in candidate_emotions}
            if emotion.lower() not in candidate_set and candidate_emotions:
                override_emotion = candidate_emotions[0]
                print(f"[OnomatottsProvider] candidate 覆盖: {emotion} → {override_emotion} (TTSRealizer 注入)")
                emotion = override_emotion

        # 2. 根据成长阶段决定朗读文本：stage 1 纯 carrier，stage 2+ 调用 LLM 把拟声词按语义逻辑穿插进原句
        # 用户要求最高只到 stage 2，XP 系统的 stage 3+ 在 TTS 层也按 stage 2 处理
        stage = min(int(voice_params.get("stage", 1)), 2)
        if stage <= 1:
            tts_text = carrier if carrier else text
        else:
            tts_text = await self._blend_carrier_with_llm(text, carrier, emotion, stage)

        print(f"[OnomatottsProvider] stage={stage} 情绪检测: {emotion} (v{variant}) source={source} tts_text={tts_text!r}")

        # 3. 尝试离线资产（用检测到的 emotion + variant）
        # --llm-only 时跳过，直接走实时合成
        asset_path = None
        if not voice_params.get("_llm_only", False):
            asset_path = self._find_asset_from_emotion(emotion, variant)
        if asset_path and asset_path.exists():
            audio_bytes = asset_path.read_bytes()
            print(f"[OnomatottsProvider] 离线资产命中: {asset_path.name}")
            return audio_bytes, self._sample_rate

        # 4. 实时合成（调用 onomatotts Synthesizer → Doubao TTS）
        try:
            audio_bytes, meta = await self._synthesize_realtime(emotion, tts_text, variant)
            print(f"[OnomatottsProvider] 实时合成: emotion={emotion}, tts_text={tts_text!r}")
            return audio_bytes, self._sample_rate
        except Exception as e:
            print(f"[OnomatottsProvider] 实时合成失败: {e}，降级到 edge_tts")

        # 5. 降级到 edge_tts（用混合后的 tts_text）
        if self._fallback_provider:
            print(f"[OnomatottsProvider] 降级到 edge_tts")
            return await self._fallback_provider.synthesize(tts_text, voice_params)

        # 6. 完全没有可用 provider
        raise RuntimeError("OnomatottsProvider: 离线资产不可用，实时合成失败，edge_tts fallback 也不可用")

    def _find_asset_from_emotion(self, emotion: str, variant: int = 0) -> Optional[Path]:
        """根据检测到的情绪和变体直接查离线资产。"""
        if not self._asset_store:
            return None
        # 优先用指定 variant，再尝试其他 variant
        for v in [variant, 0, 1, 2]:
            path = self._asset_store.get(emotion, v)
            if path:
                return path
        return None

    async def _blend_carrier_with_llm(
        self, text: str, carrier: str, emotion: str, stage: int
    ) -> str:
        """第三次 LLM 调用：把 carrier 拟声词按语义逻辑穿插进 text，输出完整句子。"""
        api_key = self._config.get("llm.api_key")
        model = self._config.get("llm.model", "qwen-turbo")
        if not api_key:
            return text

        try:
            import dashscope
            prompt = f"""你是一个婴儿语气词融合专家。

任务：把拟声词/情绪片段自然穿插进原始句子中，输出一个适合 TTS 朗读的完整口语句子。

原始语义句子：{text}
可用拟声词片段：{carrier}
检测到的情绪：{emotion}
成长阶段：{stage}

严格要求：
1. 必须保留原始句子的主谓宾和完整语义逻辑
2. 只能使用原始句子和拟声片段中已有的词，禁止生造成分（如"暖抱"）
3. 不要重复原始句子中已经出现的拟声词或语气词
4. 拟声词数量控制在 1 处左右，作为情绪点缀（前缀、中缀或后缀均可）
5. 输出要自然、完整，像婴儿学说话时带一点语气词
6. 直接输出融合后的句子，不要解释，不要加引号

示例：
原始：妈妈爱圆宝要亲亲！
拟声：呀~啵啵~
融合后：呀，妈妈爱圆宝要亲亲啵啵！

融合后的句子："""

            response = dashscope.Generation.call(
                api_key=api_key,
                model=model,
                prompt=prompt,
                temperature=0.3,
                max_tokens=100,
            )
            result = response.output.text.strip()
            result = result.strip('"').strip("").strip("")
            if result:
                return result
        except Exception as e:
            print(f"[OnomatottsProvider] carrier 融合失败: {e}，fallback 到原始语义")

        return text

    def list_available_emotions(self) -> List[str]:
        """返回已索引的情绪列表"""
        if not self._asset_store:
            return []
        return self._asset_store.list_emotions()

    async def _synthesize_realtime(
        self, emotion: str, carrier: str, variant: int
    ) -> Tuple[bytes, int]:
        """用 onomatotts Synthesizer 实时合成音频（走 Doubao TTS API）。"""
        from dotenv import load_dotenv
        from voice_skill.config import Config, SynthesisConfig, OutputConfig, PipelineConfig
        from voice_skill.synthesizer import Synthesizer
        from voice_skill.emotion_map import EmotionMap

        # 加载 onomatotts 的 .env（包含 DOUBAO_API_KEY）
        load_dotenv(ONOMATOTTS_ROOT / ".env", override=False)

        # Doubao TTS API Key（优先读 .env 环境变量）
        api_key = os.environ.get("DOUBAO_API_KEY") or os.environ.get("DOUBAO_ACCESS_KEY")
        backend = "http" if api_key else "mock"
        if backend == "mock":
            print("[OnomatottsProvider] Doubao API Key 未配置，使用 mock 后端")

        cfg = Config(
            synthesis=SynthesisConfig(
                speaker=self._config.get("tts.onomatotts.speaker", "zh_female_vv_uranus_bigtts"),
                resource_id="seed-tts-2.0",
                sample_rate=self._sample_rate,
            ),
            emotions={},
            output=OutputConfig(),
            pipeline=PipelineConfig(default_backend=backend),
        )
        emotion_map = EmotionMap()
        synth = Synthesizer(cfg, emotion_map, backend=backend)

        # carrier 为空时用 emotion_map 默认 carrier
        tts_text = carrier if carrier else emotion_map.tokens(emotion)[variant]
        audio, meta = synth.synthesize(emotion=emotion, text=tts_text, variant=variant)
        return audio, self._sample_rate
