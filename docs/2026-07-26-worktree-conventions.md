# 情感分支 worktree 工作约定 - 2026-07-26

**本 worktree 归属**: feature/affect-on-singing  
**基线**: singing-growth-dev @ 0c22425  
**目的**: 在不影响 singing 分支的前提下推进 AffectCore 接入

---

## 0. Worktree 拓扑（截至 2026-07-26 18:01）

```
主仓库  /home/ubuntu/codes/Interaction_Version_Management/                              [master]
singing /home/ubuntu/codes/Interaction_Version_Management/.claude/worktrees/engine-v2-fix/  [singing-growth-dev] ← singing Agent
affect  /home/ubuntu/codes/Interaction_Version_Management/.claude/worktrees/affect-on-singing/  [feature/affect-on-singing] ← 我
locked /home/ubuntu/codes/Interaction_Version_Management/.claude/worktrees/fix-emergence-v2/  [worktree-fix-emergence-v2] locked（别动）
```

---

## 1. 工作区边界（最重要）

### 1.1 我可以改

**新增文件**（affect 专属，singing 不碰）：
- `modules/affect_state.py` — AffectState dataclass
- `modules/affect_anchors.py` — 27 锚点表
- `modules/affect_core.py` — AffectCore pub-sub
- `modules/affect_bridge.py` — AffectBridge 兼容层
- `modules/tts_realizer.py` — TTS Realizer
- `modules/voice_effect_realizer.py` — VoiceEffect Realizer
- `modules/emerge_realizer.py` — Emerge Realizer
- `tests/acceptance/phase05_affect_test.py` — P0 测试

**修改文件**（最小侵入，已识别不重叠点）：
- `modules/emotion_system.py` — 保留为兼容层
- `engines/turn_based_engine.py` — 只动情感调用段（10-20 行）
- `modules/ability_behavior.py` — 只在 apply_nudges 末尾追加 set_emotion
- `modules/xp_system.py` — level_change hook
- `modules/memory_matrix.py` — 涌现种子 tag_bias 参数
- `modules/onomatotts_provider.py` — 仅加 candidates 参数接收
- `modules/emotion_to_onomatotts.py` — 仅追加 ANCHOR_DIRECT_MAP 常量

### 1.2 我绝不碰

| 模块 | 原因 |
|---|---|
| `modules/singing*.py` | singing Agent 专属 |
| `modules/singing/` 子目录 | singing Agent 专属 |
| `modules/song_library.py` | singing Agent 专属 |
| `modules/onomatopoeia_singing_provider.py` | singing Agent 专属 |
| `modules/ability_tree.py` 节点列表 | 已稳定，不动 |
| `modules/modality_parser.py` | 与情感无关 |
| `modules/voice_input.py` / `modules/audio_player.py` / `modules/audio_backend.py` | 无关 |
| `core/` 目录 | 无关 |

---

## 2. Worktree 切换约定（时间锁）

由于 engine-v2-fix worktree 是 singing Agent 的工作区，我们都用同一个 git 仓库但不同 worktree —— **物理隔离已就位**。

但是 singing Agent 偶尔也会在他们 worktree 里加 untracked 文件。**我不在那个 worktree 工作**，所以互不影响。

如果 singing Agent 报告 push 失败 / 编译错误，**不要切到 singing-growth-dev 去 debug** —— 那是他们的责任。让他们自己处理。

---

## 3. Commit 约定

### 3.1 前缀规范

```
feat(affect): 新功能（AffectCore / Realizer / 触发源）
fix(affect): bug 修复
refactor(affect): 重构（不改变行为）
docs(affect): 文档
test(affect): 测试
chore(affect): 杂项（配置、注释等）
```

这样 review 时一眼能分辨是 affect 还是 singing 的改动。

### 3.2 单 commit 粒度

- 一个 commit 只做一件事
- 单文件改动优先
- 多文件改动必须语义相关（比如同时改 affect_core.py 和对应的 test）

