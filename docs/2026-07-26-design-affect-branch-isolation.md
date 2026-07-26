# 情感专用分支实现隔离计划 - 2026-07-26

**分支**: `feature/affect-integration`
**Worktree**: `/home/ubuntu/codes/Interaction_Version_Management/.claude/worktrees/affect-integration`
**上游**: `master` (b2d9ee7)
**目的**: 在独立 worktree 上推进 Phase 5 情感核心接入，与同时进行的 singing 分支互不干扰

---

## 0. 分支状态

| 项 | 当前 |
|---|---|
| 基线 commit | b2d9ee7（master 最新） |
| 已 commit | `495dde3 docs(affect): add comparison/fusion design and Phase 5 affect module plan`（2 文件 856 行） |
| 工作树状态 | clean |
| 远程跟踪 | `origin/feature/affect-integration`（已 push） |

---

## 1. 隔离边界（最重要）

### 1.1 我只触碰的模块

**新增文件**（与 singing 分支零冲突）：
- `modules/affect_state.py`
- `modules/affect_anchors.py`
- `modules/affect_core.py`
- `modules/affect_bridge.py`
- `modules/voice_effect_realizer.py`
- `modules/tts_realizer.py`
- `modules/emerge_realizer.py`
- `tests/acceptance/phase05_affect_test.py`

**修改文件**（最小侵入）：
- `modules/emotion_system.py`：保留兼容层，被 `AffectBridge` 包装
- `engines/turn_based_engine.py`：只动情感调用那一段（约 10-20 行）
- `modules/ability_behavior.py`：emotional_mirroring / vocal_motherese 子类型触发后追加 `set_emotion` 调用
- `modules/xp_system.py`：等级变化时追加 baseline set_emotion
- `modules/memory_matrix.py`：涌现种子权重接受 tag_bias 参数

### 1.2 我绝对不触碰的模块

| 模块 | 原因 |
|---|---|
| `modules/singing_provider.py` | singing 分支专属 |
| `modules/singing_engine.py` | singing 分支专属 |
| `modules/song_library.py` | singing 分支专属 |
| `modules/singing_capability.py` | singing 分支专属 |
| `modules/onomatopoeia_singing_provider.py` | singing 分支专属 |
| `modules/onomatotts_provider.py`（结构层） | 已被 master 收口；我只通过 `candidates` 参数注入，不动类结构 |
| `modules/emotion_to_onomatotts.py`（结构层） | 已有映射表保留为 fallback，我只追加 `ANCHOR_DIRECT_MAP` 常量 |
| `modules/voice_input.py` | 无关 |
| `modules/audio_player.py` | 无关 |
| `modules/ability_tree.py`（结构层） | 不动节点列表，只在节点触发后调用 set_emotion |
| `modules/modality_parser.py` | 与情感无关 |

---

## 2. Commit 拆分（按 P0-P4 顺序）

### P0 基础重构（不破坏现有功能）

| # | Commit | 触碰文件 |
|---|---|---|
| 1 | `feat(affect): add AffectState dataclass` | `modules/affect_state.py`（新增） |
| 2 | `feat(affect): add 27 anchor table` | `modules/affect_anchors.py`（新增） |
| 3 | `feat(affect): add AffectCore pub-sub center` | `modules/affect_core.py`（新增） |
| 4 | `feat(affect): add AffectBridge compat layer` | `modules/affect_bridge.py`（新增） + `modules/emotion_system.py`（兼容） |
| 5 | `refactor(engine): switch EmotionSystem to AffectBridge` | `engines/turn_based_engine.py`（10-20 行） |
| 6 | `test(affect): add phase05 smoke test baseline` | `tests/acceptance/phase05_affect_test.py`（新增） |

### P1 第一个 Realizer

| # | Commit | 触碰文件 |
|---|---|---|
| 7 | `feat(affect): add VoiceEffectRealizer` | `modules/voice_effect_realizer.py`（新增） |
| 8 | `chore(engine): register voice_effect_realizer at startup` | `engines/turn_based_engine.py` |

### P2 第二个 Realizer（核心体验）

