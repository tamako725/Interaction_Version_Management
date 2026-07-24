# -*- coding: utf-8 -*-
"""
统一配置加载器
engine_v2 的所有模块都从这里读取配置，避免散落在各文件中的硬编码。
"""

import json
import os
from typing import Any, Dict


class Config:
    """配置对象，支持字典式访问和点式访问。"""

    def __init__(self, data: Dict[str, Any]):
        self._data = data

    def get(self, key: str, default: Any = None) -> Any:
        """支持 "a.b.c" 形式的多级读取。"""
        keys = key.split(".")
        value = self._data
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set(self, key: str, value: Any):
        """支持 "a.b.c" 形式的多级写入。"""
        keys = key.split(".")
        target = self._data
        for k in keys[:-1]:
            if k not in target:
                target[k] = {}
            target = target[k]
        target[keys[-1]] = value

    def raw(self) -> Dict[str, Any]:
        return self._data

    def __getitem__(self, key: str) -> Any:
        return self.get(key)

    def __repr__(self) -> str:
        return f"Config({list(self._data.keys())})"


def load_config(path: str = None) -> Config:
    """
    加载 engine_v2/config.json。
    如果传入了绝对路径则直接使用，否则基于当前文件位置推导。
    """
    if path is None:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(base_dir, "config.json")

    if not os.path.exists(path):
        raise FileNotFoundError(f"配置文件不存在: {path}")

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    return Config(data)


def save_config(config: Config, path: str = None):
    """保存配置到 JSON 文件。"""
    if path is None:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        path = os.path.join(base_dir, "config.json")

    with open(path, "w", encoding="utf-8") as f:
        json.dump(config.raw(), f, ensure_ascii=False, indent=2)


# 全局单例，首次导入时加载
_config = None


def get_config() -> Config:
    global _config
    if _config is None:
        _config = load_config()
    return _config
