#!/usr/bin/env python3
"""
phrase_segmenter.py

把歌声检测器输出的标签流（silence/speech/singing）转换成乐句事件。

状态机：
- IDLE：等待歌声
- SINGING：正在唱歌，累积音频
- PHRASE_END：一句唱完了，可以触发后续处理

参数：
- min_phrase_seconds: 最小乐句长度，低于此长度丢弃
- pause_threshold: 歌声停止多久算断句
- start_hold: 连续检测到歌声多久才确认开始（避免误判）
"""
import time


class PhraseSegmenter:
    """
    实时乐句分割器。

    输入是逐帧标签和该帧的 chunk 索引。
    输出事件：phrase_started, phrase_ended, phrase_too_short
    """

    def __init__(
        self,
        min_phrase_seconds: float = 2.0,
        pause_threshold: float = 0.8,
        start_hold: float = 0.2,
        chunk_duration: float = 0.1,
    ):
        self.min_phrase_seconds = min_phrase_seconds
        self.pause_threshold = pause_threshold
        self.start_hold = start_hold
        self.chunk_duration = chunk_duration

        self.state = 'IDLE'
        self.phrase_start_idx = None
        self.phrase_end_idx = None
        self.singing_duration = 0.0
        self.pause_duration = 0.0
        self.singing_hold = 0.0

    def reset(self):
        """重置状态机。"""
        self.state = 'IDLE'
        self.phrase_start_idx = None
        self.phrase_end_idx = None
        self.singing_duration = 0.0
        self.pause_duration = 0.0
        self.singing_hold = 0.0

    def update(self, label: str, chunk_idx: int) -> str:
        """
        输入当前帧标签，返回事件或 None。

        Returns:
            "phrase_started" - 确认进入唱歌状态
            "phrase_ended"   - 一句唱完了（返回前设置 phrase_end_idx）
            "phrase_too_short" - 有停顿但长度不够，丢弃
            None             - 无事件
        """
        if self.state == 'IDLE':
            if label == 'singing':
                if self.phrase_start_idx is None:
                    self.phrase_start_idx = chunk_idx
                self.singing_hold += self.chunk_duration
                if self.singing_hold >= self.start_hold:
                    self.state = 'SINGING'
                    self.singing_duration = self.singing_hold
                    self.pause_duration = 0.0
                    # 回溯 start_hold 秒，把开头被 hold 住的音频补回来
                    backtrack = int(self.start_hold / self.chunk_duration)
                    self.phrase_start_idx = max(0, self.phrase_start_idx - backtrack)
                    return 'phrase_started'
            else:
                # 不是歌声，重置
                self.phrase_start_idx = None
                self.singing_hold = 0.0

        elif self.state == 'SINGING':
            if label == 'singing':
                self.singing_duration += self.chunk_duration
                self.pause_duration = 0.0
                self.phrase_end_idx = chunk_idx
            else:
                # 歌声暂停
                self.pause_duration += self.chunk_duration
                if self.pause_duration >= self.pause_threshold:
                    # 断句
                    if self.singing_duration >= self.min_phrase_seconds:
                        event = 'phrase_ended'
                        start_idx = self.phrase_start_idx
                        end_idx = self.phrase_end_idx
                        self.reset()
                        self.phrase_start_idx = start_idx
                        self.phrase_end_idx = end_idx
                        return event
                    else:
                        # 太短，丢弃
                        self.reset()
                        return 'phrase_too_short'

        return None

    def get_phrase_indices(self) -> tuple:
        """返回当前/最近一个乐句的起止 chunk 索引。"""
        return self.phrase_start_idx, self.phrase_end_idx
