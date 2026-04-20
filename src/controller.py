"""
语音陪伴助手 - 主控制器
"""

import threading
import time
from typing import Optional, List, Dict, Callable
import logging

from .wake_word import WakeWordListener, MockWakeWordListener
from .audio import AudioRecorder
from .stt import STTService
from .llm import LLMService, MockLLMService
from .tts import TTSService, MockTTSService, TTSPlayer
from .screenshot import ScreenCapture, VisionService, MockVisionService
from .config import Config

logger = logging.getLogger(__name__)


class VoiceCompanionController:
    """语音陪伴助手主控制器

    协调各模块工作，实现休眠-唤醒模式。
    """

    def __init__(self, config: Config, use_mock: bool = False):
        self.config = config
        self.use_mock = use_mock

        # 初始化各模块
        if use_mock:
            self.wake_word_listener: WakeWordListener = MockWakeWordListener(
                model_path=config.wake_word.model_path,
                sensitivity=config.wake_word.sensitivity,
                timeout_seconds=config.wake_word.timeout_seconds,
            )
            self.llm_service: LLMService = MockLLMService(
                provider=config.llm.provider,
                model=config.llm.model,
            )
        else:
            self.wake_word_listener = WakeWordListener(
                model_path=config.wake_word.model_path,
                sensitivity=config.wake_word.sensitivity,
                timeout_seconds=config.wake_word.timeout_seconds,
            )
            self.llm_service = LLMService(
                provider=config.llm.provider,
                api_key=config.llm.get_api_key(),
                base_url=config.llm.base_url,
                model=config.llm.model,
                stream=config.llm.stream,
            )

        self.audio_recorder = AudioRecorder(
            sample_rate=config.audio.sample_rate,
            channels=config.audio.channels,
            chunk_size=config.audio.chunk_size,
            record_timeout=config.audio.record_timeout,
        )

        self.stt_service = STTService(
            model=config.stt.model,
            language=config.stt.language,
            device=config.stt.device,
        )

        # TTS 模块
        if config.tts.enabled:
            if use_mock:
                self.tts_service: TTSService = MockTTSService()
            else:
                self.tts_service = TTSService(
                    provider=config.tts.provider,
                    api_key=config.tts.get_api_key(),
                    base_url=config.tts.base_url,
                    model=config.tts.model,
                    voice_id=config.tts.voice_id,
                    speed=config.tts.speed,
                    volume=config.tts.volume,
                    pitch=config.tts.pitch,
                    output_format=config.tts.output_format,
                )
            self.tts_player = TTSPlayer(self.tts_service)
        else:
            self.tts_service = None
            self.tts_player = None

        # 截图模块
        self.screen_capture = ScreenCapture(output_dir="./records")

        # 视觉模型模块
        if config.vision.enabled:
            if use_mock:
                self.vision_service: VisionService = MockVisionService()
            else:
                self.vision_service = VisionService(
                    provider=config.vision.provider,
                    api_key=config.vision.get_api_key(),
                    base_url=config.vision.base_url,
                    model=config.vision.model,
                )
        else:
            self.vision_service = None

        # 状态管理
        self._is_working = False
        self._is_running = False
        self._work_thread: Optional[threading.Thread] = None
        self._message_history: List[Dict[str, str]] = []

        # 回调函数
        self._on_wake_callback: Optional[Callable] = None
        self._on_response_callback: Optional[Callable] = None
        self._on_status_callback: Optional[Callable] = None

        # 设置唤醒回调
        self.wake_word_listener.on_wake(self._on_wake_detected)

    def _on_wake_detected(self):
        """唤醒词被检测到时的回调"""
        logger.info("唤醒词检测成功！")
        if self._on_wake_callback:
            self._on_wake_callback()

        if not self._is_working:
            # 检查是否是超时自动唤醒
            if self.wake_word_listener.is_timeout_wake:
                self._start_auto_work()
            else:
                self._start_voice_work()

    def _start_auto_work(self):
        """自动工作流程：截图 → 视觉分析 → LLM → TTS"""
        if self._is_working:
            return

        self._is_working = True
        self._update_status("auto_working", "自动工作模式...")

        self._work_thread = threading.Thread(
            target=self._process_auto_request,
            daemon=True
        )
        self._work_thread.start()

    def _start_voice_work(self):
        """语音工作流程：录音 → 识别 → LLM → TTS"""
        if self._is_working:
            return

        self._is_working = True
        self._update_status("working", "正在处理...")

        self._work_thread = threading.Thread(
            target=self._process_voice_request,
            daemon=True
        )
        self._work_thread.start()

    def _process_auto_request(self):
        """处理自动工作流程（截图 + 视觉 + LLM + TTS）"""
        try:
            # 1. 截图
            self._update_status("capturing", "正在截图...")
            logger.info("开始屏幕截图...")
            screenshot_path = self.screen_capture.capture()

            if not screenshot_path:
                logger.warning("截图失败")
                self._finish_work()
                return

            # 2. 视觉分析
            if self.vision_service:
                self._update_status("analyzing", "正在分析屏幕...")
                logger.info("开始视觉分析...")
                vision_result = self.vision_service.analyze(
                    screenshot_path,
                    prompt="请用中文详细描述这张截图的内容，包括任何值得关注的信息。"
                )
                logger.info(f"视觉分析结果: {vision_result[:100]}...")

                # 3. 将视觉分析结果发送给 LLM
                self._update_status("thinking", "正在思考...")
                self._send_to_llm_with_context(
                    f"我刚截取了一张屏幕截图，分析结果是：{vision_result}。请用50字以内总结要点。"
                )
            else:
                logger.warning("视觉模块未启用")
                self._send_response("视觉功能未启用，无法分析屏幕内容。")

        except Exception as e:
            logger.error(f"处理自动请求时出错: {e}")
            self._send_response(f"抱歉，发生了错误: {str(e)}")
        finally:
            self._finish_work()

    def _process_voice_request(self):
        """处理语音工作流程"""
        try:
            self._update_status("recording", "正在录音...")
            logger.info("开始录音...")
            self.audio_recorder.start_recording()

            time.sleep(3)

            audio_data = self.audio_recorder.stop_recording()
            if not audio_data:
                logger.warning("未获取到音频数据")
                self._finish_work()
                return

            self._update_status("recognizing", "正在识别...")
            logger.info("开始语音识别...")
            text = self.stt_service.recognize(audio_data)

            if not text:
                logger.warning("未能识别出文本")
                self._send_response("抱歉，我没有听清楚，请再说一次。")
                self._finish_work()
                return

            logger.info(f"用户输入: {text}")
            self._message_history.append({"role": "user", "content": text})

            self._update_status("thinking", "正在思考...")
            self._send_to_llm(text)

        except Exception as e:
            logger.error(f"处理语音请求时出错: {e}")
            self._send_response(f"抱歉，发生了错误: {str(e)}")
        finally:
            self._finish_work()

    def _send_to_llm(self, text: str):
        """发送请求到 LLM 并流式返回响应"""
        full_response = ""
        try:
            for chunk in self.llm_service.chat_with_history(self._message_history, stream=True):
                full_response += chunk
                if self._on_response_callback:
                    self._on_response_callback(chunk)
                # 不在流式过程中播放 TTS

        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            self._send_response(f"抱歉，发生了错误: {str(e)}")
            return

        self._message_history.append({"role": "assistant", "content": full_response})
        logger.info(f"LLM 响应完成，共 {len(full_response)} 字符")

        # TTS 播放（只取最后50字）
        if self.tts_player and full_response:
            tts_text = full_response[-50:] if len(full_response) > 50 else full_response
            logger.info(f"TTS 播放（最后50字）: {tts_text}")
            self.tts_player.speak(tts_text, blocking=False)

    def _send_to_llm_with_context(self, context_text: str):
        """发送带上下文的请求到 LLM（用于视觉分析结果）"""
        # 添加用户消息
        self._message_history.append({"role": "user", "content": context_text})

        full_response = ""
        try:
            for chunk in self.llm_service.chat_with_history(self._message_history, stream=True):
                full_response += chunk
                if self._on_response_callback:
                    self._on_response_callback(chunk)

                # 不在流式过程中播放 TTS

        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            self._send_response(f"抱歉，发生了错误: {str(e)}")
            return

        self._message_history.append({"role": "assistant", "content": full_response})
        logger.info(f"LLM 响应完成，共 {len(full_response)} 字符")

        # TTS 播放（只取最后50字）
        if self.tts_player and full_response:
            tts_text = full_response[-50:] if len(full_response) > 50 else full_response
            logger.info(f"TTS 播放（最后50字）: {tts_text}")
            self.tts_player.speak(tts_text, blocking=False)

    def _send_response(self, text: str):
        """发送响应（用于错误消息等）"""
        if self._on_response_callback:
            self._on_response_callback(text)

    def _finish_work(self):
        """完成工作，返回休眠状态"""
        self._is_working = False
        self.wake_word_listener.clear_wake()
        self._update_status("sleeping", "休眠中...")
        logger.info("工作完成，返回休眠状态")

    def _update_status(self, status: str, message: str):
        """更新状态"""
        logger.info(f"状态更新: {status} - {message}")
        if self._on_status_callback:
            self._on_status_callback(status, message)

    def on_wake(self, callback: Callable) -> None:
        """设置唤醒回调"""
        self._on_wake_callback = callback

    def on_response(self, callback: Callable) -> None:
        """设置响应回调（流式）"""
        self._on_response_callback = callback

    def on_status(self, callback: Callable) -> None:
        """设置状态回调"""
        self._on_status_callback = callback

    def start(self):
        """启动语音助手"""
        if self._is_running:
            logger.warning("语音助手已在运行")
            return

        logger.info("启动语音陪伴助手...")
        self._is_running = True
        self._update_status("initializing", "初始化中...")

        self.wake_word_listener.start()
        self._update_status("sleeping", "休眠中，等待唤醒...")

        logger.info("语音助手已启动，等待唤醒词...")

    def stop(self):
        """停止语音助手"""
        if not self._is_running:
            return

        logger.info("停止语音陪伴助手...")
        self._is_running = False

        self.wake_word_listener.stop()
        self.audio_recorder.stop()
        self.llm_service.close()

        if self.tts_service:
            self.tts_service.stop()

        logger.info("语音助手已停止")

    def wait(self):
        """等待（阻塞主线程）"""
        try:
            while self._is_running:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("接收到中断信号")
            self.stop()

    @property
    def is_running(self) -> bool:
        return self._is_running

    @property
    def is_working(self) -> bool:
        return self._is_working