### 3.3 禁止事项

- ❌ `git push --force` / `git push -f`
- ❌ `git rebase`（已 push 的 commit 不动历史）
- ❌ 改动不属于情感范围的模块（即使只是顺手加个注释）
- ❌ 把 AffectState 喂给 LLM（避免表演情绪）
- ❌ 在 commit 里塞 singing 相关改动（保持分支纯净）

---

## 4. 验证流程（每次 commit 前必跑）

```bash
cd /home/ubuntu/codes/Interaction_Version_Management/.claude/worktrees/affect-on-singing
python -m py_compile modules/affect_*.py 2>/dev/null  # 语法检查
python tests/acceptance/phase00_smoke_test.py
python tests/acceptance/phase01_smoke_test.py
python tests/acceptance/phase02_smoke_test.py
python tests/acceptance/phase03_smoke_test.py
python tests/acceptance/phase04_smoke_test.py
# P0 完成后追加：
python tests/acceptance/phase05_affect_test.py
```

**所有 phase 测试必须零回归**。任一失败 → 立即回滚该 commit。

---

## 5. P0-P4 实现路线图（详见 isolation plan）

| 阶段 | 内容 | 工作量 |
|---|---|---|
| P0 | AffectState + 27 锚点 + AffectCore + AffectBridge 兼容层 | 2.0d |
| P1 | VoiceEffectRealizer | 0.5d |
| P2 | TTSRealizer + OnomatottsProvider 注入 candidates | 0.8d |
| P3 | 触发源（emotional_mirroring / vocal_motherese / 用户语义 / xp baseline） | 1.4d |
| P4 | EmergeRealizer + decay | 1.0d |

**总计**: 约 5.7d

---

## 6. 与 singing 分支的 merge 计划

合并顺序：
1. singing Agent 完成他们的 Phase 6.X 工作并 push 到 singing-growth-dev
2. 我 rebase affect-on-singing 到最新的 singing-growth-dev（用 merge，不动历史）
3. 解决冲突（按 isolation plan 文档，几乎不会有冲突）
4. PR 到 master：先合 singing，再合 affect
5. 删除本分支

---

## 7. 紧急情况

**如果发现 singing Agent 改了我也在改的文件**：
1. 立即停止操作
2. 在本目录建一个 `CONFLICT_ALERT.md` 记录冲突点
3. 通知 singing Agent 协商解决方案
4. 不要自动 merge / rebase / 覆盖

**如果发现本 worktree 工作区状态混乱**：
1. 检查 `git status` 是否 clean
2. 检查 HEAD 是否还在 `feature/affect-on-singing`
3. 如有未提交的改动，先 stash 再调查
4. 不要 `git reset --hard`

---

## 8. 进度跟踪

每个 P0-P4 commit 完成时，更新本文档第 5 节的 checklist：

```
P0:
- [x] commit #1: feat(affect): add AffectState dataclass （e1e6377，已 push）
- [x] commit #2: feat(affect): add 27 anchor table （f1c0fd0）
- [x] commit #3: feat(affect): add AffectCore pub-sub center （06dc7bd）
- [x] commit #4: feat(affect): add AffectBridge compat layer （977a26e）
- [x] commit #5: refactor(engine): switch EmotionSystem to AffectBridge （41f7f38）
- [x] commit #6: test(affect): add phase05b baseline with 28 tests （64fee93）

P1:
- [x] commit #7: feat(affect): add VoiceEffectRealizer （4a13a06）
- [x] commit #8: chore(engine): register VoiceEffectRealizer （3efa1dc）

P2:
- [x] commit #9: feat(tts): add TTSRealizer （8693f25）
- [x] commit #10: feat(tts): accept candidate_emotions injection （a2df3b4）
- [x] commit #11: feat(onomatotts_map): add ANCHOR_DIRECT_MAP alias （49a3089）

P3:
- [x] commit #12: feat(behavior): emotional_mirroring triggers set_emotion （d498c78）
- [x] commit #13: feat(behavior): vocal_motherese subtypes trigger set_emotion （c962d06）
- [x] commit #14: feat(engine): user input emotion keywords trigger set_emotion （f026c30）
- [x] commit #15: feat(xp): level changes trigger baseline reconcile （e889e4b）

P4:
- [x] commit #16: feat(affect): add EmergeRealizer （45ccf8a）
- [x] commit #17: feat(affect): implement decay （276aca7）
- [x] commit #18: chore(affect): tune duration & min_interval defaults （bd9fa3d）
```

