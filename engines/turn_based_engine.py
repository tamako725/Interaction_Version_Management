# -*- coding: utf-8 -*-
"""
轮询式对话引擎（Phase 0 实现）

链路：文本输入 -> DashScope/Qwen LLM -> edge-tts -> pydub 解码 -> sounddevice 播放

特点：
- 不依赖 RTC，适合快速验证成长大脑逻辑。
- 文本输入优先，避免 ASR 在验收时引入不确定性。
- 实现了 ConversationEngine 抽象接口，后续可被 RTCVoiceEngine 替换。
"""

import os
import sys
import tempfile
import asyncio
import threading
import time
from typing import Dict, Any, List, Optional, Callable
import numpy as np

# 尽量让缺少可选依赖时不至于完全无法导入
try:
    import dashscope
    DASHSCOPE_AVAILABLE = True
except ImportError:
    DASHSCOPE_AVAILABLE = False

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False

try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False

try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False

# 把 engine_v2 父目录加入路径，确保能导入 core
_current_dir = os.path.dirname(os.path.abspath(__file__))
_engine_v2_dir = os.path.dirname(_current_dir)
if _engine_v2_dir not in sys.path:
    sys.path.insert(0, _engine_v2_dir)

from core.conversation_engine import ConversationEngine
from modules.voice_input import create_voice_input, VoiceInputBase
from modules.audio_player import play_audio_bytes, play_numpy_audio, check_output_device
from modules.voice_effect import baby_voice_effect
from modules.xp_system import XPSystem
from modules.modality_parser import ModalityParser
from modules.ability_tree import AbilityTree
from modules.emotion_system import EmotionSystem  # noqa: F401  保留兼容层引用
from modules.affect_bridge import AffectBridge
from modules.memory_matrix import MemoryMatrix
from modules.ability_behavior import AbilityBehaviorEngine
from modules.tts_provider import create_tts_provider, TTSProviderBase
from modules.singing_engine import SingingEngine
from modules.singing_capability import SingingCapability


