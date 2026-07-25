# -*- coding: utf-8 -*-
"""
LLM 拟声词创编（Phase 6.5）

封装 onomatopoeia-singing/llm_workdir/scripts/ 的 LLM 拟声词生成链路。
"""

import sys
from pathlib import Path
from typing import Optional

SINGING_ROOT = Path("/home/ubuntu/codes/onomatopoeia-singing")
LLM_DIR = SINGING_ROOT / "llm_workdir" / "scripts"
if str(SINGING_ROOT) not in sys.path:
    sys.path.insert(0, str(SINGING_ROOT))

# 尝试导入 llm_workdir 脚本
_integration_test = None
_synthesize_aligned = None

try:
    sys.path.insert(0, str(LLM_DIR.parent))
    from scripts import integration_test as _it

    _integration_test = _it
except Exception as e:
    print(f"[LyricComposer] 无法导入 integration_test: {e}")


def compose_from_midi(
    midi_path: str,
    emotion: str = "happy",
    output_path: Optional[str] = None,
) -> dict:
    """
    给定 MIDI 和情绪，生成拟声词歌词并合成音频。

    Args:
        midi_path: MIDI 文件路径
        emotion: 情绪标签（happy/calm/sad 等）
        output_path: 输出 WAV 路径（可选）

    Returns:
        dict 包含 lyrics, n_syllables, audio_path
    """
    if _integration_test is None:
        print("[LyricComposer] integration_test 不可用，跳过创编")
        return {"error": "integration_test not available"}

    try:
        result = _integration_test.integrate(Path(midi_path), emotion=emotion)
        print(f"[LyricComposer] 生成 {result.get('n_syllables', 0)} 个音节")
        return result
    except Exception as e:
        print(f"[LyricComposer] 创编失败: {e}")
        return {"error": str(e)}
