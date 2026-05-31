# rtcaudio - 火山引擎 LLM 托管婴儿语言学习系统

## 架构

```
用户语音 → 火山引擎 ASR → 火山引擎 LLM（托管 t 的 system 功能）
                                           ↓
                                      Tool Calling
                                           ↓
                                    Viking 记忆库
                                           ↓
                                   火山引擎 TTS → 用户听到
```

## 核心特点

- **火山引擎 LLM 托管**：t 的所有 system 功能（XP系统、双轨记忆、涌现等）全部由火山引擎 LLM 通过 prompt 托管
- **Viking Tool Calling**：通过 tool calling 接口让 LLM 操作记忆库
- **删除本地复杂逻辑**：不再有本地 `syntactic_fragmenter.py`、`emergence_scheduler.py` 等文件

## 与 t 的本质区别

| 维度 | t 目录 | rtcaudio |
|------|--------|----------|
| XP 系统 | 本地 Python | **火山引擎 LLM** |
| 双轨记忆 | 本地代码 | **火山引擎 LLM + Viking** |
| 涌现生成 | 本地代码 | **火山引擎 LLM** |
| 分词 | 本地 jieba | **火山引擎 LLM** |
| 破碎逻辑 | 本地 Python | **火山引擎 LLM** |

## 核心文件

```
rtcaudio/
├── webui.py                        # WebUI + LLM 客户端
├── prompts/
│   └── system_prompt_for_llm.txt  # LLM system prompt（包含 t 的所有功能）
├── tools/
│   └── viking_tools.py            # Viking Tool Calling 接口
└── config/
    └── rpg_matrix_config.json      # 本地 XP 状态备份
```

## 配置

编辑 `config/config.json`：

```json
{
  "viking": {
    "api_key": "your-viking-api-key",
    "collection_name": "Memory_for_Yuanbao"
  },
  "rtc": {
    "rtc_server": "http://localhost:3001",
    "app_id": "your-app-id",
    "scene_id": "Custom"
  }
}
```

## 运行

```bash
# 1. 启动 RTCVoiceServer（需要先配置火山引擎服务）
python rtcVoiceServer/RTCVoiceServer.py

# 2. 启动 rtcaudio WebUI
python webui.py
```

## System Prompt 核心内容

LLM 收到以下功能描述：

1. **三阶段发育规则**：阶段1（0-99 XP）、阶段2（100-399 XP）、阶段3（400+ XP）
2. **XP 分配规则**：显性教学 10%情感/90%认知，隐性旁听 30%情感/70%认知
3. **双轨记忆**：显性词汇 + 隐性旁听
4. **涌现机制**：阶段2+随机触发
5. **Tool Calling**：操作 Viking 记忆库的接口

## Tool Calling 接口

| Tool | 功能 |
|------|------|
| `tool_save_explicit_word` | 保存显性词汇 |
| `tool_save_implicit_text` | 保存隐性旁听 |
| `tool_get_recent_memories` | 获取最近记忆 |
| `tool_get_high_frequency_words` | 获取高频词汇 |
| `tool_get_rpg_status` | 获取 RPG 状态 |
| `tool_allocate_xp` | 分配经验值 |

## 仓库

https://github.com/RL2-companion-robot/Interaction_Version_Management/tree/rtc_version
