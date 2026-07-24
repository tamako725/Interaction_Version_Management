# 修复涌现触发与创造性语句生成逻辑 - 2026-07-24

## 背景/问题

在实测日志中，启用 `--emergence` 后圆宝产生了大量语义混乱的"涌现"输出：

- `太阳吃吃用户呀`
- `太阳开开用户呀`
- `用户笑太阳呀`
- `太阳哭哭用户抱抱`

根因分析：

1. **种子词跨脚本混选**：`_select_emergence_seed_words` 从多个事件脚本中各取一个词拼凑，导致 `吃 + 太阳 + 用户` 这种不搭界的组合进入 LLM。
2. **prompt 只约束形式，不约束事件合理性**：没有要求"谁对谁做什么"必须在幼儿认知里合理。
3. **用户的纠错/否定句被当成涌现素材**："太阳不吃用户"被抽取成脚本后，下一轮又用来生成新的无意义句子，形成错误自我强化。
4. **模板回退随机拼接**：`emergence_fallback` 从全局 slot 词表里随机取 agent/action/object，同样会产生"摄像头吃糖糖"这类组合。
5. **校验层只过滤长度和敏感词**：`_is_valid_emergence` 不检查语义角色是否自洽。
6. **jieba 分词过合并**："抱圆宝"被合并成一个词，导致脚本抽取时找不到动作。

## 解决方式

### 1. 改进种子词选择（memory_matrix.py）

- 改为**优先从单一完整脚本中选取** `agent → action → object → affect`，保证事件一致性。
- 给脚本打分：有动作+实体且合理的脚本优先；纯否定/纠错脚本扣分。
- 兜底使用 `_SAFE_EMERGENCE_SEEDS`（如 `[妈妈, 抱, 圆宝]`），避免随机组合。

### 2. 增强涌现 prompt

明确要求：
- 输出必须是"谁对谁/什么做什么"的合理小事件。
- 严禁把无生命事物（太阳、月亮、摄像头）当成能吃、能抱、能说话的主体。
- 增加反例说明。

### 3. 加强语义校验

新增 `_is_plausible_emergence_script` 与 `_is_plausible_emergence`：
- 必须能解析成合法脚本（有 action + 至少一个实体）。
- 无生命物体（OBJECT_WORDS）不能带其他论元，也不能执行 `吃/喝/抱/玩/说` 等生命体动作。
- 若动作前第一个实体是无生命物体且不是认定的施事者，拒绝（避免多事件拼接）。

### 4. 修复分词问题

新增 `_split_merged_token` 与 `_tokenize` 后处理：当 jieba 把动作+实体合并（如"抱圆宝"）时，按已知 slot 词表拆分。

### 5. 模板回退不再随机

`emergence_fallback` 优先用合理脚本填充，其次用安全默认种子，并对随机组合做合理性校验。

### 6. 增加涌现频率与反重复控制（turn_based_engine.py）

- 新增 `memory.emergence_min_interval` / `memory.fast_emergence_min_interval` 配置，默认 120s（正常）/ 30s（快速）。
- 记录 `_last_emergence_text` 与 `_last_emergence_time`，防止连续重复和过于频繁触发。
- LLM 输出和 fallback 都必须通过 `_is_valid_emergence` 校验。

### 7. 增加幼儿叠词动词

`ACTION_WORDS` 增加 `抱抱、吃吃、看看、玩玩` 等叠词形式，使脚本抽取能识别电报句中的叠词动作。

## 修改的文件

| 文件 | 修改内容 |
|------|---------|
| `engine_v2/modules/memory_matrix.py` | 增加 `_SAFE_EMERGENCE_SEEDS`、`_ANIMATE_ONLY_ACTIONS`、`_split_merged_token`、`_is_plausible_emergence_script`、`_is_plausible_emergence`；重写 `_select_emergence_seed_words`、`recall_idle_prompt`、`emergence_fallback`、`_extract_script`、`_tokenize`；扩展 `ACTION_WORDS` 叠词。 |
| `engine_v2/engines/turn_based_engine.py` | `__init__` 增加 `_emergence_min_interval`、`_last_emergence_text`、`_last_emergence_time`；增强 `_is_valid_emergence`；重写 `_emergence_loop` 增加最小间隔、反重复、fallback 校验。 |
| `engine_v2/utils/memory_matrix.py` | 从父仓库拷贝进 engine_v2，使 engine_v2 可作为独立仓库运行。 |