class TurnBasedEngine(ConversationEngine):
    """
    轮询式对话引擎。

    Phase 0 目标：给定一段文本，调用 LLM 生成回复，并用 TTS 播放。
    Phase 1 扩展：支持语音输入（ASR）替代文本输入。
    """

    def __init__(
        self,
        config: Any,
        voice_input_provider: str = "google",
        fast_growth: bool = False,
        enable_emergence: bool = False,
        llm_only: bool = False,
    ):
        super().__init__(config)
        self.system_prompt: str = ""
        self.voice_params: Dict[str, Any] = {}
        self.history: list = []
        self._sample_rate = int(self.config.get("tts.sample_rate", 24000))

        # TTS Provider（Phase 5.0 抽象层）
        try:
            self._tts_provider: TTSProviderBase = create_tts_provider(config)
            print(f"[TurnBasedEngine] TTS Provider: {type(self._tts_provider).__name__}")
        except Exception as e:
            print(f"[TurnBasedEngine] TTS Provider 创建失败: {e}，将无法发声")
            self._tts_provider = None
        self._llm_model = self.config.get("llm.model", "qwen-plus")
        self._llm_api_key = self.config.get("llm.api_key")
        self._llm_temperature = float(self.config.get("llm.temperature", 0.7))
        self._llm_max_tokens = int(self.config.get("llm.max_tokens", 1024))
        self._voice_input: VoiceInputBase = create_voice_input(voice_input_provider)
        self._llm_only = llm_only
        self._fast_growth = fast_growth
        self._enable_emergence = enable_emergence

        # 成长性模块
        xp_multiplier = 50.0 if fast_growth else 1.0
        self.xp_system = XPSystem(config, xp_multiplier=xp_multiplier)
        self.modality_parser = ModalityParser(config)
        self.ability_tree = AbilityTree(self.xp_system)
        self.emotion_system = AffectBridge(self.xp_system, config=config)  # AffectBridge 暴露旧 EmotionSystem API
        # Phase 5 P3 #15：等级变化触发 AffectBridge reconcile（必须在 emotion_system 创建后注册）
        self.xp_system.set_level_change_callback(
            lambda branch, level: self.emotion_system.on_level_change(branch, level)
        )

        # Realizer：订阅 AffectCore，把状态映射到 voice_effect（TTS 音色）
        from modules.voice_effect_realizer import VoiceEffectRealizer
        self.voice_effect_realizer = VoiceEffectRealizer(self.emotion_system.affect_core)

        # Realizer：订阅 AffectCore，把状态映射到 onomatotts 候选/强制情绪
        from modules.tts_realizer import TTSRealizer
        self.tts_realizer = TTSRealizer(self.emotion_system.affect_core)

        self.ability_behavior = AbilityBehaviorEngine(
            self.ability_tree, self.modality_parser,
            affect_core=self.emotion_system.affect_core  # Phase 5 P3 #12
        )

        # 唱歌模块（Phase 6）
        self.singing_capability = SingingCapability(self.ability_tree)
        self.singing_engine = SingingEngine(config, self.singing_capability)

        # 记忆模块
        self.memory_matrix = MemoryMatrix(config, self.xp_system, ability_tree=self.ability_tree)
        self._working_turns = int(self.config.get("memory.working_turns", 12))

        # 涌现调度器线程状态
        self._emergence_thread: Optional[threading.Thread] = None
        self._emergence_stop_event = threading.Event()
        self._responding_event = threading.Event()
        self._emergence_idle_threshold = float(
            self.config.get(
                "memory.fast_idle_threshold" if fast_growth else "memory.idle_threshold",
                10 if fast_growth else 60,
            )
        )
        self._emergence_min_interval = float(
            self.config.get(
                "memory.fast_emergence_min_interval" if fast_growth else "memory.emergence_min_interval",
                30 if fast_growth else 120,
            )
        )
        self._last_emergence_text: Optional[str] = None
        self._last_emergence_time: float = 0.0
        # 文本模式下打字容易被打断，给涌现更长的空闲阈值
        self._text_mode_emergence_multiplier = float(
            self.config.get("memory.text_mode_emergence_multiplier", 3.0)
        )
        self._text_mode = False

        if fast_growth:
            print("[TurnBasedEngine] 快速体验模式已开启（XP x50）")
        if enable_emergence:
            print(f"[TurnBasedEngine] 自发性涌现调度器已启用（空闲 {self._emergence_idle_threshold:.0f}s，最小间隔 {self._emergence_min_interval:.0f}s）")

        if not DASHSCOPE_AVAILABLE:
            print("[TurnBasedEngine] 警告：未安装 dashscope，LLM 将不可用")
        if not EDGE_TTS_AVAILABLE:
            print("[TurnBasedEngine] 警告：未安装 edge-tts，TTS 将不可用")
        if not PYDUB_AVAILABLE:
            print("[TurnBasedEngine] 警告：未安装 pydub，音频解码将不可用")
        if not self._voice_input.is_available():
            print(f"[TurnBasedEngine] 警告：语音输入 provider '{voice_input_provider}' 不可用，将回退到文本输入")

    def start(self, system_prompt: str, voice_params: Optional[Dict[str, Any]] = None) -> None:
        self.system_prompt = system_prompt
        self.voice_params = voice_params or {"emotion_bias": 0.5, "stage": 1}
        self.history = []
        self._started = True
        self.memory_matrix.load_session()
        if self._enable_emergence:
            self._emergence_stop_event.clear()
            self._emergence_thread = threading.Thread(target=self._emergence_loop, daemon=True)
            self._emergence_thread.start()
        print("[TurnBasedEngine] 已启动")

    def stop(self) -> None:
        self._started = False
        if self._enable_emergence and self._emergence_thread:
            self._emergence_stop_event.set()
            self._emergence_thread.join(timeout=2.0)
        if hasattr(self, "voice_effect_realizer"):
            self.voice_effect_realizer.shutdown()
        if hasattr(self, "tts_realizer"):
            self.tts_realizer.shutdown()
        try:
            if SOUNDDEVICE_AVAILABLE:
                sd.stop()
        except Exception as e:
            print(f"[TurnBasedEngine] 停止播放异常: {e}")
        self.memory_matrix.save_session()
        print("[TurnBasedEngine] 已停止")

    def set_voice(self, emotion_bias: float = 0.5, stage: int = 1) -> None:
        self.voice_params = {
            "emotion_bias": emotion_bias,
            "stage": stage
        }
        print(f"[TurnBasedEngine] 音色参数更新: emotion_bias={emotion_bias:.2f}, stage={stage}")

    @staticmethod
    def clean_for_speech(text: str) -> str:
        """
        清理 LLM 输出，只保留适合朗读的口语内容。
        - 移除括号及其中内容
        - 移除 emoji、颜文字、markdown 标记
        - 移除多余空白和特殊符号
        """
        import re

        # 移除 markdown 标记
        text = re.sub(r'[#*_~`\[\]]', '', text)

        # 移除波浪号、全角波浪号、连续装饰线
        text = re.sub(r'[~～]+', '', text)

        # 移除中文省略号和英文省略号（避免字…字…字的碎片化朗读）
        text = re.sub(r'…+', '', text)
        text = re.sub(r'\.{2,}', '', text)

        # 移除括号及其内容（包括中文括号、英文括号、花括号、尖括号）
        text = re.sub(r'[（(].*?[）)]', '', text)
        text = re.sub(r'[\{\}〈〉《》]', '', text)

        # 移除 emoji（仅常见表情/符号，避免误删中文字符）
        emoji_pattern = re.compile(
            "["
            "\U0001F600-\U0001F64F"  # 表情符号
            "\U0001F300-\U0001F5FF"  # 符号和象形文字
            "\U0001F680-\U0001F6FF"  # 交通和地图符号
            "\U0001F1E0-\U0001F1FF"  # 国旗
            "\U0001F926-\U0001F937"  # 手势
            "\U00002702-\U000027B0"  # Dingbats
            "\U0001F900-\U0001F9FF"  # 补充符号
            "♀♂☀⭕⏏⏩⌚〰️"
            "]+", flags=re.UNICODE
        )
        text = emoji_pattern.sub('', text)

        # 移除常见颜文字（连续符号 + 括号组合）
        text = re.sub(r'[\^\'\"\-=\.]+[\(\)\[\]\{\}<>]+[\^\'\"\-=\.]*', '', text)

        # 移除零宽字符
        text = re.sub(r'[​-‏️]', '', text)

        # 移除多余空白
        text = re.sub(r'\s+', ' ', text).strip()

        # 如果清理后为空，返回占位符
        if not text:
            return "嗯？"

        return text

    # Phase 5 P3 #14：轻量关键词情绪分类
    _USER_EMOTION_KEYWORDS = {
        # 积极
        "开心": ("Joy", 0.85),
        "高兴": ("Joy", 0.85),
        "快乐": ("Joy", 0.85),
        "哈哈": ("Amusement", 0.9),
        "笑": ("Amusement", 0.8),
        "爱你": ("Adoration", 0.85),
        "喜欢": ("Adoration", 0.8),
        "抱": ("Adoration", 0.8),
        "亲": ("Adoration", 0.8),
        # 消极
        "难过": ("Sadness", 0.85),
        "伤心": ("Sadness", 0.85),
        "哭": ("Sadness", 0.85),
        "生气": ("Anger", 0.8),
        "气": ("Anger", 0.75),
        "不要": ("Disappointment", 0.7),
        "不行": ("Disappointment", 0.7),
        "怕": ("Fear", 0.8),
        "害怕": ("Fear", 0.85),
        "累": ("Tiredness", 0.8),
        # 中性
        "看": ("Curiosity", 0.7),
        "咦": ("Curprise", 0.7),
        "什么": ("Curiosity", 0.65),
        "为什么": ("Confusion", 0.7),
        "怎么": ("Confusion", 0.65),
    }

    def _classify_user_emotion(self, user_text: str) -> None:
        """根据用户输入的关键词，触发 AffectCore.set_emotion。

        轻量实现：不调用 LLM，只用关键词表匹配（覆盖大部分常见场景）。
        intensity 默认 0.7-0.9（用户明确表达情绪时强度高）。
        """
        if not user_text:
            return
        if self.emotion_system is None or self.emotion_system.affect_core is None:
            return
        # 优先匹配长词（避免"开心"被"气"覆盖）
        for keyword in sorted(self._USER_EMOTION_KEYWORDS.keys(), key=len, reverse=True):
            if keyword in user_text:
                anchor, intensity = self._USER_EMOTION_KEYWORDS[keyword]
                try:
                    self.emotion_system.affect_core.set_emotion(anchor, intensity=intensity)
                except Exception as e:
                    print(f"[TurnBasedEngine] classify emotion failed: {e}")
                return  # 只取第一个匹配

    def _call_llm(self, user_text: str, system_prompt: str = None) -> str:
        """调用 DashScope/Qwen 生成回复。"""
        if not DASHSCOPE_AVAILABLE or not self._llm_api_key:
            return "（LLM 未配置，无法回复）"

        prompt = system_prompt if system_prompt else self.system_prompt

        messages = []
        if prompt:
            messages.append({"role": "system", "content": prompt})
        messages.extend(self.history)
        messages.append({"role": "user", "content": user_text})

        try:
            response = dashscope.Generation.call(
                api_key=self._llm_api_key,
                model=self._llm_model,
                messages=messages,
                result_format="message",
                temperature=self._llm_temperature,
                max_tokens=self._llm_max_tokens,
            )
            content = response["output"]["choices"][0]["message"]["content"]
            return content.strip()
        except Exception as e:
            print(f"[TurnBasedEngine] LLM 调用失败: {e}")
            return "（我暂时没想好怎么说）"

    async def _speak(self, text: str) -> None:
        """通过 TTS Provider 生成音频，应用 baby_voice_effect，并播放。"""
        if self._tts_provider is None or not self._tts_provider.is_available():
            print(f"[TurnBasedEngine] TTS 不可用，文本回复：{text}")
            return

        if not PYDUB_AVAILABLE:
            print(f"[TurnBasedEngine] pydub 不可用，无法解码音频")
            return

        try:
            # 1. 调用 TTS Provider 获取音频字节
            # 合并 AffectCore 情绪参数（TTSRealizer 注入 forced_emotion）
            stage = self.voice_params.get("stage", 1)
            tts_params = self.tts_realizer.get_voice_params(stage=stage, user_text=text)
            merged_voice_params = {
                **self.voice_params,
                **tts_params,
                "_llm_only": self._llm_only,
            }
            audio_bytes, sample_rate = await self._tts_provider.synthesize(text, merged_voice_params)

            # 2. 解码为 numpy 数组
            tmp_path = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
                    tmp_path = tmp.name
                with open(tmp_path, "wb") as f:
                    f.write(audio_bytes)

                audio = AudioSegment.from_file(tmp_path, format="mp3")
                audio = audio.set_frame_rate(sample_rate).set_channels(1)
                audio_np = np.array(audio.get_array_of_samples()).astype(np.int16)
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    os.remove(tmp_path)

            # 3. 应用婴儿音色效果（优先用 Realizer 缓存的 bias，受 AffectCore 状态影响）
            emotion_bias = self.voice_effect_realizer.get_current_bias()
            # 兼容：voice_params 里也可以强制覆盖（测试用）
            if "emotion_bias" in self.voice_params:
                emotion_bias = float(self.voice_params["emotion_bias"])
            audio_np = baby_voice_effect(audio_np, sample_rate, emotion_bias)

            # 4. 播放
            info = play_numpy_audio(
                audio_np,
                sample_rate=sample_rate,
                fallback_dir=tempfile.gettempdir(),
                save_always=False,
            )

            if info["played"]:
                print(f"[TurnBasedEngine] 已播放 ({info['duration_ms']} ms)")
            else:
                saved = info.get("saved_path")
                err = info.get("play_error")
                print(f"[TurnBasedEngine] 播放失败: {err}，已落盘: {saved}")
        except Exception as e:
            print(f"[TurnBasedEngine] TTS 生成失败: {e}")

    def _build_system_prompt(
        self,
        memories: Optional[List[str]] = None,
        user_text: str = "",
        tool_type: str = "",
    ) -> str:
        """根据当前成长状态动态构建 system prompt，可注入召回记忆和能力行为指令。"""
        stage, stage_name = self.xp_system.get_stage()
        emotion_bias = self.emotion_system.calculate_emotion_bias()
        emotion_label = self.emotion_system.get_emotion_bias_label(emotion_bias)
        unlocked = self.ability_tree.get_unlocked_nodes()

        stage_behavior = {
            1: "你处于非语义拟声期，主要用哼鸣、语气词和情绪反应回应，可以说一两个字或叠词。",
            2: "你处于语言学语期，开始模仿单词和短句，回应用 2-5 个字的电报句，例如：妈妈抱、吃饼干。",
            3: "你处于全能表达期，能组织简单句子，回应用 4-10 个字的小短句，例如：妈妈抱圆宝、圆宝玩玩具。",
        }.get(stage, "你正在学习说话。")

        unlocked_text = ", ".join(unlocked) if unlocked else "暂无"

        memory_section = ""
        if memories:
            memory_lines = "\n".join(f"- {m}" for m in memories[:3])
            memory_section = f"""
你记得这些事情（请自然地回应，可以提到它们，但不要逐字重复用户原句，不要一条条列举）：
{memory_lines}
"""

        ability_instructions = self.ability_behavior.get_instructions(user_text, tool_type, stage)
        ability_section = ""
        if ability_instructions:
            ability_lines = "\n".join(f"- {item}" for item in ability_instructions)
            ability_section = f"""
能力行为指令：
{ability_lines}
"""

        prompt = f"""{self.system_prompt}

当前成长状态（请根据此状态调整你的回应风格）：
- 阶段：{stage}（{stage_name}）
- 行为特点：{stage_behavior}
- 情感倾向：{emotion_label}（emotion_bias={emotion_bias:.2f}）
- 已解锁能力：{unlocked_text}{memory_section}{ability_section}

注意：
1. 阶段较低时，回应要更简单、更像婴儿；阶段较高时，可以说更完整的短句。
2. 情感主导时，更撒娇、更软萌；认知主导时，更愿意模仿和学习。
3. 不要只在用户的话里挑词重复，要给出自己的回应。
4. 不要用“…”把每个字隔开，正常说短句即可。
5. 只输出要说的口语内容，不要输出动作、表情或场景描述。
"""
        return prompt

    def _print_growth_status(self) -> None:
        """打印当前成长状态。"""
        status = self.xp_system.get_status()
        emotion_status = self.emotion_system.get_status()
        ability_status = self.ability_tree.get_status()

        print("\n📊 成长状态")
        print(f"   阶段: {status['stage_name']} | 总 XP: {status['total_xp']}")
        print(f"   情感倾向: {emotion_status['label']} ({emotion_status['emotion_bias']:.2f})")
        for name, branch in status["branches"].items():
            next_threshold = branch['next_threshold']
            next_text = f" / 下一级: {next_threshold}" if next_threshold else " / 已满级"
            print(f"   {branch['name']}: Lv.{branch['level']} ({branch['current_xp']} XP{next_text})")
        print(f"   已解锁能力: {ability_status['unlocked_count']}/{ability_status['total']}")
        print()

    def send_text(self, text: str) -> str:
        """
        让引擎说出一段话。
        Phase 0 简化实现：直接 TTS 播放，不走 LLM。
        """
        if not self._started:
            print("[TurnBasedEngine] 引擎未启动，请先调用 start()")
            return ""
        text = self.clean_for_speech(text)
        print(f"[TurnBasedEngine] 播放文本: {text}")
        self.memory_matrix.remember({"role": "assistant", "content": text})
        asyncio.run(self._speak(text))
        return text

    async def respond_to(self, user_text: str) -> str:
        """
        完整对话回合：用户输入 -> 模态解析 -> XP 分配 -> 记忆召回 -> LLM -> 清理 -> TTS -> 记忆写入。
        返回清理后的回复文本。
        """
        if not self._started:
            raise RuntimeError("引擎未启动，请先调用 start()")

        # 标记正在处理用户回合，防止涌现调度器打断
        self._responding_event.set()
        try:
            print(f"[TurnBasedEngine] 用户: {user_text}")

            # 1. 模态解析
            modality = self.modality_parser.parse(user_text)
            tool_type = modality["tool_type"]
            tool_name = self.modality_parser.get_tool_name(tool_type)
            print(f"🏷️ 交互模态: {tool_name} (置信度: {modality['confidence']:.2f})")

            # 1.5 Phase 5 P3 #14：用户输入语义 → 触发 set_emotion（轻量关键词分类）
            self._classify_user_emotion(user_text)

            # 1.6 临时调试：打印 AffectCore 当前状态（让用户在 console 看到情绪变化）
            affect_state = self.emotion_system.affect_core.get_state()
            print(
                f"💗 AffectCore: anchor={affect_state.label} | "
                f"intensity={affect_state.intensity:.2f} | "
                f"VA=({affect_state.va[0]:.2f},{affect_state.va[1]:.2f})"
            )

            # 2. XP 分配
            xp_result = self.xp_system.allocate_xp(tool_type, user_text)
            allocation = xp_result["allocation"]
            print(f"📈 基础 XP: {xp_result['base_xp']}")
            for branch, xp in allocation.items():
                if xp > 0:
                    print(f"   → {branch}: +{xp}")

            # 3. 检查升级和能力树解锁
            for branch, new_level in xp_result["level_ups"]:
                branch_name = self.xp_system.state["branches"][branch]["name"]
                print(f"🎉 {branch_name} 升级到 Lv.{new_level}!")

            newly_unlocked = self.ability_tree.update()
            for node in newly_unlocked:
                print(f"🔓 解锁新能力: {node['name']} ({node['id']})")

            # 4. 更新情绪状态和音色参数
            emotion_bias = self.emotion_system.calculate_emotion_bias()
            stage, _ = self.xp_system.get_stage()
            self.set_voice(emotion_bias=emotion_bias, stage=stage)

            # 5. 记忆召回
            memories = self.memory_matrix.recall(
                user_text,
                context={
                    "stage": stage,
                    "modality": tool_type,
                    "recent_history": self.history[-4:],
                },
            )
            if memories:
                print(f"🧠 召回记忆: {len(memories)} 条")
                for m in memories:
                    print(f"   - {m}")

            # 6. 动态 system prompt + LLM 回复，或唱歌分支
            is_singing = False
            reply = ""
            if tool_type == ModalityParser.TOOL_SINGING_REQUEST:
                # 唱歌请求：走 SingingEngine，同时给一句文字回应
                print("🎵 检测到唱歌请求")
                reply = self._handle_singing_request(user_text)
                is_singing = True
            else:
                dynamic_prompt = self._build_system_prompt(memories, user_text, tool_type)
                reply = self._call_llm(user_text, system_prompt=dynamic_prompt)
                stage, _ = self.xp_system.get_stage()
                reply = self.ability_behavior.apply_nudges(reply, user_text, tool_type, stage=stage)
                reply = self.clean_for_speech(reply)
                print(f"[TurnBasedEngine] 圆宝: {reply}")

            # 7. 记录历史
            self.history.append({"role": "user", "content": user_text})
            self.history.append({"role": "assistant", "content": reply})
            if len(self.history) > self._working_turns * 2:
                self.history = self.history[-self._working_turns * 2:]

            # 8. 写入记忆矩阵
            timestamp = time.time()
            self.memory_matrix.remember({
                "role": "user",
                "content": user_text,
                "modality": tool_type,
                "timestamp": timestamp,
            })
            self.memory_matrix.remember({
                "role": "assistant",
                "content": reply,
                "modality": None,
                "timestamp": timestamp,
            })

            # 9. 播放 + 状态展示
            if not is_singing:
                await self._speak(reply)
            self._print_growth_status()

            return reply
        finally:
            self._responding_event.clear()

    def _handle_singing_request(self, user_text: str) -> str:
        """处理唱歌请求：调用 SingingEngine 生成并播放音频，返回文字回应。"""
        # 区分"跟我唱"和"唱首歌"
        if self._is_follow_singing_request(user_text):
            return self._handle_follow_singing_request(user_text)

        try:
            audio_np, sr = self.singing_engine.sing(user_text, self.voice_params)
            if audio_np is not None and len(audio_np) > 0:
                info = play_numpy_audio(
                    audio_np,
                    sample_rate=sr,
                    fallback_dir=tempfile.gettempdir(),
                    save_always=False,
                )
                if info["played"]:
                    print(f"[TurnBasedEngine] 已播放歌声 ({info['duration_ms']} ms)")
                else:
                    print(f"[TurnBasedEngine] 歌声播放失败: {info.get('play_error')}，已落盘: {info.get('saved_path')}")
            else:
                print("[TurnBasedEngine] 唱歌引擎未返回音频")
        except Exception as e:
            print(f"[TurnBasedEngine] 唱歌处理异常: {e}")

        # 根据唱歌阶段返回一句文字回应
        singing_stage = self.singing_capability.get_stage()
        replies = {
            0: "圆宝还不会唱歌呢。",
            1: "圆宝听音乐。",
            2: "圆宝哼哼给你听。",
            3: "圆宝跟你唱。",
            4: "圆宝自己编歌啦。",
        }
        return replies.get(singing_stage, "圆宝唱歌给你听。")

    def _is_follow_singing_request(self, user_text: str) -> bool:
        """判断是否是实时跟唱请求。"""
        text = user_text.strip().lower()
        follow_patterns = [
            "跟我唱", "跟着我唱", "一起唱", "圆宝跟我唱", "圆宝跟着我唱",
            "你唱我唱", "我唱你跟", "跟我一起唱",
        ]
        return any(p in text for p in follow_patterns)

    def _handle_follow_singing_request(self, user_text: str) -> str:
        """处理实时跟唱请求：录音并播放圆宝跟唱。"""
        singing_stage = self.singing_capability.get_stage()
        if singing_stage < 3:
            print(f"[TurnBasedEngine] 阶段 {singing_stage} 未解锁跟唱，降级为普通唱歌")
            return self._handle_singing_request("圆宝唱首歌")

        print("🎤 进入跟唱模式：请唱一句，圆宝会在你唱完后跟你唱")
        try:
            audio_np, sr = self.singing_engine.follow(user_text, self.voice_params)
            if audio_np is not None and len(audio_np) > 0:
                # 简化版跟唱返回音频，由这里播放
                info = play_numpy_audio(
                    audio_np,
                    sample_rate=sr,
                    fallback_dir=tempfile.gettempdir(),
                    save_always=False,
                )
                if info["played"]:
                    print(f"[TurnBasedEngine] 已播放跟唱 ({info['duration_ms']} ms)")
                else:
                    print(f"[TurnBasedEngine] 跟唱播放失败: {info.get('play_error')}，已落盘: {info.get('saved_path')}")
            else:
                # 完整实时跟唱在引擎内部已完成播放
                print("[TurnBasedEngine] 实时跟唱处理完成")
        except Exception as e:
            print(f"[TurnBasedEngine] 跟唱处理异常: {e}")
        return "圆宝跟你唱。"

    def _is_valid_emergence(self, text: str) -> bool:
        """
        校验涌现输出是否符合婴儿电报句约束。
        除长度、动词、禁用词外，还要求文本能解析成合理的动作-论元脚本。
        """
        if not text:
            return False
        if len(text) > 8:
            return False
        # 必须包含一个幼儿高频动作动词（含叠词形式）
        from modules.memory_matrix import ACTION_WORDS, _extract_script, _is_plausible_emergence
        if not any(verb in text for verb in ACTION_WORDS):
            return False
        # 不应包含成人连接词/副词
        forbidden = {"因为", "所以", "但是", "虽然", "非常", "觉得", "如果", "然后"}
        if any(w in text for w in forbidden):
            return False
        # 必须能解析成合理的动作-论元脚本
        script = _extract_script(text)
        if not _is_plausible_emergence(text, script):
            return False
        return True

    def _emergence_loop(self) -> None:
        """
        自发性涌现调度器后台线程。
        在空闲超过阈值后，从记忆矩阵生成一句主动发言。
        """
        while not self._emergence_stop_event.is_set():
            # 文本模式下用户打字容易暂停，给更长的空闲阈值
            idle_threshold = (
                self._emergence_idle_threshold * self._text_mode_emergence_multiplier
                if self._text_mode
                else self._emergence_idle_threshold
            )

            if self._emergence_stop_event.wait(idle_threshold):
                break
            if not self._started or self._responding_event.is_set():
                continue

            # 防止涌现过于频繁
            now = time.time()
            if now - self._last_emergence_time < self._emergence_min_interval:
                continue

            try:
                prompt = self.memory_matrix.recall_idle_prompt(previous_text=self._last_emergence_text)
                if not prompt:
                    continue

                print("[TurnBasedEngine] ✨ 涌现触发")
                dynamic_prompt = self._build_system_prompt()
                reply = self._call_llm(prompt, system_prompt=dynamic_prompt)
                if reply:
                    reply = self.clean_for_speech(reply)
                    if not self._is_valid_emergence(reply):
                        fallback = self.memory_matrix.emergence_fallback(previous_text=self._last_emergence_text)
                        if fallback and self._is_valid_emergence(fallback):
                            print(f"[TurnBasedEngine] LLM 涌现不合约束，回退到模板: {fallback}")
                            reply = fallback
                        else:
                            print(f"[TurnBasedEngine] 涌现回退仍不合约束，跳过")
                            continue

                    # 防止连续重复同一句话
                    if reply == self._last_emergence_text:
                        print(f"[TurnBasedEngine] 涌现输出与上次重复，跳过")
                        continue

                    self.send_text(reply)
                    self._last_emergence_text = reply
                    self._last_emergence_time = time.time()
            except Exception as e:
                print(f"[TurnBasedEngine] 涌现调度异常: {e}")

    def listen_once(self, language: str = "zh-CN") -> Optional[str]:
        """
        监听一次语音输入并返回识别文本。
        如果语音输入不可用，自动回退到文本输入。
        """
        if self._voice_input.is_available():
            return self._voice_input.listen_once(language=language)
        else:
            print("[TurnBasedEngine] 语音输入不可用，回退到文本输入")
            try:
                return input("你: ").strip()
            except (EOFError, KeyboardInterrupt):
                return None

    def run_interaction(
        self,
        use_voice: bool = False,
        input_prompt: str = "你: ",
        exit_cmd: str = "退出"
    ) -> None:
        """
        交互循环，支持文本或语音输入。

        Args:
            use_voice: True 使用麦克风语音输入，False 使用键盘文本输入
            input_prompt: 文本输入提示符
            exit_cmd: 退出命令
        """
        mode_text = "语音" if use_voice else "文本"
        self._text_mode = not use_voice
        print("\n" + "=" * 50)
        print(f"圆宝已准备好，{mode_text}输入开始对话")
        if self._enable_emergence and self._text_mode:
            effective_idle = self._emergence_idle_threshold * self._text_mode_emergence_multiplier
            print(f"文本模式下涌现空闲阈值已延长至 {effective_idle:.0f}s")
        print(f"输入 '{exit_cmd}' 结束")
        print("=" * 50 + "\n")

        while True:
            # 获取用户输入
            if use_voice:
                user_text = self.listen_once(language="zh-CN")
            else:
                try:
                    print(input_prompt, end="", flush=True)
                    raw = sys.stdin.readline()
                    if not raw:
                        print("\n[TurnBasedEngine] 检测到输入结束，退出交互")
                        break
                    user_text = raw.strip()
                except (EOFError, KeyboardInterrupt):
                    print("\n[TurnBasedEngine] 退出交互")
                    break
                except UnicodeDecodeError as e:
                    print(f"\n[TurnBasedEngine] 输入编码异常: {e}")
                    continue

            if user_text is None:
                continue
            if not user_text:
                continue
            if user_text == exit_cmd:
                print("[TurnBasedEngine] 再见！")
                break

            # 通知成长大脑（Phase 1 暂时只打印）
            self._notify_user_text(user_text)

            # LLM 回复
            asyncio.run(self.respond_to(user_text))
