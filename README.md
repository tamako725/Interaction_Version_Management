# rtcaudio - 婴儿语言学习托管系统

基于 Viking 云端 AI 托管的婴儿语言学习系统，模拟从"非语义拟声期"到"全能表达期"的语言发育过程。

## 核心特性

- **Viking AI 托管**：记忆管理、分词、词汇提取全部交给 Viking 云端 AI 处理
- **双轨记忆系统**：显性教学 + 隐性旁听双模式学习
- **多阶段发育**：三阶段渐进式语言发育
- **自主涌现**：基于记忆库词汇共现的惊喜句子生成
- **全程麦克风监听**：用户说话自动打断当前播放

## 与 t 目录的区别

| 维度 | t 目录 | rtcaudio |
|------|--------|----------|
| 管理方式 | 本地代码自己管理 | **Viking AI 云端托管** |
| 分词 | 本地 jieba | Viking AI 自动 |
| 记忆提取 | 本地代码逻辑 | Viking AI 自动 |
| 状态存储 | 本地 JSON 文件 | Viking 云端 |

## 安装

```bash
cd rtcaudio
pip install -r requirements.txt
```

## 配置

编辑 `config/config.json`，填入必要的 API Key：

```json
{
  "viking": {
    "api_key": "your-viking-api-key",
    "collection_name": "Memory_for_Yuanbao"
  },
  "dashscope": {
    "api_key": "your-dashscope-api-key"
  }
}
```

## 运行

```bash
python webui.py
```

启动后选择存档开始测试：

```
==================================================
📂 选择测试存档
==================================================
  1. stage1 (说话XP: 0)
  2. stage2 (说话XP: 150)
  3. stage3 (说话XP: 250)
  4. stage4 (说话XP: 450)
  5. emotion_full (情感满级)
  6. cognition_full (认知满级)
请选择存档 (1-6):
```

## 发育阶段

| 阶段 | XP 范围 | 名称 | 能力 |
|------|---------|------|------|
| 1 | 0-99 | 非语义拟声期 | 只播放情绪音频 |
| 2 | 100-399 | 语言学语期 | 鹦鹉学舌 + 双轨记忆 |
| 3 | 400+ | 全能表达期 | 完整说话 + 自主涌现 |

## 使用方式

| 用户输入 | 系统行为 |
|----------|----------|
| `和说我黄河之水天上来` | 显性教学 → TTS 说话 |
| `谢谢你` | 隐性旁听 → 随机模仿 |
| （唱歌） | 跟唱变声（待实现） |

## 项目结构

```
rtcaudio/
├── webui.py                    # WebUI + 音频线程
├── main.py                     # RTCAudioSystem 主类
├── emergence_scheduler.py      # 自主涌现调度器
├── syntactic_fragmenter.py      # 语法破碎器
├── memory/
│   └── viking_client.py       # Viking 云端记忆客户端
├── config/
│   └── saves/                  # 多阶段存档
└── requirements.txt
```

## 仓库

代码托管于 GitHub 分支：`rtc_version`

https://github.com/RL2-companion-robot/Interaction_Version_Management/tree/rtc_version

## 待完成

- [ ] 唱歌跟唱功能集成
- [ ] 变声效果情感自适应
- [ ] GitHub Actions 自动部署
