"""
语音陪伴助手 - 音频处理模块
"""

import io
import wave
from typing import Generator, Optional
import logging

logger = logging.getLogger(__name__)


class AudioRecorder:
    """音频录制器"""

    def __init__(
        self,
        sample_rate: int = 16000,
        channels: int = 1,
        chunk_size: int = 1024,
        record_timeout: int = 60,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.chunk_size = chunk_size
        self.record_timeout = record_timeout
        self._stream = None
        self._audio = None
        self._is_recording = False

    def _init_audio(self):
        """初始化音频设备"""
        try:
            import pyaudio

            self._audio = pyaudio.PyAudio()
            self._stream = self._audio.open(
                format=pyaudio.paInt16,
                channels=self.channels,
                rate=self.sample_rate,
                input=True,
                frames_per_buffer=self.chunk_size,
            )
            logger.info(f"音频设备初始化成功: {self.sample_rate}Hz, {self.channels}通道")
        except ImportError:
            logger.warning("pyaudio 未安装，音频功能将不可用")
            self._audio = None
            self._stream = None
        except Exception as e:
            logger.error(f"音频设备初始化失败: {e}")
            self._audio = None
            self._stream = None

    def start_recording(self) -> None:
        """开始录音"""
        if self._is_recording:
            logger.warning("已经在录音中")
            return

        if self._audio is None:
            self._init_audio()

        if self._stream is None:
            raise RuntimeError("音频设备不可用")

        self._is_recording = True
        logger.info("开始录音...")

    def stop_recording(self) -> Optional[bytes]:
        """停止录音并返回 WAV 格式的音频数据"""
        if not self._is_recording:
            logger.warning("当前不在录音状态")
            return None

        self._is_recording = False

        # 收集所有音频帧
        frames = []
        try:
            while self._stream.is_active():
                data = self._stream.read(self.chunk_size, exception_on_overflow=False)
                frames.append(data)
        except Exception as e:
            logger.error(f"读取音频数据时出错: {e}")

        logger.info(f"录音结束，共采集 {len(frames)} 帧")

        # 转换为 WAV 格式
        if frames:
            wav_buffer = io.BytesIO()
            with wave.open(wav_buffer, "wb") as wf:
                wf.setnchannels(self.channels)
                wf.setsampwidth(2)  # 16-bit audio
                wf.setframerate(self.sample_rate)
                wf.writeframes(b"".join(frames))
            return wav_buffer.getvalue()

        return None

    def get_audio_stream(self) -> Generator[bytes, None, None]:
        """获取音频流生成器"""
        if self._stream is None:
            self._init_audio()

        if self._stream is None:
            return

        self._is_recording = True
        logger.info("开始音频流采集...")

        try:
            while self._is_recording and self._stream.is_active():
                data = self._stream.read(self.chunk_size, exception_on_overflow=False)
                yield data
        except Exception as e:
            logger.error(f"音频流采集出错: {e}")

    def stop(self):
        """停止音频设备"""
        self._is_recording = False
        if self._stream:
            self._stream.stop_stream()
            self._stream.close()
            self._stream = None
        if self._audio:
            self._audio.terminate()
            self._audio = None
        logger.info("音频设备已关闭")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()
