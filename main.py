"""
列车时刻表爬虫主程序入口

功能说明:
- 提供命令行接口，支持多种运行模式
- 集成中断处理和断点续传功能
- 支持演示模式、单车站爬取、省份爬取等
- 自动处理配置加载和错误处理

作者: AI Assistant
版本: 2.0.0
更新时间: 2025-09-17
"""

import sys
import asyncio
import argparse
from pathlib import Path

# 添加src目录到Python路径，确保能正确导入项目模块
project_root = Path(__file__).parent
src_path = project_root / "src"
sys.path.insert(0, str(src_path))

# 直接导入模块
sys.path.insert(0, str(project_root))

# 导入核心模块
from src.scrapers.train_timetable_scraper import TrainTimetableScraper  # 主爬虫类
from src.utils.unified_config_manager import UnifiedConfigManager  # 配置管理器
from interrupt_handler import (
    setup_interrupt_handling,
    cleanup_interrupt_handling,
    check_interrupt,
)  # 中断处理
from loguru import logger  # 日志记录器


async def main():
    """
    主程序入口函数

    功能:
    1. 设置中断处理和进度跟踪
    2. 解析命令行参数
    3. 根据参数执行相应的爬取任务
    4. 处理异常和清理资源
    """
    # 设置中断处理，支持Ctrl+C优雅退出和断点续传
    interrupt_handler, progress_tracker = setup_interrupt_handling()

    try:
        # 创建命令行参数解析器
        parser = argparse.ArgumentParser(description="列车时刻表爬虫")
        parser.add_argument(
            "--demo", action="store_true", help="演示模式：爬取少量数据"
        )
        parser.add_argument("--station", type=str, help="指定车站名称")
        parser.add_argument("--province", type=str, help="指定省份名称")
        parser.add_argument("--list", action="store_true", help="仅获取车站列表")
        parser.add_argument("--resume", action="store_true", help="从断点继续")
        parser.add_argument("--help-detailed", action="store_true", help="显示详细帮助")

        # 解析命令行参数
        args = parser.parse_args()

        # 处理详细帮助请求
        if args.help_detailed:
            print(
                """
🚄 列车时刻表爬虫详细说明

使用方法:
  python main.py --demo                    # 演示模式：爬取北京西站的数据
  python main.py --station "北京西"        # 爬取指定车站的时刻表
  python main.py --province "北京"         # 爬取指定省份所有车站
  python main.py --list                    # 仅获取车站列表
  python main.py --resume                  # 从断点继续
  python main.py --help-detailed           # 显示此帮助

配置说明:
  - 首次运行前请先执行: python simple_init.py
  - 配置文件位置: config/unified_config.json
  - 输出文件位置: output/
  - 日志文件位置: logs/

注意事项:
  - 请遵守网站使用协议
  - 建议使用演示模式先测试
  - 大量数据爬取需要较长时间
  - 支持Ctrl+C中断和断点续传
            """
            )
            return

        # 加载统一配置文件
        config_manager = UnifiedConfigManager()
        config = config_manager.load_config()

        # 检查配置文件是否加载成功
        if not config:
            logger.error("❌ 配置文件加载失败，请先运行: python simple_init.py")
            return

        # 创建爬虫实例，禁用JSON保存和实时Excel写入（使用自定义实时保存）
        async with TrainTimetableScraper(
            save_json=False, enable_realtime_excel=False
        ) as scraper:
            # 根据命令行参数执行相应的爬取任务
            if args.list:
                # 仅获取车站列表，不进行实际爬取
                await scraper.get_provinces_list()
            elif args.station:
                # 爬取指定车站的时刻表数据
                await scraper.scrape_single_station(args.station)
            elif args.province:
                # 爬取指定省份所有车站的时刻表数据
                await scraper.scrape_province_stations(args.province)
            elif args.demo:
                # 演示模式：爬取北京西站数据，适合测试
                await scraper.scrape_single_station("北京西")
            else:
                # 默认模式：爬取所有启用的省份和车站，支持断点续传
                await scraper.scrape_all_enabled_provinces(progress_tracker)

    except KeyboardInterrupt:
        # 处理用户中断（Ctrl+C）
        logger.warning("⚠️ 程序被用户中断")
        logger.info("✅ 已保存的数据不会丢失，下次运行将从断点继续")
    except Exception as e:
        # 处理其他异常
        logger.error(f"❌ 程序运行出错: {e}")
    finally:
        # 清理中断处理资源
        cleanup_interrupt_handling()


# 程序入口点
if __name__ == "__main__":
    # 运行异步主函数
    asyncio.run(main())
