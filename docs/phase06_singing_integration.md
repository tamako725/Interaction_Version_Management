---
title: Phase 06 唱歌模块集成设计
date: 2026-07-26
type: design
author: Claude
project: 圆宝成长引擎 v2（engine-v2-fix 分支）
---

# Phase 06 唱歌模块集成设计

## 概述

Phase 06 在 `engine_v2` 中引入了完整的唱歌能力体系，从感知音乐到拟声创编，按成长阶段解锁。

## 架构

```
用户输入 → ModalityParser → tool_singing_request
                                    ↓
                           SingingCapability（阶段判断）
                                    ↓
                           SingingEngine（协调器）
                           /        |         \
                  Stage 1         Stage 2    Stage 3/4
                (曲库播放)      (HumSynth)   (人声复刻/创编)
```

## 能力解锁

| 节点 | 阶段 | 解锁条件 |
|---|---|---|
| `melodic_listening` | 1 | affection ≥ 1 |
| `humming_response` | 2 | affection ≥ 2, expression ≥ 2 |
| `song_echoing` | 3 | expression ≥ 3, affection ≥ 2 |
| `lyric_composition` | 3 | expression ≥ 4, memory ≥ 3 |

## 关键文件

| 文件 | 职责 |
|---|---|
| `modules/singing_capability.py` | 阶段判断 + 走调等级映射 |
| `modules/singing_provider.py` | `SingingProviderBase` + `LegacySingingProvider` |
| `modules/song_library.py` | 20 首歌曲索引 + 5 走调版本 |
| `modules/singing_engine.py` | 唱歌协调器，按阶段分发 |
| `modules/singing/hum_synthesizer.py` | 轻量哼唱合成（正弦波+颤音） |
| `modules/singing/human_mimic_core.py` | 人声复刻封装（pYIN → MIDI → 正弦波） |
| `modules/singing/lyric_composer.py` | LLM 拟声词创编（integration_test 封装） |
| `modules/singing/singing_detector.py` | 规则法歌声检测（从 `6bc6d8e` 恢复） |
| `modules/singing/phrase_segmenter.py` | 乐句分割状态机（从 `6bc6d8e` 恢复） |
| `modules/modality_parser.py` | 新增 `tool_singing_request` 模态 |

## 曲库

- 路径：`/home/ubuntu/codes/onomatopoeia-singing/library/`
- 20 首歌曲，每首含 5 走调版本：`perfect / slight / medium / heavy / offkey`
- 按 `emotion_bias` 选择走调等级：
  - bias > 0.7 → offkey（最萌）
  - bias > 0.55 → heavy
  - bias > 0.45 → medium
  - bias > 0.3 → slight
  - else → perfect（最清晰）

## Phase 进度

| 阶段 | 状态 | tag |
|---|---|---|
| 6.0 能力抽象与门控 | ✅ | `phase-6.0-singing-gating` |
| 6.1 恢复源文件 | ✅ | `phase-6.1-restore-files` |
| 6.2 歌曲库索引 | ✅ | `phase-6.2-listen-stage` |
| 6.3 哼唱合成 | ✅ | `phase-6.3-hum-stage` |
| 6.4 人声复刻 | ✅ | `phase-6.4-follow-stage` |
| 6.5 拟声创编 | ✅ | `phase-6.5-compose-stage` |
| 6.6 验收测试与文档 | ✅ | `phase-6.6-complete` |
