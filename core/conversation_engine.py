# -*- coding: utf-8 -*-
"""
对话引擎抽象接口

engine_v2 的成长大脑（GrowthBrain）只依赖这个接口与底层音频/对话能力交互。
无论是轮询式实现（TurnBasedEngine）还是火山 RTC 实现（RTCVoiceEngine），
都必须实现这个接口，从而保证成长逻辑与传输层解耦。
"""

from abc import ABC, abstractmethod
from typing import Callable, Dict, Any, Optional


class ConversationEngine(ABC):
    """
    对话引擎抽象基类。

    生命周期：
        engine = TurnBasedEngine(config)
        engine.start(system_prompt="...", voice_params={...})
        engine.on_user_text(callback)
        # 用户输入到达后，引擎通过 callback 通知成长大脑
        # 成长大脑决定回复后调用 engine.send_text(reply)
        engine.stop()
    """

    def __init__(self, config: Any):
        """
        Args:
            config: engine_v2.config_loader.Config 对象
        """
        self.config = config
        self._user_text_callback: Optional[Callable[[str], None]] = None
        self._started = False

    @abstractmethod
    def start(self, system_prompt: str, voice_params: Optional[Dict[str, Any]] = None) -> None:
        """
        启动对话引擎。

        Args:
            system_prompt: 注入给 LLM 的系统提示。
            voice_params: 音色/语速等参数，例如 {"emotion_bias": 0.5, "stage": 1}。
        """
        pass

    @abstractmethod
    def stop(self) -> None:
        """停止对话引擎，释放资源。"""
        pass

    @abstractmethod
    def send_text(self, text: str) -> str:
        """
        让引擎说出一段话。

        Args:
            text: 要回复的文本

        Returns:
            实际说出的文本（可能被截断或改写）
        """
        pass

    @abstractmethod
    def set_voice(self, emotion_bias: float = 0.5, stage: int = 1) -> None:
        """
        根据成长状态调整音色/语速/情感。

        Args:
            emotion_bias: 0.0=认知主导，1.0=情感主导
            stage: 当前成长阶段
        """
        pass

    def on_user_text(self, callback: Callable[[str], None]) -> None:
        """
        注册用户文本到达时的回调。
        不同实现触发回调的时机不同：
        - TurnBasedEngine：每次语音识别或文本输入后触发。
        - RTCVoiceEngine：通过 RTC 字幕流（subv）实时触发。
        """
        self._user_text_callback = callback

    def _notify_user_text(self, text: str) -> None:
        """内部方法，用于通知成长大脑用户说了什么。"""
        if self._user_text_callback:
            try:
                self._user_text_callback(text)
            except Exception as e:
                print(f"[ConversationEngine] 用户文本回调异常: {e}")

    def is_started(self) -> bool:
        return self._started
