---
title: Phase 05 TTS Provider 与 onomatotts 集成设计
date: 2026-07-26
type: design
author: Claude
project: 圆宝成长引擎 v2（engine-v2-fix 分支）
---

# Phase 05 TTS Provider 与 onomatotts 集成设计

## 概述

Phase 05 在 `engine_v2` 中引入了 TTS Provider 抽象层，把硬编码的 `edge_tts` 调用替换为可替换的 Provider 架构，并接入 `onomatotts` 作为可选的情感拟声 TTS Provider。

## 架构

```
TurnBasedEngine._speak()
    │
    ▼
create_tts_provider(config)  ← 工厂函数
    │
    ├── tts.provider = "edge_tts"  → EdgeTTSProvider
    │       └── synthesize(text, voice_params) → (mp3_bytes, 24000)
    │
    └── tts.provider = "onomatotts" → OnomatottsProvider
            │
            ├── 1. 离线资产优先
            │       OnomatottsAssetStore 索引
            │       /onomatotts/outputs/generated_doubao/short_long/
            │       (27 情绪 × 3 variant = 81 条)
            │
            ├── 2. 实时合成兜底（可选）
            │       OnomatottsRealtimeSynthesizer
            │       generate_carrier() + Synthesizer.synthesize()
            │
            └── 3. edge_tts 降级
                    EdgeTTSProvider
```

## 关键文件

| 文件 | 职责 |
|---|---|
| `modules/tts_provider.py` | `TTSProviderBase` 抽象 + `EdgeTTSProvider` + `create_tts_provider()` 工厂 |
| `modules/onomatotts_asset_store.py` | 解析 `manifest.jsonl`，建立 `(emotion, variant)` → 路径索引 |
| `modules/emotion_to_onomatotts.py` | `emotion_bias` / `stage` / `modality` → onomatotts 情绪标签映射 |
| `modules/onomatotts_provider.py` | `OnomatottsProvider`，实现离线优先 + 实时兜底 + edge_tts 降级 |
| `modules/onomatotts_realtime.py` | `OnomatottsRealtimeSynthesizer`，封装 `generate_carrier` + `Synthesizer` |
| `engines/turn_based_engine.py` | 接入 `TTSProviderBase`，`_speak()` 改为调用 provider |
| `config.json` | 新增 `onomatotts.asset_dirs`、`onomatotts.realtime.*` 配置 |

## OnomatottsAssetStore 索引格式

资产目录：
```
/home/ubuntu/codes/onomatotts/outputs/generated_doubao/short_long/
    001_relief_short.mp3 / .yaml
    002_relief_mid.mp3 / .yaml
    ...
    manifest.jsonl
```

索引格式：`{idx:03d}_{emotion}_{variant}.mp3`（如 `001_relief_short.mp3`）

情绪标准化：`Relief_short` → `Relief`，variant 从后缀推断（`_short`→0，`_mid`→1，`_long`→2）

## 情绪映射策略

| 状态 | 候选 onomatotts 情绪 |
|---|---|
| Stage 1（咕咕期） | Calmness, Curiosity, Amusement, Contentment, Interest |
| Stage 2（学话期） | +Joy, Excitement |
| Stage 3（全能表达期） | +Surprise, Triumph |
| 情感主导（bias > 0.6） | Adoration, Affection, Calmness, Contentment, Joy, Amusement |
| 认知主导（bias < 0.4） | Calmness, Curiosity, Interest, Surprise, Confusion |
| 关键词兜底 | "哭"→Sadness，"哈哈"→Amusement，"嗯"→Calmness 等 |

## 配置项

```json
{
  "tts": {
    "provider": "onomatotts",
    "onomatotts": {
      "asset_dirs": ["/home/ubuntu/codes/onomatotts/outputs/generated_doubao/short_long"],
      "repo_path": "/home/ubuntu/codes/onomatotts",
      "realtime": {
        "enabled": false,
        "backend": "mock",
        "config_path": "/home/ubuntu/codes/onomatotts/config.yaml"
      }
    }
  }
}
```

## 降级链路

1. `OnomatottsProvider.synthesize()`
2. → 查 `OnomatottsAssetStore` → 命中则返回离线音频字节
3. → 未命中，`realtime.enabled=true` 且 `_realtime_synthesizer` 可用 → 实时合成
4. → 仍失败 → `EdgeTTSProvider.synthesize()`
5. → 最终失败 → 抛异常（对话无法发声）

## Phase 进度

| 阶段 | 状态 | tag |
|---|---|---|
| 5.0 TTS 抽象层 | ✅ | `phase-5.0-tts-abstraction` |
| 5.1 资产索引 | ✅ | `phase-5.1-asset-index` |
| 5.2 离线优先合成 | ✅ | `phase-5.2-offline-first` |
| 5.3 实时合成兜底 | ✅ | `phase-5.3-realtime-fallback` |
| 5.4 验收测试与文档 | ✅ | `phase-5.4-complete` |
