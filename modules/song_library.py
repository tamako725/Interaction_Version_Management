# -*- coding: utf-8 -*-
"""
歌曲库索引（Phase 6.2）

扫描 onomatopoeia-singing/library/，解析 metadata.json，
提供按情感倾向/走调等级选择歌曲的能力。
"""

import json
import random
from pathlib import Path
from typing import Dict, List, Optional, Any


class SongLibrary:
    """歌曲库索引，按 detune 等级提供歌曲音频路径"""

    def __init__(self, library_dir: str):
        self._library_dir = Path(library_dir)
        self._songs: Dict[str, Dict[str, Any]] = {}
        self._scan()

    def _scan(self) -> None:
        if not self._library_dir.exists():
            print(f"[SongLibrary] 目录不存在: {self._library_dir}")
            return
        for item in self._library_dir.iterdir():
            if not item.is_dir():
                continue
            meta_path = item / "metadata.json"
            if not meta_path.exists():
                continue
            try:
                meta = json.loads(meta_path.read_text())
                song_name = meta.get("song_name", item.name)
                audio_files = meta.get("audio_files", {})
                valid = {k: Path(v) for k, v in audio_files.items() if Path(v).exists()}
                if valid:
                    self._songs[song_name] = {
                        "name": song_name, "dir": item,
                        "metadata": meta, "audio_files": valid,
                        "recommendation": meta.get("recommendation", "medium"),
                    }
            except Exception as e:
                print(f"[SongLibrary] 解析失败 {meta_path}: {e}")
        print(f"[SongLibrary] 已加载 {len(self._songs)} 首歌曲")

    def list_songs(self) -> List[str]:
        return sorted(self._songs.keys())

    def get_audio_path(self, song_name: str, detune_level: str) -> Optional[Path]:
        song = self._songs.get(song_name)
        return song["audio_files"].get(detune_level) if song else None

    def pick_song(self, preset: Optional[str] = None, song_name: Optional[str] = None) -> Optional[Dict]:
        if song_name and song_name in self._songs:
            return self._songs[song_name]
        songs = list(self._songs.values())
        if not songs:
            return None
        if preset == "easy":
            songs = [s for s in songs if "offkey" in s["audio_files"] or "heavy" in s["audio_files"]]
        elif preset == "hard":
            songs = [s for s in songs if "perfect" in s["audio_files"] or "slight" in s["audio_files"]]
        return random.choice(songs) if songs else None

    def get_recommended_audio(self, song_name: str) -> Optional[Path]:
        song = self._songs.get(song_name)
        if not song:
            return None
        return song["audio_files"].get(song.get("recommendation", "medium"))

    def count(self) -> int:
        return len(self._songs)
