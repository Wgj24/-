"""
语音陪伴助手 - 语音识别模块 (STT)
"""

import io
import wave
from typing import Optional
import logging
import numpy as np

logger = logging.getLogger(__name__)


class STTService:
    """语音识别服务

    使用 Whisper 模型进行本地语音识别。
    """

    def __init__(
        self,
        model: str = "base",
        language: str = "zh",
        device: str = "auto",
    ):
        self.model_name = model
        self.language = language
        self.device = device
        self._model = None

    def _load_model(self):
        """加载 Whisper 模型"""
        if self._model is not None:
            return

        try:
            import whisper
            self._model = whisper.load_model(self.model_name, device=self.device)
            logger.info(f"Whisper 模型加载成功: {self.model_name}, 设备: {self.device}")
        except ImportError:
            logger.error("whisper 未安装，请运行: pip install openai-whisper")
            raise RuntimeError("Whisper 模型未安装")
        except Exception as e:
            logger.error(f"Whisper 模型加载失败: {e}")
            raise

    def recognize(self, audio_data: bytes) -> str:
        """识别音频数据并返回文本

        Args:
            audio_data: WAV 格式的音频数据

        Returns:
            识别出的文本内容
        """
        self._load_model()

        try:
            # 将 bytes 转换为 whisper 可用的格式
            audio_buffer = io.BytesIO(audio_data)

            # 解析 WAV 文件获取音频数据
            with wave.open(audio_buffer, "rb") as wf:
                # Whisper 需要 16kHz 采样率
                sample_rate = wf.getframerate()
                frames = wf.readframes(wf.getnframes())

            import numpy as np
            audio_np = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0

            # 如果采样率不是 16kHz，需要重采样
            if sample_rate != 16000:
                logger.warning(f"音频采样率 {sample_rate}Hz 不是 16kHz，将进行重采样")
                audio_np = self._resample(audio_np, sample_rate, 16000)

            # 执行识别
            result = self._model.transcribe(
                audio_np,
                language=self.language,
                fp16=self.device == "cuda",
            )

            text = result["text"].strip()
            logger.info(f"语音识别结果: {text}")
            return text

        except Exception as e:
            logger.error(f"语音识别失败: {e}")
            return ""

    def _resample(self, audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
        """重采样音频"""
        try:
            import librosa
            return librosa.resample(audio, orig_sr=orig_sr, target_sr=target_sr)
        except ImportError:
            logger.warning("librosa 未安装，无法重采样")
            return audio

    def recognize_from_file(self, file_path: str) -> str:
        """从音频文件识别

        Args:
            file_path: 音频文件路径

        Returns:
            识别出的文本内容
        """
        try:
            with open(file_path, "rb") as f:
                audio_data = f.read()
            return self.recognize(audio_data)
        except Exception as e:
            logger.error(f"读取音频文件失败: {e}")
            return ""
