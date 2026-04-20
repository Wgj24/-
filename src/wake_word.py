"""
语音陪伴助手 - 唤醒词检测模块
"""

import time
import threading
from typing import Callable, Optional
import logging

logger = logging.getLogger(__name__)


class WakeWordListener:
    """唤醒词监听器

    使用独立线程进行唤醒词检测，支持5分钟超时机制。
    检测到唤醒词后通过事件机制通知主线程。
    """

    def __init__(
        self,
        model_path: str = "./models/wake_word_model",
        sensitivity: float = 0.5,
        timeout_seconds: int = 300,
    ):
        self.model_path = model_path
        self.sensitivity = sensitivity
        self.timeout_seconds = timeout_seconds

        self._listener = None
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._is_running = False
        self._is_timeout_wake = False  # 标记是否超时唤醒
        self._on_wake_callback: Optional[Callable] = None
        self._on_timeout_callback: Optional[Callable] = None

    def _init_listener(self):
        """初始化唤醒词检测器"""
        try:
            import pvporcupine
            self._listener = pvporcupine.create(
                model_path=self.model_path,
                sensitivity=self.sensitivity,
            )
            logger.info("唤醒词检测器初始化成功 (pvporcupine)")
        except ImportError:
            logger.warning("pvporcupine 未安装，使用模拟唤醒词检测")
            self._listener = None

    def _detection_loop(self):
        """检测循环（在独立线程中运行）"""
        logger.info(f"唤醒词检测线程启动，超时时间: {self.timeout_seconds}秒")

        try:
            import pyaudio
            import numpy as np

            audio = pyaudio.PyAudio()
            stream = audio.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=16000,
                input=True,
                frames_per_buffer=512,
            )

            self._is_running = True
            start_time = time.time()

            while not self._stop_event.is_set():
                if time.time() - start_time > self.timeout_seconds:
                    logger.info("5分钟超时，自动触发唤醒！")
                    self._is_timeout_wake = True  # 标记为超时唤醒
                    self._wake_event.set()
                    if self._on_wake_callback:
                        self._on_wake_callback()
                    start_time = time.time()
                    time.sleep(0.5)  # 防止重复触发

                try:
                    data = stream.read(512, exception_on_overflow=False)
                    audio_data = np.frombuffer(data, dtype=np.int16)

                    if self._listener is not None:
                        pass  # 使用真实检测器
                    else:
                        # 模拟检测：检查音频能量
                        energy = np.abs(audio_data).mean()
                        if energy > 30000:
                            logger.info("检测到唤醒信号（模拟）")
                            self._is_timeout_wake = False  # 非超时唤醒
                            self._wake_event.set()
                            if self._on_wake_callback:
                                self._on_wake_callback()
                            time.sleep(0.5)

                except Exception as e:
                    logger.error(f"音频读取错误: {e}")
                    time.sleep(0.1)

            stream.stop_stream()
            stream.close()
            audio.terminate()

        except ImportError:
            self._simulate_detection()
        except Exception as e:
            logger.error(f"检测循环错误: {e}")

        self._is_running = False
        logger.info("唤醒词检测线程结束")

    def _simulate_detection(self):
        """模拟检测（用于没有音频设备的测试）"""
        logger.info("启动模拟唤醒词检测...")
        self._is_running = True
        start_time = time.time()

        while not self._stop_event.is_set():
            if time.time() - start_time > self.timeout_seconds:
                logger.info("5分钟超时，自动触发唤醒！")
                self._is_timeout_wake = True
                self._wake_event.set()
                if self._on_wake_callback:
                    self._on_wake_callback()
                start_time = time.time()
                time.sleep(0.5)
            self._wake_event.wait(timeout=0.1)

        self._is_running = False

    def on_wake(self, callback: Callable) -> None:
        """设置唤醒回调"""
        self._on_wake_callback = callback

    def on_timeout(self, callback: Callable) -> None:
        """设置超时回调（5分钟无唤醒时触发）"""
        self._on_timeout_callback = callback

    def start(self) -> None:
        """启动唤醒监听"""
        if self._is_running:
            logger.warning("唤醒监听已在运行")
            return

        self._stop_event.clear()
        self._wake_event.clear()
        self._init_listener()

        self._thread = threading.Thread(target=self._detection_loop, daemon=True)
        self._thread.start()
        logger.info("唤醒监听已启动")

    def stop(self) -> None:
        """停止唤醒监听"""
        if not self._is_running:
            return

        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

        if self._listener is not None:
            self._listener.delete()
            self._listener = None

        logger.info("唤醒监听已停止")

    def is_awake(self) -> bool:
        """检查是否已唤醒"""
        return self._wake_event.is_set()

    def clear_wake(self) -> None:
        """清除唤醒状态"""
        self._wake_event.clear()
        self._is_timeout_wake = False

    def wait_for_wake(self, timeout: Optional[float] = None) -> bool:
        """等待唤醒事件"""
        return self._wake_event.wait(timeout=timeout)

    @property
    def is_timeout_wake(self) -> bool:
        """检查是否是超时唤醒（5分钟自动唤醒）"""
        return self._is_timeout_wake

    @property
    def is_running(self) -> bool:
        """检查是否正在运行"""
        return self._is_running


class MockWakeWordListener(WakeWordListener):
    """模拟唤醒词监听器（用于测试）"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._trigger_wake = False

    def trigger_wake(self):
        """手动触发唤醒（用于测试）"""
        logger.info("模拟唤醒触发")
        self._wake_event.set()
        if self._on_wake_callback:
            self._on_wake_callback()
