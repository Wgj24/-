# 语音陪伴助手 - 开发文档

## 项目概述

这是一个基于本地唤醒词检测的语音陪伴助手，采用"休眠-唤醒"模式以降低功耗。助手在大部分时间处于休眠状态，仅当检测到唤醒词时才会被激活工作。

## 系统架构

### 核心组件

1. **配置管理模块 (Config)** - 管理系统配置和参数
2. **日志模块 (Logger)** - 统一日志管理
3. **唤醒监听模块 (WakeWord)** - 本地唤醒词检测，支持5分钟自动唤醒
4. **语音处理模块 (Audio)** - 音频采集和语音识别
5. **语音合成模块 (TTS)** - 文本转语音，MiniMax TTS
6. **截图模块 (Screenshot)** - 全屏截图，保存到 records 文件夹
7. **视觉模型模块 (Vision)** - 图像内容分析（VLM）
8. **LLM服务模块 (LLM)** - 大语言模型流式响应
9. **主控制器 (Controller)** - 协调各模块工作

### 技术栈

- **编程语言**: Python 3.8+
- **语音识别**: Whisper (本地) 或 云端ASR
- **LLM**: 支持流式输出的模型 (如 GPT-4、Claude、本地LLM)
- **唤醒词检测**: Precise/Porcupine 或类似方案
- **音频处理**: PyAudio / Sounddevice

## 功能流程

### 1. 初始化阶段

```
开始 → 系统初始化 → 加载配置 → 加载模型 → 创建唤醒监听模块 → 启动应用主循环
```

**实现要点**:
- [ ] 加载配置文件 (config.yaml)
- [ ] 初始化日志系统
- [ ] 加载语音识别模型 (Whisper)
- [ ] 加载LLM模型/配置API
- [ ] 初始化唤醒词检测器
- [ ] 预热音频设备

### 2. 休眠检测循环 (5分钟循环)

```
启动唤醒线程 → 休眠状态 → 检测唤醒词 → [否] → 休眠中 → 循环检测
                                                    ↓
                                                  [是]
                                                    ↓
                                              唤醒成功 → 发送信号唤醒主线程
```

**实现要点**:
- [ ] 在独立线程中运行唤醒词检测
- [ ] 支持5分钟超时后进入深度休眠
- [ ] 唤醒成功时通过事件机制通知主线程
- [ ] 支持手动唤醒（按键等）

### 3. 唤醒后工作流程

有两种工作模式：

#### 模式 A：自动唤醒（5分钟定时）
```
5分钟超时 → 截图 → 保存到 records/ → VLM分析 → LLM处理 → TTS播报
```

#### 模式 B：语音唤醒（手动）
```
唤醒词检测 → 开始录音 → 采集音频流 → 调用语音识别 → 获取识别结果
                                                                        ↓
发送LLM ← 流式返回LLM响应 ← [LLM处理] ←──────────────────────────────┘
                                                                        ↓
                                                                    TTS播报
```

**实现要点**:
- [x] 截图模块：全屏截图，保存到 records 文件夹
- [x] 视觉模型：分析截图内容
- [x] 录音开始/结束控制
- [x] 实时音频流采集
- [x] 语音识别 (STT)
- [x] LLM流式调用
- [x] TTS流式播报

## 目录结构

```
voice_companion/
├── config/
│   └── config.yaml          # 配置文件
├── src/
│   ├── __init__.py
│   ├── main.py              # 主入口
│   ├── config.py            # 配置管理
│   ├── logger.py            # 日志系统
│   ├── wake_word.py         # 唤醒词检测（支持5分钟自动唤醒）
│   ├── audio.py             # 音频处理
│   ├── stt.py               # 语音识别
│   ├── tts.py               # 文本转语音
│   ├── screenshot.py        # 截图 + 视觉分析
│   ├── llm.py               # LLM服务
│   └── controller.py        # 主控制器
├── records/                  # 截图保存目录
├── logs/                    # 日志目录
├── docs/                    # 开发文档
├── requirements.txt         # 依赖
└── README.md
```

## 配置项说明

### config.yaml 结构

```yaml
app:
  name: "语音陪伴助手"
  version: "1.0.0"

wake_word:
  model_path: "./models/wake_word_model"
  sensitivity: 0.5
  timeout_seconds: 300  # 5分钟

audio:
  sample_rate: 16000
  channels: 1
  chunk_size: 1024

stt:
  model: "base"  # whisper model size
  language: "zh"

llm:
  provider: "openai"  # openai/anthropic/local
  api_key: ""
  model: "gpt-4"
  stream: true

logging:
  level: "INFO"
  file: "./logs/app.log"
```

## 接口定义

### WakeWordListener

```python
class WakeWordListener:
    def start(self) -> None:
        """启动唤醒监听"""

    def stop(self) -> None:
        """停止唤醒监听"""

    def is_awake(self) -> bool:
        """检查是否已唤醒"""

    def on_wake(self, callback: Callable) -> None:
        """设置唤醒回调"""
```

### AudioRecorder

```python
class AudioRecorder:
    def start_recording(self) -> None:
        """开始录音"""

    def stop_recording(self) -> bytes:
        """停止录音并返回音频数据"""

    def get_audio_stream(self) -> Generator[bytes, None, None]:
        """获取音频流"""
```

### STTService

```python
class STTService:
    def recognize(self, audio_data: bytes) -> str:
        """识别音频并返回文本"""
```

### LLMService

```python
class LLMService:
    def chat(self, prompt: str, stream: bool = True) -> Union[str, Generator[str, None, None]]:
        """发送对话请求"""

    def chat_with_history(self, messages: List[Dict], stream: bool = True) -> Union[str, Generator[str, None, None]]:
        """带历史的对话"""
```

## 开发任务

### Phase 1: 基础框架
- [x] 创建项目结构
- [ ] 实现配置管理模块
- [ ] 实现日志系统
- [ ] 实现主控制器框架

### Phase 2: 核心模块
- [ ] 实现唤醒词检测模块
- [ ] 实现音频处理模块
- [ ] 实现语音识别模块
- [ ] 实现LLM服务模块

### Phase 3: 集成测试
- [ ] 模块集成
- [ ] 端到端测试
- [ ] 性能优化

## 注意事项

1. **功耗控制**: 休眠循环是关键，需要确保唤醒词检测足够轻量
2. **响应延迟**: 从唤醒到首次响应应该<1秒
3. **流式输出**: LLM响应必须流式输出以提供更好的用户体验
4. **错误处理**: 各模块需要完善的异常处理和重试机制
5. **配置管理**: 支持热更新配置而无需重启

## 版本历史

- v1.0.0 (2026-04-20): 初始版本，基于流程图开发
