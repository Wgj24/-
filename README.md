<<<<<<< HEAD
# -
=======
# 语音陪伴助手

基于本地唤醒词检测的语音陪伴助手，采用"休眠-唤醒"模式降低功耗。

## 功能特性

- 休眠-唤醒模式：大部分时间处于休眠状态，检测到唤醒词后激活
- 本地语音识别：使用 Whisper 模型进行语音转文字
- 流式 LLM 响应：支持 OpenAI GPT、Claude 等模型的流式输出
- 5分钟超时机制：长时间无唤醒进入深度休眠

## 项目结构

```
voice_companion/
├── config/
│   └── config.yaml          # 配置文件
├── src/
│   ├── __init__.py
│   ├── main.py              # 主入口
│   ├── config.py            # 配置管理
│   ├── logger.py            # 日志系统
│   ├── wake_word.py         # 唤醒词检测
│   ├── audio.py             # 音频处理
│   ├── stt.py               # 语音识别
│   ├── llm.py               # LLM服务
│   └── controller.py        # 主控制器
├── logs/                    # 日志目录
├── docs/                    # 开发文档
├── requirements.txt
└── README.md
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt

# 安装 Whisper (可选，用于本地语音识别)
pip install openai-whisper

# 安装 PyAudio (音频设备支持)
pip install pyaudio
```

### 2. 配置

编辑 `config/config.yaml` 配置文件，设置：

- LLM API 密钥
- 唤醒词模型路径
- 音频参数等

### 3. 运行

```bash
# 使用模拟模块运行（无真实设备）
python -m src.main --mock

# 使用真实模块运行
python -m src.main

# 指定配置文件
python -m src.main --config ./config/config.yaml
```

## 配置说明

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
  model: "base"  # whisper: tiny/base/small/medium/large
  language: "zh"

llm:
  provider: "openai"
  api_key: "your-api-key"
  model: "gpt-4"
  stream: true
```

## 开发文档

详细开发文档请参考 [docs/development_doc.md](docs/development_doc.md)

## 流程图

见 `VoiceCompanion_Flowchart.drawio.png`

## License

MIT
>>>>>>> 5dfc43d (firt version)
