"""
语音陪伴助手 - 主入口
"""

import os
import sys
import argparse

# 添加 src 目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from .config import config_manager
from .logger import setup_logger
from .controller import VoiceCompanionController


def parse_args():
    """解析命令行参数"""
    parser = argparse.ArgumentParser(description="语音陪伴助手")
    parser.add_argument(
        "--config",
        "-c",
        type=str,
        default="config/config.yaml",
        help="配置文件路径",
    )
    parser.add_argument(
        "--mock",
        "-m",
        action="store_true",
        help="使用模拟模块（不加载真实模型）",
    )
    parser.add_argument(
        "--log-level",
        "-l",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="日志级别",
    )
    return parser.parse_args()


def main():
    """主函数"""
    args = parse_args()

    # 加载配置
    try:
        config = config_manager.load(args.config)
        print(f"配置加载成功: {config.app.name} v{config.app.version}")
    except FileNotFoundError:
        print(f"错误: 配置文件不存在 - {args.config}")
        sys.exit(1)
    except Exception as e:
        print(f"错误: 配置加载失败 - {e}")
        sys.exit(1)

    # 设置日志
    logger = setup_logger(
        name="voice_companion",
        level=args.log_level,
        log_file=config.logging.file,
        log_format=config.logging.format,
    )

    logger.info("=" * 50)
    logger.info(f"启动语音陪伴助手 v{config.app.version}")
    logger.info("=" * 50)

    # 创建控制器
    controller = VoiceCompanionController(config, use_mock=args.mock)

    # 设置回调
    def on_wake():
        print("\n[唤醒] 检测到唤醒词！")

    def on_response(chunk: str):
        print(chunk, end="", flush=True)

    def on_status(status: str, message: str):
        print(f"\n[状态] {message}")

    controller.on_wake(on_wake)
    controller.on_response(on_response)
    controller.on_status(on_status)

    # 启动
    try:
        controller.start()
        print("\n语音助手已启动，按 Ctrl+C 退出...")
        controller.wait()
    except KeyboardInterrupt:
        print("\n\n接收到退出信号...")
    finally:
        controller.stop()
        print("语音助手已关闭")


if __name__ == "__main__":
    main()
