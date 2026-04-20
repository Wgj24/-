"""
语音陪伴助手 - 截图模块
"""

import os
import time
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)


class ScreenCapture:
    """屏幕截图器"""

    def __init__(self, output_dir: str = "./records"):
        self.output_dir = output_dir
        self._ensure_dir()

    def _ensure_dir(self):
        """确保输出目录存在"""
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)
            logger.info(f"创建截图保存目录: {self.output_dir}")

    def capture(self, filename: Optional[str] = None) -> str:
        """截取屏幕并保存

        Args:
            filename: 自定义文件名，默认使用时间戳

        Returns:
            保存的文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if filename is None:
            filename = f"screenshot_{timestamp}.png"

        filepath = os.path.join(self.output_dir, filename)

        try:
            # 方法1: 使用 PIL (Python 3 内置)
            from PIL import Image, ImageGrab
            screenshot = ImageGrab.grab()
            screenshot.save(filepath)
            logger.info(f"截图已保存: {filepath}")
            return filepath

        except ImportError:
            try:
                # 方法2: 使用 mss (跨平台截图库)
                import mss
                with mss.mss() as sct:
                    sct.shot(output=filepath)
                logger.info(f"截图已保存: {filepath}")
                return filepath

            except ImportError:
                logger.error("PIL 和 mss 都未安装，无法截图")
                logger.info("提示: 安装 PIL (pip install pillow) 或 mss (pip install mss)")
                return ""

        except Exception as e:
            logger.error(f"截图失败: {e}")
            return ""

    def capture_and_return(self) -> tuple:
        """截取屏幕并返回路径和图像数据

        Returns:
            (文件路径, 图像数据) 元组
        """
        filepath = self.capture()
        if not filepath:
            return "", None

        try:
            with open(filepath, "rb") as f:
                image_data = f.read()
            return filepath, image_data
        except Exception as e:
            logger.error(f"读取截图失败: {e}")
            return filepath, None


class VisionService:
    """视觉模型服务

    支持分析图像内容。
    """

    def __init__(
        self,
        provider: str = "minimax",
        api_key: str = "",
        base_url: str = "https://api.minimaxi.com",
        model: str = "vlm",
    ):
        self.provider = provider.lower()
        self.api_key = api_key
        self.base_url = base_url.rstrip("/") if base_url else ""
        self.model = model

    def analyze(self, image_path: str, prompt: str = "请用中文详细描述这张图片的内容") -> str:
        """分析图像

        Args:
            image_path: 图像文件路径
            prompt: 分析提示词

        Returns:
            分析结果文本
        """
        if not os.path.exists(image_path):
            logger.error(f"图像文件不存在: {image_path}")
            return "图像文件不存在"

        try:
            if self.provider == "anthropic":
                return self._analyze_anthropic(image_path, prompt)
            elif self.provider == "openai":
                return self._analyze_openai(image_path, prompt)
            elif self.provider == "minimax":
                return self._analyze_minimax(image_path, prompt)
            else:
                logger.error(f"不支持的 provider: {self.provider}")
                return "不支持的视觉模型提供商"
        except Exception as e:
            logger.error(f"图像分析失败: {e}")
            return f"图像分析失败: {str(e)}"

    def _analyze_anthropic(self, image_path: str, prompt: str) -> str:
        """使用 Anthropic Claude Vision 分析图像"""
        try:
            from anthropic import Anthropic
        except ImportError:
            logger.error("anthropic 库未安装")
            return "anthropic 库未安装"

        client = Anthropic(api_key=self.api_key)

        # 读取图像并转换为 base64
        import base64
        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode("utf-8")

        # 根据图像扩展名确定媒体类型
        ext = os.path.splitext(image_path)[1].lower()
        if ext == ".png":
            media_type = "image/png"
        elif ext in (".jpg", ".jpeg"):
            media_type = "image/jpeg"
        elif ext == ".gif":
            media_type = "image/gif"
        else:
            media_type = "image/png"

        response = client.messages.create(
            model=self.model,
            max_tokens=1024,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": image_data,
                            }
                        },
                        {
                            "type": "text",
                            "text": prompt
                        }
                    ]
                }
            ]
        )

        result = response.content[0].text
        logger.info(f"Claude Vision 分析完成: {result[:100]}...")
        return result

    def _analyze_openai(self, image_path: str, prompt: str) -> str:
        """使用 OpenAI GPT-4 Vision 分析图像"""
        try:
            from openai import OpenAI
        except ImportError:
            logger.error("openai 库未安装")
            return "openai 库未安装"

        client = OpenAI(api_key=self.api_key, base_url=self.base_url or None)

        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"file://{os.path.abspath(image_path)}"
                            }
                        },
                        {
                            "type": "text",
                            "text": prompt
                        }
                    ]
                }
            ],
            max_tokens=1024,
        )

        result = response.choices[0].message.content
        logger.info(f"GPT-4 Vision 分析完成: {result[:100]}...")
        return result

    def _analyze_minimax(self, image_path: str, prompt: str) -> str:
        """使用 MiniMax VL 模型分析图像"""
        import requests
        import base64

        with open(image_path, "rb") as f:
            image_data = base64.b64encode(f.read()).decode("utf-8")

        url = f"{self.base_url}/v1/coding_plan/{self.model}"

        payload = {
            "prompt": prompt,
            "image_url": f"data:image/png;base64,{image_data}"
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        response = requests.post(url, json=payload, headers=headers, timeout=180)

        if response.status_code == 200:
            result = response.json()
            content = result.get("content", "")
            logger.info(f"MiniMax Vision 分析完成: {content[:100]}...")
            return content
        else:
            logger.error(f"MiniMax Vision API 错误: {response.status_code} - {response.text}")
            return f"MiniMax Vision API 错误: {response.status_code}"


class MockVisionService(VisionService):
    """模拟视觉服务（用于测试）"""

    def analyze(self, image_path: str, prompt: str = "描述这张图片的内容") -> str:
        """模拟分析"""
        logger.info(f"[Mock Vision] 模拟分析图像: {image_path}")
        return f"[模拟分析] 这是一张截图，摄于 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}。"
