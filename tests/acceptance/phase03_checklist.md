# Phase 3 验收清单

## 目标

验证 `engine_v2/` 已实现双轨记忆矩阵与自发性涌现调度器：

- 工作记忆：最近 N 轮对话上下文。
- 长时记忆：跨会话持久化的显/隐性记忆。
- 记忆分支等级影响长时记忆的开关、召回数量和 idle 涌现能力。
- 记忆召回会注入 system prompt，影响圆宝回复。
- 可选的 `--emergence` 能在空闲时主动发声。

## 自测项（开发侧）

- [ ] `modules/memory_matrix.py` 实现 `MemoryMatrix` 门面与 local provider
- [ ] `TurnBasedEngine` 在 `start/stop` 时加载/保存记忆
- [ ] `respond_to()` 在 LLM 前召回记忆、回复后写入记忆
- [ ] `_build_system_prompt()` 支持注入 "你记得：" 记忆节
- [ ] `send_text()` 将自发言语写入记忆
- [ ] 工作记忆长度可配置（`memory.working_turns`）
- [ ] 涌现调度器线程受 `_responding` 保护，不会打断用户回合
- [ ] `main.py` 支持 `--emergence` 参数（默认关闭）
- [ ] 记忆数据独立保存，不混入 `save_configs/xp_state.json`
- [ ] Phase 3 冒烟测试通过

## 快速体验模式

使用 `--fast-growth` 可快速把记忆分支升到 Lv.2/Lv.3：

```bash
python main.py --reset-xp --fast-growth
```

使用 `--emergence` 开启空闲涌现（推荐和 `--fast-growth` 一起用）：

```bash
python main.py --reset-xp --fast-growth --emergence
```

## 人工验收场景

### 场景 A：教一个新词，稍后被复用

1. 运行 `python main.py --reset-xp --fast-growth`
2. 输入：`叫爸爸`
3. 继续多轮对话，让记忆分支升到 Lv.2（通常 1-2 轮显/隐性输入即可）
4. 输入：`爸爸`
5. 期望：
   - 终端显示 `🧠 召回记忆: X 条`
   - 召回内容以 slot/脚本形式呈现，例如 `圆宝知道：爸爸叫。` 或 `你教过圆宝人物：爸爸。`
   - **不应再出现** `圆宝觉得 “XX” 和 “～” 是一起的` 这类标点噪声
   - 圆宝回复自然呼应 “爸爸”，而不是原句鹦鹉学舌

### 场景 B：旁听内容进入隐性记忆

1. 继续对话
2. 输入：`妈妈抱玩具`
3. 期望：
   - 识别为对应模态流
   - `save_configs/memory_scripts.json` 出现事件脚本：`{"agent": "妈妈", "action": "抱", "object": "玩具", ...}`
   - 后续提到“妈妈”或“抱”时能召回脚本记忆

### 场景 C：状态持久

1. 输入：`退出`
2. 重新运行 `python main.py --fast-growth`
3. 输入：`爸爸`
4. 期望：仍然能召回 `你教过圆宝人物：爸爸` 或相关脚本

### 场景 D：涌现调度器（可选）

1. 运行 `python main.py --reset-xp --fast-growth --emergence`
2. 先进行 3-4 轮对话，让记忆分支升到 Lv.3
3. 停止输入，等待约 10 秒
4. 期望：
   - 终端打印 `[TurnBasedEngine] ✨ 涌现触发`
   - 圆宝主动说一句 **8 字以内、含动作动词** 的婴儿电报句，例如 `妈妈抱呀`、`吃糖糖啦`
   - 如果 LLM 输出胡说（如 “之水回”），应看到回退到模板，例如 `[TurnBasedEngine] LLM 涌现不合约束，回退到模板: ...`
   - 涌现不会在你正在输入/回复时发生

### 场景 E：记忆数据不污染 XP 状态

1. 验收后打开 `save_configs/xp_state.json`
2. 期望：只有 `stage`, `total_xp`, `branches` 等成长字段，没有 `explicit_memory` / `implicit_memory` / `scripts` 大对象

### 场景 F：不同阶段的涌现长度

1. 在 `--fast-growth` 下升到不同阶段后开启 `--emergence`
2. 期望：
   - 阶段 1：单字/叠字涌现，最多 2 字
   - 阶段 2：两词电报句，最多 4 字
   - 阶段 3：多词电报句，最多 8 字
   （当前实现主要面向阶段 3 约束，阶段 1/2 会自然更短，因为记忆内容少）

## 验收结果

- 验收时间：
- 验收人：
- 是否通过：
- 遗留问题：
