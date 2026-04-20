"""
语音陪伴助手 - LLM 服务模块
"""

from typing import Generator, List, Dict, Union, Optional
import logging

logger = logging.getLogger(__name__)


class LLMService:
    """大语言模型服务

    支持 OpenAI、Claude 等提供商的流式输出。
    """

    def __init__(
        self,
        provider: str = "openai",
        api_key: str = "",
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4",
        stream: bool = True,
        max_tokens: int = 2000,
        temperature: float = 0.7,
    ):
        self.provider = provider.lower()
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.stream = stream
        self.max_tokens = max_tokens
        self.temperature = temperature
        self._client = None

    def _get_client(self):
        """获取 API 客户端"""
        if self._client is not None:
            return self._client

        if self.provider == "openai":
            try:
                from openai import OpenAI
                self._client = OpenAI(
                    api_key=self.api_key,
                    base_url=self.base_url,
                )
                logger.info(f"OpenAI 客户端初始化成功: {self.model}")
            except ImportError:
                logger.error("openai 库未安装，请运行: pip install openai")
                raise RuntimeError("OpenAI 库未安装")
        elif self.provider == "anthropic":
            try:
                from anthropic import Anthropic
                self._client = Anthropic(api_key=self.api_key)
                logger.info(f"Anthropic 客户端初始化成功: {self.model}")
            except ImportError:
                logger.error("anthropic 库未安装，请运行: pip install anthropic")
                raise RuntimeError("Anthropic 库未安装")
        else:
            raise ValueError(f"不支持的 provider: {self.provider}")

        return self._client

    def chat(
        self,
        prompt: str,
        stream: bool = None,
    ) -> Union[str, Generator[str, None, None]]:
        """发送对话请求

        Args:
            prompt: 用户输入
            stream: 是否使用流式输出（None 则使用默认配置）

        Returns:
            如果 stream=False，返回完整响应字符串
            如果 stream=True，返回生成器
        """
        if stream is None:
            stream = self.stream

        messages = [{"role": "user", "content": prompt}]
        return self.chat_with_history(messages, stream=stream)

    def chat_with_history(
        self,
        messages: List[Dict[str, str]],
        stream: bool = None,
    ) -> Union[str, Generator[str, None, None]]:
        """带历史的对话

        Args:
            messages: 消息历史，格式为 [{"role": "user", "content": "..."}]
            stream: 是否使用流式输出

        Returns:
            如果 stream=False，返回完整响应字符串
            如果 stream=True，返回生成器
        """
        if stream is None:
            stream = self.stream

        if stream:
            return self._stream_chat(messages)
        else:
            return self._non_stream_chat(messages)

    def _stream_chat(self, messages: List[Dict[str, str]]) -> Generator[str, None, None]:
        """流式聊天"""
        client = self._get_client()

        try:
            if self.provider == "openai":
                response = client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    stream=True,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                )

                full_response = ""
                for chunk in response:
                    if chunk.choices and chunk.choices[0].delta.content:
                        content = chunk.choices[0].delta.content
                        full_response += content
                        yield content

                logger.info(f"LLM 流式响应完成，共 {len(full_response)} 字符")

            elif self.provider == "anthropic":
                # Anthropic API 调用方式
                response = client.messages.create(
                    model=self.model,
                    messages=messages,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                    stream=True,
                )

                full_response = ""
                with response as stream:
                    for event in stream:
                        if event.type == "content_block_delta":
                            content = event.delta.text
                            full_response += content
                            yield content

                logger.info(f"Claude 流式响应完成，共 {len(full_response)} 字符")

        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            yield f"抱歉，发生了错误: {str(e)}"

    def _non_stream_chat(self, messages: List[Dict[str, str]]) -> str:
        """非流式聊天"""
        client = self._get_client()

        try:
            if self.provider == "openai":
                response = client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    stream=False,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                )
                content = response.choices[0].message.content
                logger.info(f"LLM 响应: {content[:100]}...")
                return content

            elif self.provider == "anthropic":
                response = client.messages.create(
                    model=self.model,
                    messages=messages,
                    max_tokens=self.max_tokens,
                    temperature=self.temperature,
                )
                content = response.content[0].text
                logger.info(f"Claude 响应: {content[:100]}...")
                return content

        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            return f"抱歉，发生了错误: {str(e)}"

    def close(self):
        """关闭客户端"""
        self._client = None


class MockLLMService(LLMService):
    """模拟 LLM 服务（用于测试）"""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._mock_responses = [
            "你好！有什么我可以帮助你的吗？",
            "这是一个测试响应。",
            "我听到了！让我们继续对话。",
        ]
        self._response_index = 0

    def _stream_chat(self, messages: List[Dict[str, str]]) -> Generator[str, None, None]:
        """模拟流式响应"""
        response = self._mock_responses[self._response_index % len(self._mock_responses)]
        self._response_index += 1

        for char in response:
            yield char

    def _non_stream_chat(self, messages: List[Dict[str, str]]) -> str:
        """模拟非流式响应"""
        response = self._mock_responses[self._response_index % len(self._mock_responses)]
        self._response_index += 1
        return response
