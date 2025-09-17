#!/usr/bin/env python3
"""
简化的初始化脚本

功能说明:
- 自动获取全国省份和车站信息
- 生成统一的配置文件 (config/unified_config.json)
- 支持断点续传，中断后可继续初始化
- 内置反爬虫机制，避免被网站封禁
- 实时保存配置，确保数据不丢失

使用方法:
    python simple_init.py

作者: AI Assistant
版本: 2.0.0
更新时间: 2025-09-17
"""

import asyncio
import json
import os
import signal
import sys
from pathlib import Path
from loguru import logger
from src.scrapers.train_timetable_scraper import TrainTimetableScraper
from src.utils.unified_config_manager import UnifiedConfigManager

# 全局变量用于中断处理
interrupted = False

def signal_handler(signum, frame):
    """
    处理中断信号
    
    Args:
        signum: 信号编号
        frame: 当前栈帧
    """
    global interrupted
    interrupted = True
    logger.warning("⚠️ 接收到中断信号，正在保存已获取的数据...")
    logger.info("💾 已保存的配置数据不会丢失，下次运行将从断点继续")

async def simple_init():
    """
    简化的初始化配置主函数
    
    功能:
    1. 检查现有配置文件，支持断点续传
    2. 获取全国省份和车站信息
    3. 生成统一的配置文件
    4. 实时保存配置，确保数据不丢失
    """
    logger.info("🚀 开始简化初始化配置...")
    
    # 初始化配置管理器
    config_manager = UnifiedConfigManager()
    config_file = Path("config/unified_config.json")
    
    # 检查是否已有配置文件，支持断点续传
    if config_file.exists():
        logger.info("📋 发现已有配置文件，将在此基础上继续...")
        existing_config = config_manager.load_config()
        existing_provinces = set(existing_config.get('provinces', {}).keys())
        logger.info(f"📊 已有 {len(existing_provinces)} 个省份配置")
    else:
        # 创建默认配置结构
        existing_config = {
            "metadata": {
                "created": "2025-09-16T18:25:00",
                "version": "1.0"
            },
            "anti_scraping": {
                "enabled": True,
                "min_delay": 2,
                "max_delay": 5,
                "user_agents": [
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
                ]
            },
            "provinces": {}
        }
        existing_provinces = set()
    
    # 创建爬虫实例，不使用统一配置（避免循环依赖）
    async with TrainTimetableScraper(use_unified_config=False, enable_realtime_excel=False, save_json=False) as scraper:
        logger.info("📋 正在获取省份列表...")
        provinces = await scraper.get_provinces_list()
        
        # 检查是否成功获取省份列表
        if not provinces:
            logger.error("❌ 无法获取省份列表")
            return
        
        logger.info(f"✅ 获取到 {len(provinces)} 个省份")
        
        # 过滤掉已处理的省份，实现断点续传
        remaining_provinces = [p for p in provinces if p['name'] not in existing_provinces]
        
        # 检查是否所有省份都已处理完成
        if not remaining_provinces:
            logger.info("✅ 所有省份配置已完成！")
            return
        
        logger.info(f"🔄 将从断点继续，还有 {len(remaining_provinces)} 个省份需要处理...")
        logger.info(f"🎯 开始为 {len(remaining_provinces)} 个省份创建车站配置...")
        
        # 遍历处理每个省份
        for i, province in enumerate(remaining_provinces, 1):
            province_name = province['name']
            province_url = province['url']
            
            logger.info(f"📍 [{i}/{len(remaining_provinces)}] 正在处理省份: {province_name}")
            
            try:
                # 反爬虫延迟，避免被网站封禁
                import random
                delay = random.uniform(2, 5)
                logger.info(f"⏳ 反爬虫延迟 {delay:.1f} 秒...")
                await asyncio.sleep(delay)
                
                # 获取该省份的车站列表
                stations = await scraper.get_stations_by_province(province_url)
                
                if not stations:
                    logger.warning(f"⚠️ 省份 {province_name} 没有获取到车站数据")
                    continue
                
                # 创建省份配置结构
                province_config = {
                    "enabled": True,           # 启用该省份
                    "priority": 1,             # 优先级
                    "max_stations": len(stations),  # 最大车站数（获取所有车站）
                    "stations": {}             # 车站配置字典
                }
                
                # 为每个车站创建配置（获取所有车站）
                for station in stations:
                    station_config = {
                        "enabled": True,       # 启用该车站
                        "priority": 1,         # 优先级
                        "url": station['url']  # 车站URL
                    }
                    province_config["stations"][station['name']] = station_config
                
                # 将省份配置添加到总配置中
                existing_config["provinces"][province_name] = province_config
                logger.info(f"✅ {province_name} 省: 创建了 {len(province_config['stations'])} 个车站配置")
                
                # 实时保存配置，确保数据不丢失
                config_manager.config = existing_config
                config_manager.save_config()
                logger.info(f"💾 配置已保存到: {config_file}")
                
            except Exception as e:
                logger.error(f"❌ 处理省份 {province_name} 时出错: {e}")
                continue
        
        # 显示最终配置摘要
        total_provinces = len(existing_config["provinces"])
        total_stations = sum(len(p["stations"]) for p in existing_config["provinces"].values())
        logger.info(f"📊 配置完成: {total_provinces} 个省份, {total_stations} 个车站")

# 程序入口点
if __name__ == "__main__":
    try:
        # 运行异步初始化函数
        asyncio.run(simple_init())
    except KeyboardInterrupt:
        # 处理用户中断（Ctrl+C）
        logger.warning("⚠️ 程序被用户中断")
        logger.info("✅ 已保存的数据不会丢失，下次运行将从断点继续")
    except Exception as e:
        # 处理其他异常
        logger.error(f"❌ 程序运行出错: {e}")
