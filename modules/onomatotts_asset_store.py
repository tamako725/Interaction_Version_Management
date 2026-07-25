# -*- coding: utf-8 -*-
"""
Onomatotts 离线资产索引（Phase 5.1）

解析 onomatotts 已生成的音频资产目录，建立 (emotion, variant) 到音频路径的内存索引。

资产目录结构（来自 onomatotts 的 pipeline.py / generate_characters.py）：
  outputs/generated_doubao/short_long/     # 27 情绪 × 3 variant
      001_Calmness_short.mp3
      001_Calmness_short.yaml
      002_Calmness_medium.mp3
      002_Calmness_medium.yaml
      ...
      manifest.jsonl

  outputs/<character>/                     # 角色库
      001_Calmness_i1.mp3
      ...

  outputs/generated_doubao/sound_library/  # 扩展声音库
      001_laugh_giggle.mp3
      ...
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any


class OnomatottsAssetStore:
    """Onomatotts 离线资产索引，按 (emotion, variant) 检索音频路径"""

    def __init__(self, asset_dirs: List[Path]):
        """
        Args:
            asset_dirs: onomatotts 资产目录列表（如 short_long、角色库、声音库）
        """
        self._index: Dict[Tuple[str, int], Path] = {}  # (emotion_normalized, variant) -> audio_path
        self._all_emotions: set = set()
        self._scan(asset_dirs)

    def _scan(self, asset_dirs: List[Path]) -> None:
        """扫描所有资产目录，建立索引"""
        for asset_dir in asset_dirs:
            if not asset_dir.exists():
                print(f"[OnomatottsAssetStore] 目录不存在，跳过: {asset_dir}")
                continue
            self._scan_dir(asset_dir)

    def _scan_dir(self, asset_dir: Path) -> None:
        """扫描单个目录"""
        manifest_path = asset_dir / "manifest.jsonl"
        if manifest_path.exists():
            self._scan_manifest(manifest_path)
        else:
            self._scan_files(asset_dir)

    def _scan_manifest(self, manifest_path: Path) -> None:
        """通过 manifest.jsonl 建立索引（最准确）"""
        try:
            for line in manifest_path.read_text().splitlines():
                if not line.strip():
                    continue
                entry = json.loads(line)
                self._index_entry(entry, manifest_path.parent)
        except Exception as e:
            print(f"[OnomatottsAssetStore] manifest 解析失败 {manifest_path}: {e}")

    def _index_entry(self, entry: Dict[str, Any], base_dir: Path) -> None:
        """索引单个 manifest 条目"""
        emotion = entry.get("emotion", "")

        if not emotion:
            return

        # 标准化情绪名
        emotion_norm = self._normalize_emotion(emotion)
        self._all_emotions.add(emotion_norm)

        # 提取 variant（从 emotion 字符串后缀或 entry.variant 字段）
        variant = self._extract_variant_from_entry(entry)

        key = (emotion_norm, variant)
        if key not in self._index:
            # 从 index + emotion 构造文件名，尝试大小写变体
            idx = entry.get("index", 1)
            for candidate in [f"{idx:03d}_{emotion}.mp3", f"{idx:03d}_{emotion.lower()}.mp3"]:
                path = base_dir / candidate
                if path.exists():
                    self._index[key] = path
                    break

    def _scan_files(self, asset_dir: Path) -> None:
        """无 manifest 时，通过文件名模式建立索引"""
        import re

        for mp3_file in asset_dir.rglob("*.mp3"):
            name = mp3_file.stem  # 如 "001_Calmness_short"

            # 匹配格式: {idx}_{Emotion}_{variant}
            m = re.match(r"\d+_(.+?)_(short|medium|long|v\d+|\d+)$", name, re.IGNORECASE)
            if m:
                emotion_norm = self._normalize_emotion(m.group(1))
                variant_str = m.group(2).lower()

                if variant_str == "short":
                    variant = 0
                elif variant_str == "medium":
                    variant = 1
                elif variant_str == "long":
                    variant = 2
                elif variant_str.startswith("v"):
                    variant = int(variant_str[1:])
                else:
                    variant = int(variant_str)

                key = (emotion_norm, variant)
                if key not in self._index:
                    self._index[key] = mp3_file
                    self._all_emotions.add(emotion_norm)

    @staticmethod
    def _normalize_emotion(emotion: str) -> str:
        """标准化情绪名：去除 _short/_mid/_long 后缀、空白、转 title"""
        emotion = emotion.strip()
        # 去掉 _short / _mid / _long 后缀（短/中/长变体）
        for suffix in ["_short", "_mid", "_long"]:
            if emotion.lower().endswith(suffix):
                emotion = emotion[:-len(suffix)]
                break
        # 去掉下划线，转 Title Case
        return emotion.replace("_", " ").title().replace(" ", "")

    @staticmethod
    def _extract_variant_from_entry(entry: Dict[str, Any]) -> int:
        """从 manifest 条目中提取 variant"""
        # intensity 字段（角色库格式：intensity 1-5）
        if "intensity" in entry:
            return int(entry["intensity"]) - 1
        # variant_id 字段
        if "variant_id" in entry:
            return int(entry["variant_id"])
        # 从 emotion 字段后缀推断（_short / _mid / _long）
        emotion = entry.get("emotion", "").lower()
        if "_short" in emotion:
            return 0
        if "_mid" in emotion:
            return 1
        if "_long" in emotion:
            return 2
        # 显式 variant 字段（兜底）
        if "variant" in entry:
            return int(entry["variant"])
        return 0

    def get(self, emotion: str, variant: int = 0) -> Optional[Path]:
        """
        根据情绪和 variant 获取音频路径。

        Args:
            emotion: 情绪名（如 "Calmness", "Amusement"）
            variant: 变体编号（0=short, 1=medium, 2=long）

        Returns:
            音频文件路径，未找到返回 None
        """
        key = (self._normalize_emotion(emotion), variant)
        return self._index.get(key)

    def list_emotions(self) -> List[str]:
        """返回所有已索引的情绪名列表"""
        return sorted(self._all_emotions)

    def list_variants(self, emotion: str) -> List[int]:
        """返回指定情绪的所有可用 variant"""
        emotion_norm = self._normalize_emotion(emotion)
        return sorted(v for (e, v) in self._index.keys() if e == emotion_norm)

    def has_emotion(self, emotion: str) -> bool:
        """检查是否索引了某个情绪"""
        return self._normalize_emotion(emotion) in self._all_emotions

    def count(self) -> int:
        """返回已索引的资产数量"""
        return len(self._index)
