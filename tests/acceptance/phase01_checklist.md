# Phase 1 验收清单

## 目标
验证 `engine_v2/` 支持语音输入，完成 **语音 → ASR → LLM → TTS → 播放** 的实时对话闭环。

## 自测项（开发侧）

- [x] `modules/audio_backend.py` 实现 `AudioBackend` 抽象 + `SoundDeviceBackend`
- [x] `modules/voice_input.py` 实现 `StreamingVoiceInput`（回调式采集 + Google ASR）
- [x] `TextVoiceInput` 兜底可用
- [x] `TurnBasedEngine` 支持 `use_voice=True/False`
- [x] `main.py` 支持 `--voice` 和 `--voice-provider` 参数
- [x] Phase 0/1 冒烟测试均通过

## 人工验收场景（用户侧）

### 场景 A：语音模式启动
1. 运行 `python main.py --voice`
2. 听到欢迎语
3. 对着麦克风说：`你好`，说完后保持 1 秒静音
4. 期望：圆宝用中文语音回复，延迟在可接受范围内（约 2-5 秒）

### 场景 B：文本模式仍可用
1. 运行 `python main.py`（不加 --voice）
2. 输入：`你好`
3. 期望：圆宝用中文语音回复，与 Phase 0 体验一致

### 场景 C：语音多轮对话
1. 运行 `python main.py --voice`
2. 说：`你会唱歌吗？`，说完保持 1 秒静音
3. 听到回复后，继续说：`今天天气怎么样？`
4. 期望：圆宝能分别回应，对话连贯

### 场景 D：无麦克风环境测试
1. 运行 `python main.py --voice --voice-provider text`
2. 按提示输入语音内容
3. 期望：圆宝能回复

### 场景 D：退出
1. 文本模式下输入：`退出`
2. 语音模式下说：`退出`（或按 Ctrl+C）
3. 期望：程序正常结束

## 验收结果

- 验收时间：
- 验收人：
- 是否通过：
- 遗留问题：