### 8. 移除系统占位符"用户"（后续补充）

实测发现圆宝会把 `"用户"` 这个系统占位符直接念出来（如 `玩玩具要用户呀`）。
`"用户"` 是内部用来指代人的占位词，不应该被幼儿当作具体人物学习或输出。
已从 `AGENT_WORDS` 中移除，并新增回归测试 `test_user_placeholder_not_spoken` 确保：
- 输入中出现 `"用户"` 时不会被抽取为 agent；
- 涌现 prompt 和模板回退中均不含 `"用户"`。

### 9. 优化 Phase 3 人工验收中发现的问题（后续补充）

人工验收日志显示，常规回复仍存在过度碎片化（如 `叠…高…高…`、`汪…汪…狗…`）和回声式回复。

已做优化：
- **重写 `_build_system_prompt`**：按阶段给出明确长度指导，
  - Stage 1：一两个字或叠词；
  - Stage 2：2-5 字电报句；
  - Stage 3：4-10 字小短句。
- **调整记忆节提示**：从“用一两个字呼应”改为“自然地回应，可以提到它们，但不要逐字重复用户原句，不要一条条列举”。
- **增加反碎片化约束**：明确要求不要用“…”把每个字隔开，要给出自己的回应。
- **`clean_for_speech` 移除省略号**：清理 `…` 和 `...`，防止 LLM 生成字…字…字形式的输出。
- **文本模式涌现空闲阈值延长**：新增 `_text_mode` 与 `_text_mode_emergence_multiplier`（默认 3 倍），文本输入时涌现空闲阈值延长，减少用户打字被打断的情况。

## 修改的文件

| 文件 | 修改内容 |
|------|---------|
| `engine_v2/modules/memory_matrix.py` | 增加 `_SAFE_EMERGENCE_SEEDS`、`_ANIMATE_ONLY_ACTIONS`、`_split_merged_token`、`_is_plausible_emergence_script`、`_is_plausible_emergence`；重写 `_select_emergence_seed_words`、`recall_idle_prompt`、`emergence_fallback`、`_extract_script`、`_tokenize`；扩展 `ACTION_WORDS` 叠词；从 `AGENT_WORDS` 移除 `"用户"`。 |
| `engine_v2/engines/turn_based_engine.py` | `__init__` 增加 `_emergence_min_interval`、`_last_emergence_text`、`_last_emergence_time`、`_text_mode`、`_text_mode_emergence_multiplier`；增强 `_is_valid_emergence`；重写 `_emergence_loop` 增加最小间隔、反重复、fallback 校验、文本模式阈值延长；重写 `_build_system_prompt` 优化阶段化回复长度与记忆使用；`clean_for_speech` 移除省略号；`run_interaction` 设置文本模式标志。 |
| `engine_v2/utils/memory_matrix.py` | 从父仓库拷贝进 engine_v2，使 engine_v2 可作为独立仓库运行。 |
| `engine_v2/tests/acceptance/phase03_smoke_test.py` | 新增 `test_user_placeholder_not_spoken` 回归测试。 |

## 结果/验证

- `python tests/acceptance/phase03_smoke_test.py`：通过（含新增回归测试）。
- `python tests/acceptance/phase00_smoke_test.py`、`phase01_smoke_test.py`、`phase02_smoke_test.py`：全部通过。
- 对日志中的坏 case 校验：
  - `太阳吃吃用户呀`：拒绝 ✅
  - `太阳开开用户呀`：拒绝 ✅
  - `用户笑太阳呀`：通过（合理：用户笑太阳）✅
  - `太阳哭哭用户抱抱`：仍可能通过（视为两个电报子事件的拼接，已知边缘 case）。
- `"用户"` 不再出现在涌现 prompt 与模板回退中 ✅

## 待办/遗留

- [ ] 考虑把 `太阳哭哭用户抱抱` 这类多事件拼接也纳入拒绝策略，但需避免误伤 prompt 示例 `妈妈不哭哭圆宝抱抱`。
- [ ] 后续可让 LLM 对未知词汇做动态 slot 标注，减少硬编码 slot 词表的维护成本。
- [x] 整理 `.gitignore` 并移除已误提交的 `__pycache__`。
