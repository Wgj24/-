"""
语音陪伴助手 - TTS 文本转语音模块
"""

import io
import subprocess
import threading
from typing import Generator, Optional, Callable
import logging

logger = logging.getLogger(__name__)


class TTSService:
    """TTS 服务

    支持 MiniMax TTS、OpenAI TTS 等提供商。
    支持流式合成和播放。
    """

    def __init__(
        self,
        provider: str = "minimax",
        api_key: str = "",
        base_url: str = "",
        model: str = "speech-02-hd",
        voice_id: str = "female_tianmei",
        speed: float = 1.0,
        volume: float = 1.0,
        pitch: int = 0,
        output_format: str = "mp3",
    ):
        self.provider = provider.lower()
        self.api_key = api_key
        self.base_url = base_url.rstrip("/") if base_url else ""
        self.model = model
        self.voice_id = voice_id
        self.speed = speed
        self.volume = volume
        self.pitch = pitch
        self.output_format = output_format
        self._is_playing = False
        self._stop_event = threading.Event()

    def _get_minimax_headers(self) -> dict:
        """获取 MiniMax API 请求头"""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def synthesize(self, text: str) -> Optional[bytes]:
        """合成语音

        Args:
            text: 要转换的文本

        Returns:
            音频数据（bytes），失败返回 None
        """
        if not text:
            return None

        try:
            if self.provider == "minimax":
                return self._synthesize_minimax(text)
            elif self.provider == "openai":
                return self._synthesize_openai(text)
            else:
                logger.error(f"不支持的 TTS provider: {self.provider}")
                return None
        except Exception as e:
            logger.error(f"TTS 合成失败: {e}")
            return None

    def _synthesize_minimax(self, text: str) -> Optional[bytes]:
        """MiniMax TTS 合成"""
        import requests

        url = f"{self.base_url}/v1/t2a_v2"

        payload = {
            "model": self.model,
            "text": text,
            "voice_setting": {
                "voice_id": self.voice_id,
                "speed": self.speed,
                "volume": self.volume,
                "pitch": self.pitch,
            },
            "audio_setting": {
                "audio_format": self.output_format,
                "sample_rate": 16000,
            },
        }

        headers = self._get_minimax_headers()

        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            if 'data' in result and 'audio' in result['data']:
                # MiniMax 返回 hex 编码的音频数据
                audio_hex = result['data']['audio']
                audio_bytes = bytes.fromhex(audio_hex)
                logger.info(f"TTS 合成成功，音频大小: {len(audio_bytes)} bytes")
                return audio_bytes
            else:
                logger.error(f"MiniMax TTS 响应格式错误: {result}")
                return None
        else:
            logger.error(f"MiniMax TTS API 错误: {response.status_code} - {response.text}")
            return None

    def _synthesize_openai(self, text: str) -> Optional[bytes]:
        """OpenAI TTS 合成"""
        try:
            from openai import OpenAI
        except ImportError:
            logger.error("openai 库未安装")
            return None

        client = OpenAI(api_key=self.api_key)

        response = client.audio.speech.create(
            model=self.model,
            input=text,
            voice=self.voice_id,
            speed=self.speed,
            response_format=self.output_format,
        )

        return response.content

    def play(self, audio_data: bytes) -> None:
        """播放音频数据

        Args:
            audio_data: 音频数据
        """
        if not audio_data:
            return

        try:
            import pygame
            import os
            import io
            from datetime import datetime

            # 初始化 pygame
            if pygame.get_init() is False:
                pygame.init()
            pygame.mixer.init(frequency=16000)

            # 保存到 tts 文件夹
            tts_dir = "./tts"
            if not os.path.exists(tts_dir):
                os.makedirs(tts_dir, exist_ok=True)

            # 生成文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"tts_{timestamp}.mp3"
            filepath = os.path.join(tts_dir, filename)

            # 直接保存 mp3 文件
            with open(filepath, "wb") as f:
                f.write(audio_data)

            logger.info(f"TTS 音频已保存: {filepath}")

            try:
                # 加载并播放
                sound = pygame.mixer.Sound(filepath)
                sound.set_volume(self.volume)
                self._is_playing = True

                channel = sound.play()
                while channel.get_busy() and not self._stop_event.is_set():
                    pygame.time.Clock().tick(10)

                if not self._stop_event.is_set():
                    logger.info("TTS 播放完成")
            finally:
                # 清理文件
                try:
                    os.unlink(filepath)
                except:
                    pass

        except ImportError as e:
            logger.error(f"播放失败，缺少依赖: {e}")
            logger.info("提示: 安装 pygame 用于音频播放: pip install pygame")
        except Exception as e:
            logger.error(f"TTS 播放失败: {e}")
        finally:
            self._is_playing = False

    def play_stream(self, text: str, on_progress: Optional[Callable] = None) -> None:
        """流式合成并播放

        Args:
            text: 要转换的文本
            on_progress: 进度回调
        """
        audio_data = self.synthesize(text)
        if audio_data:
            self.play(audio_data)
            if on_progress:
                on_progress(100)

    def stop(self) -> None:
        """停止播放"""
        self._stop_event.set()
        try:
            import pygame
            pygame.mixer.stop()
        except:
            pass
        logger.info("TTS 播放已停止")

    @property
    def is_playing(self) -> bool:
        """是否正在播放"""
        return self._is_playing


class MockTTSService(TTSService):
    """模拟 TTS 服务（用于测试）"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._mock_enabled = True

    def synthesize(self, text: str) -> Optional[bytes]:
        """模拟合成"""
        if not text:
            return None

        logger.info(f"[Mock TTS] 模拟合成文本: {text[:50]}...")
        # 返回 None 表示模拟模式不真正合成
        return None

    def play(self, audio_data: bytes) -> None:
        """模拟播放"""
        logger.info("[Mock TTS] 模拟播放（无实际音频）")


class TTSPlayer:
    """TTS 播放器 - 封装常用播放逻辑"""

    def __init__(self, tts_service: TTSService):
        self.tts = tts_service
        self._thread: Optional[threading.Thread] = None

    def speak(self, text: str, blocking: bool = True) -> None:
        """说话

        Args:
            text: 要说的文本
            blocking: 是否阻塞等待播放完成
        """
        if blocking:
            self.tts.play_stream(text)
        else:
            if self._thread and self._thread.is_alive():
                logger.warning("TTS 正在播放中，等待完成...")
                self._thread.join()

            self._thread = threading.Thread(
                target=self.tts.play_stream,
                args=(text,),
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        """停止说话"""
        self.tts.stop()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1)