| # | Commit | 触碰文件 |
|---|---|---|
| 9 | `feat(tts): add TTSRealizer subscribing to AffectCore` | `modules/tts_realizer.py`（新增） |
| 10 | `feat(tts): accept candidates injection in OnomatottsProvider` | `modules/onomatotts_provider.py`（仅加 candidates 接收，不改主逻辑） |
| 11 | `feat(onomatotts_map): add ANCHOR_DIRECT_MAP for 27 anchors` | `modules/emotion_to_onomatotts.py`（追加常量） |

### P3 触发源接入

| # | Commit | 触碰文件 |
|---|---|---|
| 12 | `feat(behavior): emotional_mirroring triggers set_emotion` | `modules/ability_behavior.py`（apply_nudges 中追加） |
| 13 | `feat(behavior): vocal_motherese subtype triggers set_emotion` | `modules/ability_behavior.py`（_apply_motherese_nudge 中追加） |
| 14 | `feat(engine): light-weight user-emotion classifier` | `engines/turn_based_engine.py`（轻量关键词分类） |
| 15 | `feat(xp): level changes trigger baseline set_emotion` | `modules/xp_system.py`（level_change hook） |

### P4 涌现 + decay

| # | Commit | 触碰文件 |
|---|---|---|
| 16 | `feat(affect): add EmergeRealizer for emotion-weighted scripts` | `modules/emerge_realizer.py`（新增） |
| 17 | `feat(affect): implement decay (duration-based regression to Calmness)` | `modules/affect_core.py`（追加 decay 协程） |
| 18 | `chore(affect): tune duration & min_intensity_delta` | `config` + `modules/affect_core.py` |

---

## 3. 与 singing 分支的 merge 风险评估

**风险等级**: 低

**原因**:
1. 我新增的所有 `affect_*.py` 文件，singing 分支**不会创建同名文件**
2. 我修改的 `engines/turn_based_engine.py` 只触碰情感相关段落（import 区 + set_voice 调用），不触碰 singing 相关段落（singing 触发逻辑）
3. 我修改的 `modules/ability_behavior.py` 只在 `apply_nudges` 末尾追加 `set_emotion` 调用，不动 `melodic_listening` / `humming_response` 等 singing 节点
4. 我修改的 `modules/onomatotts_provider.py` 只在 `synthesize()` 接收 `candidates` 参数并传给下游 emotion_map，不改主合成流程
5. `modules/emotion_to_onomatotts.py` 我只追加 `ANCHOR_DIRECT_MAP` 常量，不改既有函数

**可能冲突点**（如果 singing 分支也改了 `engines/turn_based_engine.py`）:
- import 区：解决：把 singing 和 affect 的 import 分开，字母序排列
- `start()` / `_print_growth_status()`：解决：只动 `set_voice` 一行，不动其他

---

## 4. 验证流程（每次 commit 前必跑）

```bash
cd /home/ubuntu/codes/Interaction_Version_Management/.claude/worktrees/affect-integration
python -m py_compile modules/affect_*.py  # 语法检查（快速）
python tests/acceptance/phase00_smoke_test.py
python tests/acceptance/phase01_smoke_test.py
python tests/acceptance/phase02_smoke_test.py
python tests/acceptance/phase03_smoke_test.py
python tests/acceptance/phase04_smoke_test.py
# P0 完成后加：
python tests/acceptance/phase05_affect_test.py
```

---

## 5. 沟通约定

由于另一个 Agent 同时在 singing 分支工作，遵循：
1. **不 push --force**：永远只追加 commit
2. **不 rebase**：合并不上来用 merge，不动历史
3. **commit message 前缀清晰**：`feat(affect):` / `feat(singing):` 让 review 一眼分辨
4. **每周同步一次**：通过 master 合并两个分支前，先互相 review 对方的 diff

---

## 6. 当前任务清单（task list）

| Task | 状态 |
|---|---|
| #32 设计情感专用分支策略 | ✅ completed |
| #33 创建 affect-integration 分支 + worktree | ✅ completed |
| #34 在情感分支提交前期设计文档 | ✅ completed |
| #35 规划情感分支实现步骤 | 🟡 in_progress（本文件） |
| **下一步**: 开始 P0 commit #1（AffectState dataclass） | ⏳ pending |