---

## 9. P5 阶段 1：AffectCore-TTS 统一改造

### 目标
让 AffectCore 成为 TTS 情绪的最终决策点，解决双轨不一致问题。

### 新增 commit

```
P5 阶段 1:
- [x] commit #19: feat(affect): add manual dialog acceptance script and AffectCore state print (501c0c2)
- [x] commit #20: fix(engine): instantiate and register TTSRealizer in TurnBasedEngine (c65684c)
- [x] commit #21: feat(affect): add forced_emotion to TTSRealizer voice params (03c9620)
- [x] commit #22: feat(affect): enforce AffectCore emotion override in OnomatottsProvider (288bbec)
- [x] commit #23: test(affect): verify TTS emotion wiring and override behavior (36c6755)
```

### 关键改动

1. `TurnBasedEngine` 实例化 `TTSRealizer` 并在 `_speak()` 合并其 `voice_params`
2. `TTSRealizer.get_voice_params()` 增加 `forced_emotion` 字段
3. `OnomatottsProvider.synthesize()` 用 `forced_emotion` 强制覆盖 LLM 检测到的情绪
4. 新增 6 个测试覆盖 TTSRealizer、OnomatottsProvider 覆盖、Engine 集成

### 验证

- phase00/01/02/03/05b 全部通过
- `manual_dialog_acceptance.py` 7 回合对话验证强制覆盖生效

### 后续

- 阶段 2：在 `/home/ubuntu/codes/onomatotts` 开 `feature/affect-core-adaptation` 分支
- 基线：`feat/webui-character-voice-polish`（当前最新）
- 改动点：`voice_skill/llm_carrier.py` 增加 `forced_emotion` 参数，让 LLM 不再判断情绪、只生成 carrier

---

## 10. P5 阶段 2：onomatotts 适配分支（已完成）

### onomatotts 仓库

```
仓库: /home/ubuntu/codes/onomatotts
分支: feature/affect-core-adaptation
基线: feat/webui-character-voice-polish @ d6e0cfc
HEAD: 9d15c72
```

### 改动点

- `voice_skill/llm_carrier.py`
  - `generate_carrier()` 增加 `forced_emotion: str | None = None` 参数
  - 新增 `SYSTEM_PROMPT_FORCED_EMOTION`
  - 当 `forced_emotion` 有效时，LLM 只生成 carrier，不判断情绪
- `tests/test_pipeline.py`
  - 新增 `test_generate_carrier_forced_emotion_overrides_llm_detection`
  - 新增 `test_generate_carrier_forced_emotion_invalid_falls_back_to_forced`

### engine_v2 连接

- commit `c235381`: `feat(affect): pass forced_emotion to onomatotts generate_carrier`
- `OnomatottsProvider.synthesize()` 把 `voice_params["forced_emotion"]` 传给 `generate_carrier()`
- 保留 engine-side 防御性覆盖，兼容旧版 onomatotts

### 验证

- onomatotts: `pytest tests/test_pipeline.py -k generate_carrier` 7/7 通过
- engine_v2: `phase05b_affect_test.py` 34/34 通过

### 未解决

- `Joy` 等情绪在 onomatotts 实时合成中仍可能报"未知情绪"，会降级 edge_tts（不影响播放）
- 需要在 onomatotts 侧补全 Doubao TTS 的情绪映射