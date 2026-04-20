"""
语音陪伴助手 - 配置管理模块
"""

import os
import yaml
from typing import Any, Dict, Optional
from dataclasses import dataclass, field


def _get_env(key: str, default: str = "") -> str:
    """从环境变量获取值"""
    return os.environ.get(key, default)


@dataclass
class AppConfig:
    name: str = "语音陪伴助手"
    version: str = "1.0.0"


@dataclass
class WakeWordConfig:
    model_path: str = "./models/wake_word_model"
    sensitivity: float = 0.5
    timeout_seconds: int = 300


@dataclass
class AudioConfig:
    sample_rate: int = 16000
    channels: int = 1
    chunk_size: int = 1024
    record_timeout: int = 60


@dataclass
class STTConfig:
    model: str = "base"
    language: str = "zh"
    device: str = "auto"


@dataclass
class LLMConfig:
    """语言模型配置

    支持从环境变量读取 API Key：
    - OPENAI_API_KEY
    - ANTHROPIC_API_KEY
    - API_KEY (通用)

    或直接在配置文件中填写 api_key 字段
    """
    provider: str = "anthropic"
    api_key: str = ""
    base_url: str = "https://api.minimax.chat/v1"
    model: str = "MiniMax"
    stream: bool = True
    max_tokens: int = 2000
    temperature: float = 0.7

    def get_api_key(self) -> str:
        """获取 API Key（优先环境变量）"""
        # 优先使用配置文件中填写的
        if self.api_key:
            return self.api_key

        # 其次使用环境变量
        if self.provider == "openai":
            key = _get_env("OPENAI_API_KEY")
            if key:
                return key

        if self.provider in ("anthropic", "minimax"):
            key = _get_env("ANTHROPIC_API_KEY")
            if key:
                return key
            key = _get_env("MINIMAX_API_KEY")
            if key:
                return key

        # 通用环境变量
        return _get_env("API_KEY")


@dataclass
class TTSConfig:
    """TTS 配置 - 文本转语音

    支持 MiniMax TTS、OpenAI TTS、Azure TTS
    """
    enabled: bool = True
    provider: str = "minimax"
    api_key: str = ""
    base_url: str = "https://api.minimaxi.com"
    model: str = "speech-02-hd"
    voice_id: str = "female_tianmei"
    speed: float = 1.0
    volume: float = 1.0
    pitch: int = 0
    output_format: str = "mp3"

    def get_api_key(self) -> str:
        """获取 API Key（优先环境变量）"""
        if self.api_key:
            return self.api_key
        return _get_env("MINIMAX_API_KEY", _get_env("TTS_API_KEY", _get_env("API_KEY", "")))


@dataclass
class VisionConfig:
    """视觉模型配置

    用于图像理解、视觉问答等场景
    """
    enabled: bool = False
    provider: str = "minimax"
    api_key: str = ""
    base_url: str = "https://api.minimaxi.com"
    model: str = "vlm"

    def get_api_key(self) -> str:
        """获取 API Key（优先环境变量）"""
        if self.api_key:
            return self.api_key

        if self.provider in ("openai", "minimax"):
            return _get_env("OPENAI_API_KEY", _get_env("MINIMAX_API_KEY", _get_env("VISION_API_KEY", "")))

        if self.provider == "anthropic":
            return _get_env("ANTHROPIC_API_KEY", "")

        return _get_env("API_KEY")


@dataclass
class LoggingConfig:
    level: str = "INFO"
    file: str = "./logs/app.log"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


@dataclass
class Config:
    app: AppConfig = field(default_factory=AppConfig)
    wake_word: WakeWordConfig = field(default_factory=WakeWordConfig)
    audio: AudioConfig = field(default_factory=AudioConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Config":
        """从字典创建配置对象"""
        return cls(
            app=AppConfig(**data.get("app", {})),
            wake_word=WakeWordConfig(**data.get("wake_word", {})),
            audio=AudioConfig(**data.get("audio", {})),
            stt=STTConfig(**data.get("stt", {})),
            llm=LLMConfig(**data.get("llm", {})),
            tts=TTSConfig(**data.get("tts", {})),
            vision=VisionConfig(**data.get("vision", {})),
            logging=LoggingConfig(**data.get("logging", {})),
        )


class ConfigManager:
    """配置管理器"""

    _instance: Optional["ConfigManager"] = None
    _config: Optional[Config] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def load(self, config_path: str = "config/config.yaml") -> Config:
        """加载配置文件"""
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"配置文件不存在: {config_path}")

        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        self._config = Config.from_dict(data)
        return self._config

    @property
    def config(self) -> Config:
        """获取配置对象"""
        if self._config is None:
            raise RuntimeError("配置未加载，请先调用 load() 方法")
        return self._config

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项（支持点号分隔的路径，如 'llm.model'）"""
        if self._config is None:
            return default

        keys = key.split(".")
        value = self._config
        for k in keys:
            if hasattr(value, k):
                value = getattr(value, k)
            else:
                return default
        return value


# 全局配置管理器实例
config_manager = ConfigManager()


def get_config() -> Config:
    """获取当前配置"""
    return config_manager.config
