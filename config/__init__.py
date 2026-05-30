#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理模块
"""

import os
import json
from typing import Dict, Any

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

class Config:
    """配置管理类"""

    _instance = None
    _config = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_config()
        return cls._instance

    def _load_config(self):
        """加载配置文件"""
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                self._config = json.load(f)
        else:
            raise FileNotFoundError(f"配置文件不存在: {CONFIG_PATH}")

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项"""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value

    @property
    def volcano(self) -> Dict[str, Any]:
        """火山引擎配置"""
        return self._config.get("volcano", {})

    @property
    def viking(self) -> Dict[str, Any]:
        """Viking 记忆库配置"""
        return self._config.get("viking", {})

    @property
    def llm(self) -> Dict[str, Any]:
        """LLM 配置"""
        return self._config.get("llm", {})

    @property
    def tts(self) -> Dict[str, Any]:
        """TTS 配置"""
        return self._config.get("tts", {})

    @property
    def asr(self) -> Dict[str, Any]:
        """ASR 配置"""
        return self._config.get("asr", {})

    @property
    def scene(self) -> Dict[str, Any]:
        """场景配置"""
        return self._config.get("scene", {})

    @property
    def xp_system(self) -> Dict[str, Any]:
        """经验值系统配置"""
        return self._config.get("xp_system", {})

    @property
    def stages(self) -> Dict[str, Any]:
        """阶段配置"""
        return self._config.get("stages", {})

    @property
    def data_dir(self) -> str:
        """数据目录"""
        return self._config.get("data_dir", "Data")

    @property
    def ffmpeg_path(self) -> str:
        """FFmpeg 路径"""
        return self._config.get("ffmpeg_path", "")


config = Config()
