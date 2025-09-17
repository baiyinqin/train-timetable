"""
全国列车时刻表爬虫模块

功能说明:
- 专门用于爬取 https://qq.ip138.com/train/ 网站的列车时刻表数据
- 支持断点续传、实时保存、优雅中断
- 内置反爬虫机制，包括随机延迟、用户代理轮换等
- 支持多省份多车站的批量爬取
- 自动生成Excel文件，支持多工作表格式
- 提供标准化的数据格式和列定义

主要类:
- TrainTimetableScraper: 主爬虫类，负责数据爬取和处理

作者: AI Assistant
版本: 2.0.0
更新时间: 2025-09-17
"""

import asyncio
import re
from datetime import datetime
from typing import List, Dict, Any, Optional
from ..core.scraper import WebScraper
from ..exporters.excel_exporter import ExcelExporter
from ..utils.json_handler import JSONHandler
from ..utils.config_manager import ConfigManager
from ..utils.unified_config_manager import UnifiedConfigManager
from ..utils.resume_manager import ResumeManager
from ..utils.realtime_excel_writer import RealtimeExcelWriter
from ..config import config
from loguru import logger
import signal
import sys


class TrainTimetableScraper:
    """
    列车时刻表爬虫类
    
    功能:
    - 爬取全国列车时刻表数据
    - 支持断点续传和实时保存
    - 内置反爬虫机制
    - 自动生成Excel文件
    - 支持中断处理和优雅退出
    """
    
    # 标准列定义 - 定义Excel输出的列顺序和名称
    STANDARD_COLUMNS = [
        '车次',              # 列车车次号
        '列车类型',           # 列车类型（如：高铁、动车、普快等）
        '始发站',            # 始发站名称
        '始发站发车时间',      # 始发站发车时间
        '经过站',            # 经过站名称
        '经过站到达时间',      # 经过站到达时间
        '经过站发车时间',      # 经过站发车时间
        '终点站',            # 终点站名称
        '终点站到达时间',      # 终点站到达时间
        '车站列车时刻表'       # 车站列车时刻表标识（格式：省份-车站名）
    ]
    
    def __init__(self, use_unified_config: bool = True, enable_resume: bool = True, enable_realtime_excel: bool = True, save_json: bool = False):
        """
        初始化列车时刻表爬虫
        
        Args:
            use_unified_config: 是否使用统一配置管理器
            enable_resume: 是否启用断点续传功能
            enable_realtime_excel: 是否启用实时Excel写入
            save_json: 是否保存JSON文件
        """
        self.base_url = "https://qq.ip138.com/train/"  # 目标网站基础URL
        self.scraper = None  # WebScraper实例，延迟初始化
        self.exporter = ExcelExporter()  # Excel导出器
        self.json_handler = JSONHandler() if save_json else None  # JSON处理器（可选）
        self.config_manager = ConfigManager()  # 配置管理器
        self.unified_config = UnifiedConfigManager() if use_unified_config else None  # 统一配置管理器（可选）
        self.resume_manager = ResumeManager() if enable_resume else None  # 断点续传管理器（可选）
        self.excel_writer = RealtimeExcelWriter(auto_init=enable_realtime_excel) if enable_realtime_excel else None  # 实时Excel写入器（可选）
        self.save_json = save_json  # 是否保存JSON文件标志
        self.interrupted = False  # 中断状态标志
        self.progress_tracker = None  # 进度跟踪器（延迟初始化）
        self._setup_signal_handlers()  # 设置信号处理器
    
    def _setup_signal_handlers(self):
        """设置信号处理器"""
        def signal_handler(signum, frame):
            logger.warning("⚠️ 接收到中断信号，正在保存数据...")
            self.interrupted = True
            
            # 保存进度
            if self.progress_tracker:
                self.progress_tracker.save_progress()
                logger.info("💾 进度已保存")
            
            # 中断时生成正式文件
            self._create_final_file_on_interrupt()
            
            logger.info("🔄 下次运行将从断点继续")
            logger.info("✅ 程序已安全退出")
            
            # 直接退出程序
            import os
            os._exit(0)
            
        # 注册信号处理器
        if hasattr(signal, 'SIGINT'):
            signal.signal(signal.SIGINT, signal_handler)
        if hasattr(signal, 'SIGTERM'):
            signal.signal(signal.SIGTERM, signal_handler)
    
    def _create_final_file_on_interrupt(self):
        """中断时生成正式文件"""
        try:
            from pathlib import Path
            # 查找最新的临时文件（按车站名命名的）
            temp_dir = Path("output")
            temp_files = list(temp_dir.glob("全国列车时刻表_*.xlsx"))
            if temp_files:
                # 按修改时间排序，取最新的
                temp_file = max(temp_files, key=lambda f: f.stat().st_mtime)
                # 生成正式文件名
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                final_filename = f"全国列车时刻表_中断保存_{timestamp}.xlsx"
                final_file = Path("output") / final_filename
                
                # 重命名临时文件为正式文件
                temp_file.rename(final_file)
                logger.info(f"📁 中断时数据已保存到: {final_file}")
            else:
                logger.warning("⚠️ 没有找到临时文件，无法生成正式文件")
        except Exception as e:
            logger.error(f"❌ 中断时生成正式文件失败: {e}")
        
    async def __aenter__(self):
        """异步上下文管理器入口"""
        # 使用统一配置的浏览器设置
        if self.unified_config:
            browser_config = self.unified_config.get_browser_config()
            self.scraper = WebScraper()
            await self.scraper.start_browser()
        else:
            self.scraper = WebScraper()
            await self.scraper.start_browser()
        return self
        
    async def _anti_crawler_delay(self):
        """反爬虫延迟"""
        if self.unified_config:
            if self.unified_config.should_randomize_delay():
                delay = self.unified_config.get_random_delay()
            else:
                anti_config = self.unified_config.get_anti_crawler_config()
                delay = anti_config.get('min_delay', 3)
            
            logger.info(f"⏳ 反爬虫延迟: {delay:.2f}秒")
            await asyncio.sleep(delay)
        else:
            await asyncio.sleep(3)  # 默认延迟3秒
         
    async def _get_station_url(self, province_name: str, station_name: str) -> Optional[str]:
        """获取车站的实际URL"""
        try:
            # 先访问省份页面 - 使用正确的URL格式
            province_url = f"{self.base_url}{province_name}/"
            await self.scraper.navigate_to(province_url)
            await asyncio.sleep(2)
            
            # 查找指定车站的链接
            station_links = await self.scraper.page.query_selector_all("a[href*='/train/']")
            
            for link in station_links:
                try:
                    href = await link.get_attribute('href')
                    text = await link.text_content()
                    
                    if href and text and station_name in text.strip():
                        # 处理URL
                        if href.startswith('http'):
                            return href
                        elif href.startswith('/'):
                            return f"https://qq.ip138.com{href}"
                        else:
                            return f"https://qq.ip138.com/{href}"
                            
                except Exception as e:
                    continue
                    
            return None
            
        except Exception as e:
            logger.error(f"获取车站URL失败: {e}")
            return None
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        try:
            # 等待Excel写入完成
            if self.excel_writer:
                self.excel_writer.wait_for_completion()
                self.excel_writer.stop()
                
            # 关闭浏览器
            if self.scraper:
                await self.scraper.close_browser()
                
        except Exception as e:
            logger.error(f"关闭爬虫时出错: {e}")
            
    async def get_provinces_list(self) -> List[Dict[str, str]]:
        """获取所有省份列表"""
        try:
            await self.scraper.navigate_to(self.base_url)
            
            # 等待页面加载完成
            await asyncio.sleep(3)
            
            # 查找所有省份链接 - 根据网站结构，省份链接通常包含省份名称
            provinces = []
            
            # 方法1: 查找所有包含省份名称的链接
            province_links = await self.scraper.page.query_selector_all("a[href*='/train/']")
            
            for link in province_links:
                try:
                    href = await link.get_attribute('href')
                    text = await link.text_content()
                    
                    if href and text and '/train/' in href:
                        # 过滤掉非省份链接
                        if (text.strip() and 
                            '查看' not in text and 
                            '列车时刻表' not in text and  # 过滤掉"XX列车时刻表"
                            '热门' not in text and  # 过滤掉热门站点/车次
                            len(text.strip()) > 1 and 
                            len(text.strip()) < 10 and  # 省份名称不会太长
                            not text.strip().isdigit() and  # 不是纯数字
                            not text.strip().startswith('G') and  # 不是车次号
                            not text.strip().startswith('D') and  # 不是车次号
                            not text.strip().startswith('K') and  # 不是车次号
                            not text.strip().startswith('Z') and  # 不是车次号
                            not text.strip().startswith('C') and  # 不是车次号
                            not text.strip().startswith('T')):  # 不是车次号
                            
                            # 处理URL
                            if href.startswith('http'):
                                url = href
                            elif href.startswith('/'):
                                url = f"https://qq.ip138.com{href}"
                            else:
                                url = f"https://qq.ip138.com/{href}"
                            
                            provinces.append({
                                'name': text.strip(),
                                'url': url
                            })
                            
                except Exception as e:
                    logger.warning(f"处理省份链接失败: {e}")
                    continue
            
            # 去重
            seen = set()
            unique_provinces = []
            for province in provinces:
                if province['name'] not in seen:
                    seen.add(province['name'])
                    unique_provinces.append(province)
            
            logger.info(f"获取到 {len(unique_provinces)} 个省份")
            
            # 保存省份列表到JSON（仅在需要时）
            if unique_provinces and self.save_json and self.json_handler:
                json_file = self.json_handler.save_to_json(
                    unique_provinces, 
                    "provinces_list"
                )
                logger.info(f"省份列表已保存到: {json_file}")
            
            return unique_provinces
            
        except Exception as e:
            logger.error(f"获取省份列表失败: {e}")
            return []
            
    async def get_stations_by_province(self, province_url: str) -> List[Dict[str, str]]:
        """根据省份URL获取该省份的所有车站"""
        try:
            await self.scraper.navigate_to(province_url)
            
            # 等待页面加载
            await asyncio.sleep(3)
            
            # 查找所有车站链接
            stations = []
            station_links = await self.scraper.page.query_selector_all("a[href*='/train/']")
            
            for link in station_links:
                try:
                    href = await link.get_attribute('href')
                    text = await link.text_content()
                    
                    if href and text and '/train/' in href:
                        # 过滤车站链接 - 车站链接通常以.htm结尾
                        if (text.strip() and 
                            '查看' not in text and 
                            len(text.strip()) > 1 and
                            (href.endswith('.htm') or href.endswith('.html'))):  # 车站页面通常以.htm结尾
                            
                            # 处理URL
                            if href.startswith('http'):
                                url = href
                            elif href.startswith('/'):
                                url = f"https://qq.ip138.com{href}"
                            else:
                                url = f"https://qq.ip138.com/{href}"
                            
                            stations.append({
                                'name': text.strip(),
                                'url': url
                            })
                            
                except Exception as e:
                    logger.warning(f"处理车站链接失败: {e}")
                    continue
            
            # 去重
            seen = set()
            unique_stations = []
            for station in stations:
                if station['name'] not in seen:
                    seen.add(station['name'])
                    unique_stations.append(station)
            
            logger.info(f"获取到 {len(unique_stations)} 个车站")
            
            # 保存车站列表到JSON（仅在需要时）
            if unique_stations and self.save_json and self.json_handler:
                # 从URL中提取省份名称作为文件名
                province_name = province_url.split('/')[-2] if '/' in province_url else "unknown"
                json_file = self.json_handler.save_to_json(
                    unique_stations, 
                    f"stations_{province_name}"
                )
                logger.info(f"车站列表已保存到: {json_file}")
            
            return unique_stations
            
        except Exception as e:
            logger.error(f"获取车站列表失败: {e}")
            return []
            
    async def get_train_timetable(self, station_url: str) -> List[Dict[str, Any]]:
        """获取指定车站的列车时刻表"""
        retry_config = self.unified_config.get_retry_config() if self.unified_config else {'max_retries': 3, 'retry_delay': 5}
        max_retries = retry_config.get('max_retries', 3)
        
        for attempt in range(max_retries):
            # 检查中断状态
            if self.interrupted:
                logger.warning("⚠️ 检测到中断信号，停止重试")
                return []
                
            try:
                if attempt > 0:
                    retry_delay = retry_config.get('retry_delay', 5)
                    logger.warning(f"🔄 第 {attempt + 1} 次重试，延迟 {retry_delay} 秒...")
                    await asyncio.sleep(retry_delay)
                
                await self.scraper.navigate_to(station_url)
                
                # 等待页面加载
                page_delay = self.unified_config.get_page_load_delay() if self.unified_config else 2
                await asyncio.sleep(page_delay)
                
                # 1. 首先获取车站名称
                station_name = await self._get_station_name_from_page()
                logger.info(f"📍 正在处理车站: {station_name}")
                
                # 2. 查找时刻表表格
                timetable_data = []
                
                # 等待页面完全加载
                await asyncio.sleep(2)
                
                # 尝试滚动页面以加载更多数据
                await self.scraper.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(2)
                
                # 查找所有表格
                tables = await self.scraper.page.query_selector_all("table")
                
                for table in tables:
                    try:
                        # 提取表格数据
                        rows = await table.query_selector_all("tr")
                        
                        if not rows:
                            continue
                        
                        # 获取表头 - 按照标准的两行表头格式
                        headers = []
                        
                        # 检查是否有两行表头
                        if len(rows) >= 2:
                            # 两行表头：按照实际网页结构处理
                            category_row = rows[0]
                            field_row = rows[1]
                            
                            category_cells = await category_row.query_selector_all("th, td")
                            field_cells = await field_row.query_selector_all("th, td")
                            
                            # 根据实际的两行表头结构创建列名
                            # 第一行: ['车次', '列车类型', '始发站', '经过站', '终点站']
                            # 第二行: ['站点名', '发车时间', '站点名', '到达时间', '发车时间', '站点名', '到达时间']
                            # 实际列结构: 车次, 列车类型, 始发站(站点名), 始发站(发车时间), 经过站(站点名), 经过站(到达时间), 经过站(发车时间), 终点站(站点名), 终点站(到达时间)
                            
                            # 使用标准列定义
                            standard_headers = self.STANDARD_COLUMNS
                            
                            # 根据实际列数确定表头
                            # 实际数据行有9列，所以我们需要9个表头
                            actual_columns = 9  # 强制设置为9列
                            for i in range(actual_columns):
                                if i < len(standard_headers):
                                    headers.append(standard_headers[i])
                                else:
                                    headers.append(f"列{i+1}")
                        else:
                            # 单行表头，按照标准格式推断
                            header_row = rows[0]
                            header_cells = await header_row.query_selector_all("th, td")
                            
                            # 使用标准列定义
                            standard_headers = self.STANDARD_COLUMNS
                            
                            for i, cell in enumerate(header_cells):
                                if i < len(standard_headers):
                                    headers.append(standard_headers[i])
                                else:
                                    headers.append(f"列{i+1}")
                        
                        # 检查是否是时刻表表格（包含车次、列车类型等列）
                        if not any('车次' in header for header in headers):
                            continue
                        
                        logger.info(f"📊 找到时刻表表格，表头: {headers}")
                        
                        # 使用JavaScript直接提取所有数据，避免DOM操作内存问题
                        try:
                            # 直接使用JavaScript提取表格数据
                            table_data = await table.evaluate("""
                                () => {
                                    const rows = Array.from(document.querySelectorAll('tr'));
                                    // 跳过表头行（2行）
                                    const headerRows = 2;
                                    return rows.slice(headerRows).map(row => {
                                        const cells = Array.from(row.querySelectorAll('td, th'));
                                        return cells.map(cell => {
                                            const text = cell.textContent || '';
                                            return text.trim();
                                        });
                                    });
                                }
                            """)
                            
                            logger.info(f"📊 表格总行数: {len(table_data) + 1} (包含表头)")
                            
                            # 处理提取的数据
                            for i, row_cells in enumerate(table_data):
                                # 检查中断信号
                                if self.interrupted:
                                    logger.warning("⚠️ 检测到中断信号，停止处理数据")
                                    raise KeyboardInterrupt("程序被用户中断")
                                    
                                try:
                                    if len(row_cells) < 3:  # 至少需要3列数据
                                        continue
                                        
                                    row_data = {}
                                    
                                    for j, cell_text in enumerate(row_cells):
                                        # 直接使用列索引作为键
                                        row_data[j] = cell_text.strip() if cell_text else ""
                                    
                                    # 检查是否包含有效的列车信息
                                    if self._is_valid_timetable_row(row_data):
                                        # 标准化数据格式
                                        standardized_data = self._standardize_timetable_data(row_data, station_name=station_name)
                                        timetable_data.append(standardized_data)
                                        
                                    # 每处理100行显示一次进度
                                    if (i + 1) % 100 == 0:
                                        logger.info(f"📊 已处理 {i + 1} 行，当前获取 {len(timetable_data)} 条有效数据")
                                        
                                except Exception as e:
                                    logger.warning(f"处理第 {i + 1} 行数据失败: {e}")
                                    continue
                                    
                        except Exception as e:
                            logger.error(f"JavaScript提取数据失败: {e}")
                            # 回退到原始方法
                            rows = await table.query_selector_all("tr")
                            logger.info(f"📊 回退方法：表格总行数: {len(rows)}")
                            
                            for i, row in enumerate(rows[1:], 1):  # 跳过表头
                                try:
                                    cells = await row.query_selector_all("td")
                                    if len(cells) < 3:
                                        continue
                                        
                                    row_data = {}
                                    
                                    for j, cell in enumerate(cells):
                                        text = await cell.text_content()
                                        column_name = headers[j] if j < len(headers) else f"列{j+1}"
                                        row_data[column_name] = text.strip() if text else ""
                                    
                                    if self._is_valid_timetable_row(row_data):
                                        standardized_data = self._standardize_timetable_data(row_data, station_name=station_name)
                                        timetable_data.append(standardized_data)
                                        
                                    if i % 100 == 0:
                                        logger.info(f"📊 已处理 {i} 行，当前获取 {len(timetable_data)} 条有效数据")
                                        
                                except Exception as e:
                                    logger.warning(f"处理第 {i} 行数据失败: {e}")
                                    continue
                        
                        if timetable_data:
                            logger.info(f"✅ 从 {station_name} 提取到 {len(timetable_data)} 条时刻表数据")
                            break
                            
                    except Exception as e:
                        logger.warning(f"处理表格失败: {e}")
                        continue
                
                # 如果没有找到表格数据，尝试其他方式
                if not timetable_data:
                    logger.warning(f"⚠️ 未在 {station_name} 找到时刻表数据")
                    timetable_data = await self._extract_timetable_alternative()
                
                # 保存时刻表数据到JSON（仅在需要时）
                if timetable_data and self.save_json and self.json_handler:
                    json_file = self.json_handler.save_to_json(
                        timetable_data, 
                        f"timetable_{station_name}"
                    )
                    logger.info(f"💾 时刻表数据已保存到: {json_file}")
                
                return timetable_data
                
            except Exception as e:
                logger.error(f"第 {attempt + 1} 次尝试失败: {e}")
                
                # 检查中断状态，如果中断了就不再重试
                if self.interrupted:
                    logger.warning("⚠️ 检测到中断信号，停止重试")
                    return []
                
                if attempt == max_retries - 1:
                    logger.error(f"❌ 获取列车时刻表失败，已重试 {max_retries} 次")
                    return []
            
    def _is_valid_timetable_row(self, row_data: Dict[str, str]) -> bool:
        """检查是否是有效的时刻表行"""
        values = list(row_data.values())
        values_str = ' '.join(values)
        
        # 检查是否包含车次信息（G、D、K、T、Z、C等开头）
        has_train_number = any(
            value.startswith(prefix) for value in values 
            for prefix in ['G', 'D', 'K', 'T', 'Z', 'C', 'S']
        )
        
        # 检查是否包含时间信息
        has_time = any(':' in value for value in values)
        
        # 检查是否包含站点信息
        has_station = any(len(value) > 1 and not value.isdigit() for value in values)
        
        return has_train_number and has_time and has_station and any(values)
        
    def _standardize_timetable_data(self, row_data: Dict[str, str], province_name: str = None, station_name: str = None) -> Dict[str, str]:
        """标准化时刻表数据格式"""
        standardized = {}
        
        # 使用标准列定义（除了最后一列"车站列车时刻表"）
        standard_fields = self.STANDARD_COLUMNS[:-1]  # 排除最后一列
        
        # 直接映射到标准字段
        # row_data是一个字典，键是列索引(0,1,2...)，值是单元格内容
        for i, field in enumerate(standard_fields):
            if i in row_data:
                value = row_data[i]
                if value and value.strip() and value != '-':
                    standardized[field] = value.strip()
        
        # 添加"车站列车时刻表"列
        if province_name and station_name:
            standardized['车站列车时刻表'] = f"{province_name}-{station_name}"
        
        return standardized
        
    async def _get_station_name_from_page(self) -> str:
        """从页面中提取车站名称"""
        try:
            # 查找页面标题或车站名称
            title_selectors = [
                "h1",
                "h2", 
                ".station-name",
                ".title",
                "title"
            ]
            
            for selector in title_selectors:
                elements = await self.scraper.page.query_selector_all(selector)
                for element in elements:
                    text = await element.text_content()
                    if text and ('站' in text or '时刻' in text):
                        # 提取车站名称
                        station_name = text.replace('站列表时刻', '').replace('站时刻表', '').replace('时刻表', '').strip()
                        if station_name:
                            return station_name
                            
            # 如果没找到，尝试从URL中提取
            current_url = self.scraper.page.url
            if '/train/' in current_url:
                parts = current_url.split('/')
                if len(parts) >= 2:
                    station_part = parts[-1].replace('.htm', '').replace('.html', '')
                    return station_part
                    
            return "未知车站"
            
        except Exception as e:
            logger.error(f"提取车站名称失败: {e}")
            return "未知车站"
            
    async def run_with_config(self, max_provinces: int = None, max_stations_per_province: int = None):
        """
        基于配置运行爬虫
        
        Args:
            max_provinces: 最大处理省份数量
            max_stations_per_province: 每个省份最大处理车站数量
        """
        try:
            logger.info("🚀 开始基于配置运行爬虫...")
            
            # 获取启用的省份
            enabled_provinces = self.config_manager.get_enabled_provinces()
            if not enabled_provinces:
                logger.warning("⚠️ 没有找到启用的省份配置")
                return
                
            # 限制处理数量
            if max_provinces:
                enabled_provinces = enabled_provinces[:max_provinces]
                
            logger.info(f"📋 将处理 {len(enabled_provinces)} 个省份")
            
            total_timetables = 0
            
            for i, province in enumerate(enabled_provinces, 1):
                try:
                    logger.info(f"🏛️ [{i}/{len(enabled_provinces)}] 开始处理省份: {province['name']}")
                    
                    # 更新省份状态为进行中
                    self.config_manager.update_province_status(province['name'], 'in_progress')
                    
                    # 获取该省份启用的车站
                    enabled_stations = self.config_manager.get_enabled_stations(province['name'])
                    if not enabled_stations:
                        logger.warning(f"⚠️ 省份 {province['name']} 没有启用的车站配置")
                        self.config_manager.update_province_status(province['name'], 'completed')
                        continue
                        
                    # 限制每个省份的车站数量
                    if max_stations_per_province:
                        enabled_stations = enabled_stations[:max_stations_per_province]
                        
                    logger.info(f"🚉 省份 {province['name']} 将处理 {len(enabled_stations)} 个车站")
                    
                    province_timetables = 0
                    
                    for j, station in enumerate(enabled_stations, 1):
                        try:
                            logger.info(f"  🚉 [{j}/{len(enabled_stations)}] 处理车站: {station['name']}")
                            
                            # 更新车站状态为进行中
                            self.config_manager.update_station_status(
                                province['name'], station['name'], 'in_progress'
                            )
                            
                            # 获取时刻表数据
                            timetables = await self.get_train_timetable(station['url'])
                            
                            if timetables:
                                province_timetables += len(timetables)
                                total_timetables += len(timetables)
                                
                                # 更新车站状态为完成
                                self.config_manager.update_station_status(
                                    province['name'], station['name'], 'completed',
                                    timetables_count=len(timetables)
                                )
                                
                                logger.info(f"    ✅ 获取到 {len(timetables)} 条时刻表数据")
                            else:
                                # 更新车站状态为失败
                                self.config_manager.update_station_status(
                                    province['name'], station['name'], 'failed'
                                )
                                logger.warning(f"    ⚠️ 未获取到时刻表数据")
                                
                        except Exception as e:
                            logger.error(f"    ❌ 处理车站 {station['name']} 失败: {e}")
                            # 更新车站状态为失败
                            self.config_manager.update_station_status(
                                province['name'], station['name'], 'failed',
                                error=str(e)
                            )
                            continue
                            
                    # 更新省份状态为完成
                    self.config_manager.update_province_status(
                        province['name'], 'completed',
                        timetables_count=province_timetables
                    )
                    
                    logger.info(f"✅ 省份 {province['name']} 处理完成，共获取 {province_timetables} 条时刻表")
                    
                except Exception as e:
                    logger.error(f"❌ 处理省份 {province['name']} 失败: {e}")
                    # 更新省份状态为失败
                    self.config_manager.update_province_status(
                        province['name'], 'failed',
                        error=str(e)
                    )
                    continue
                    
            logger.info(f"🎉 爬虫运行完成！总共获取 {total_timetables} 条时刻表数据")
            
            # 保存最终进度
            progress_data = {
                "total_timetables": total_timetables,
                "completed_at": datetime.now().isoformat(),
                "status": "completed"
            }
            self.config_manager.save_progress(progress_data)
            
        except Exception as e:
            logger.error(f"❌ 配置驱动爬虫运行失败: {e}")
            raise
            
    async def run_with_unified_config(self):
        """
        基于统一配置运行爬虫
        """
        try:
            if not self.unified_config:
                logger.error("❌ 统一配置未初始化")
                return
                
            logger.info("🚀 开始基于统一配置运行爬虫...")
            
            # 获取启用的省份
            enabled_provinces = self.unified_config.get_enabled_provinces()
            if not enabled_provinces:
                logger.warning("⚠️ 没有找到启用的省份")
                return
                
            logger.info(f"📋 将处理 {len(enabled_provinces)} 个省份")
            
            total_timetables = 0
            
            for i, province_info in enumerate(enabled_provinces, 1):
                try:
                    province_name = province_info['name']
                    province_config = province_info['config']
                    
                    logger.info(f"🏛️ [{i}/{len(enabled_provinces)}] 开始处理省份: {province_name}")
                    
                    # 反爬虫延迟
                    await self._anti_crawler_delay()
                    
                    # 获取该省份启用的车站
                    enabled_stations = self.unified_config.get_enabled_stations(province_name)
                    if not enabled_stations:
                        logger.warning(f"⚠️ 省份 {province_name} 没有启用的车站")
                        continue
                        
                    logger.info(f"🚉 省份 {province_name} 将处理 {len(enabled_stations)} 个车站")
                    
                    province_timetables = 0
                    
                    for j, station_info in enumerate(enabled_stations, 1):
                        try:
                            station_name = station_info['name']
                            
                            logger.info(f"  🚉 [{j}/{len(enabled_stations)}] 处理车站: {station_name}")
                            
                            # 反爬虫延迟
                            await self._anti_crawler_delay()
                            
                            # 获取时刻表数据
                            timetables = await self.get_train_timetable(f"{self.base_url}{province_name.lower()}/{station_name.lower()}.htm")
                            
                            if timetables:
                                province_timetables += len(timetables)
                                total_timetables += len(timetables)
                                
                                logger.info(f"    ✅ 获取到 {len(timetables)} 条时刻表数据")
                            else:
                                logger.warning(f"    ⚠️ 未获取到时刻表数据")
                                
                        except Exception as e:
                            logger.error(f"    ❌ 处理车站 {station_name} 失败: {e}")
                            continue
                            
                    logger.info(f"✅ 省份 {province_name} 处理完成，共获取 {province_timetables} 条时刻表")
                    
                except Exception as e:
                    logger.error(f"❌ 处理省份 {province_name} 失败: {e}")
                    continue
                    
            logger.info(f"🎉 爬虫运行完成！总共获取 {total_timetables} 条时刻表数据")
            
        except Exception as e:
            logger.error(f"❌ 统一配置驱动爬虫运行失败: {e}")
            raise
            
    async def run_with_resume(self):
        """
        基于断点续传运行爬虫
        """
        try:
            if not self.unified_config or not self.resume_manager:
                logger.error("❌ 统一配置或断点续传管理器未初始化")
                return
                
            logger.info("🚀 开始基于断点续传运行爬虫...")
            
            # 获取断点续传位置
            resume_point = self.resume_manager.get_resume_point()
            logger.info(f"📍 断点续传位置: 省份={resume_point['current_province']}, 车站={resume_point['current_station']}")
            
            # 获取启用的省份
            enabled_provinces = self.unified_config.get_enabled_provinces()
            if not enabled_provinces:
                logger.warning("⚠️ 没有找到启用的省份")
                return
                
            # 从断点开始处理
            start_province = resume_point['current_province']
            if start_province:
                # 找到断点省份的位置
                start_index = 0
                for i, province_info in enumerate(enabled_provinces):
                    if province_info['name'] == start_province:
                        start_index = i
                        break
                enabled_provinces = enabled_provinces[start_index:]
                
            logger.info(f"📋 将处理 {len(enabled_provinces)} 个省份")
            
            total_timetables = 0
            
            for i, province_info in enumerate(enabled_provinces, 1):
                try:
                    province_name = province_info['name']
                    province_config = province_info['config']
                    
                    # 检查是否已完成
                    if self.resume_manager.is_province_completed(province_name):
                        logger.info(f"⏭️ 省份 {province_name} 已完成，跳过")
                        continue
                        
                    logger.info(f"🏛️ [{i}/{len(enabled_provinces)}] 开始处理省份: {province_name}")
                    
                    # 设置当前省份
                    self.resume_manager.set_current_province(province_name)
                    
                    # 反爬虫延迟
                    await self._anti_crawler_delay()
                    
                    # 获取该省份启用的车站
                    enabled_stations = self.unified_config.get_enabled_stations(province_name)
                    if not enabled_stations:
                        logger.warning(f"⚠️ 省份 {province_name} 没有启用的车站")
                        self.resume_manager.mark_province_completed(province_name, 0)
                        continue
                        
                    # 从断点开始处理车站
                    start_station = resume_point['current_station'] if resume_point['current_province'] == province_name else None
                    if start_station:
                        start_station_index = 0
                        for j, station_info in enumerate(enabled_stations):
                            if station_info['name'] == start_station:
                                start_station_index = j
                                break
                        enabled_stations = enabled_stations[start_station_index:]
                        
                    logger.info(f"🚉 省份 {province_name} 将处理 {len(enabled_stations)} 个车站")
                    
                    province_timetables = 0
                    
                    for j, station_info in enumerate(enabled_stations, 1):
                        try:
                            station_name = station_info['name']
                            
                            # 检查是否已完成
                            if self.resume_manager.is_station_completed(province_name, station_name):
                                logger.info(f"  ⏭️ 车站 {station_name} 已完成，跳过")
                                continue
                                
                            logger.info(f"  🚉 [{j}/{len(enabled_stations)}] 处理车站: {station_name}")
                            
                            # 设置当前车站
                            self.resume_manager.set_current_station(province_name, station_name)
                            
                            # 反爬虫延迟
                            await self._anti_crawler_delay()
                            
                            # 获取时刻表数据 - 直接使用配置文件中的URL
                            station_url = station_info.get('url', '')
                            if station_url:
                                timetables = await self.get_train_timetable(station_url)
                            else:
                                logger.warning(f"    ⚠️ 车站 {station_name} 没有配置URL")
                                timetables = []
                            
                            if timetables:
                                province_timetables += len(timetables)
                                total_timetables += len(timetables)
                                
                                # 实时写入Excel
                                if self.excel_writer:
                                    self.excel_writer.add_timetable_data(province_name, station_name, timetables)
                                
                                # 标记车站完成
                                self.resume_manager.mark_station_completed(province_name, station_name, len(timetables))
                                
                                logger.info(f"    ✅ 获取到 {len(timetables)} 条时刻表数据")
                            else:
                                # 标记车站失败
                                self.resume_manager.mark_station_failed(province_name, station_name, "未获取到数据")
                                logger.warning(f"    ⚠️ 未获取到时刻表数据")
                                
                        except Exception as e:
                            logger.error(f"    ❌ 处理车站 {station_name} 失败: {e}")
                            # 标记车站失败
                            self.resume_manager.mark_station_failed(province_name, station_name, str(e))
                            continue
                            
                    # 标记省份完成
                    self.resume_manager.mark_province_completed(province_name, province_timetables)
                    logger.info(f"✅ 省份 {province_name} 处理完成，共获取 {province_timetables} 条时刻表")
                    
                except Exception as e:
                    logger.error(f"❌ 处理省份 {province_name} 失败: {e}")
                    # 标记省份失败
                    self.resume_manager.mark_province_failed(province_name, str(e))
                    continue
                    
            logger.info(f"🎉 爬虫运行完成！总共获取 {total_timetables} 条时刻表数据")
            
            # 等待Excel写入完成
            if self.excel_writer:
                self.excel_writer.wait_for_completion()
                
        except Exception as e:
            logger.error(f"❌ 断点续传爬虫运行失败: {e}")
            raise
            
    async def _extract_timetable_alternative(self) -> List[Dict[str, Any]]:
        """备用方法：尝试其他方式提取时刻表数据"""
        try:
            # 查找包含列车信息的元素
            train_elements = await self.scraper.page.query_selector_all("div, p, span")
            timetable_data = []
            
            for element in train_elements:
                text = await element.text_content()
                if text and self._is_train_info(text):
                    # 解析列车信息
                    train_info = self._parse_train_text(text)
                    if train_info:
                        train_info['爬取时间'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        timetable_data.append(train_info)
            
            return timetable_data
            
        except Exception as e:
            logger.error(f"备用提取方法失败: {e}")
            return []
            
    def _is_train_info(self, text: str) -> bool:
        """判断文本是否包含列车信息"""
        train_patterns = [
            r'[GDCZTK]\d+',  # 列车车次
            r'\d{2}:\d{2}',   # 时间格式
            r'到达|发车|经停'
        ]
        
        for pattern in train_patterns:
            if re.search(pattern, text):
                return True
        return False
        
    def _parse_train_text(self, text: str) -> Optional[Dict[str, str]]:
        """解析列车信息文本"""
        try:
            # 提取车次
            train_number_match = re.search(r'([GDCZTK]\d+)', text)
            train_number = train_number_match.group(1) if train_number_match else ""
            
            # 提取时间
            time_matches = re.findall(r'(\d{2}:\d{2})', text)
            
            # 提取其他信息
            info = {
                '车次': train_number,
                '文本内容': text.strip(),
                '解析时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            if time_matches:
                info['时间1'] = time_matches[0]
                if len(time_matches) > 1:
                    info['时间2'] = time_matches[1]
            
            return info if train_number else None
            
        except Exception as e:
            logger.error(f"解析列车文本失败: {e}")
            return None
            
    async def scrape_all_data(self, max_provinces: int = 5, max_stations_per_province: int = 3) -> str:
        """爬取所有数据"""
        try:
            logger.info("开始爬取全国列车时刻表数据")
            
            # 获取省份列表
            provinces = await self.get_provinces_list()
            if not provinces:
                logger.error("无法获取省份列表")
                return ""
            
            all_data = []
            processed_provinces = 0
            
            for province in provinces[:max_provinces]:
                try:
                    logger.info(f"正在处理省份: {province['name']}")
                    
                    # 获取该省份的车站
                    stations = await self.get_stations_by_province(province['url'])
                    
                    processed_stations = 0
                    for station in stations[:max_stations_per_province]:
                        try:
                            logger.info(f"正在处理车站: {station['name']}")
                            
                            # 获取车站时刻表
                            timetable = await self.get_train_timetable(station['url'])
                            
                            # 添加省份和车站信息
                            for item in timetable:
                                item['省份'] = province['name']
                                item['车站'] = station['name']
                                item['车站URL'] = station['url']
                            
                            all_data.extend(timetable)
                            processed_stations += 1
                            
                            # 添加延迟避免请求过快
                            await asyncio.sleep(2)
                            
                        except Exception as e:
                            logger.error(f"处理车站 {station['name']} 失败: {e}")
                            continue
                    
                    processed_provinces += 1
                    logger.info(f"省份 {province['name']} 处理完成，共处理 {processed_stations} 个车站")
                    
                    # 添加延迟
                    await asyncio.sleep(3)
                    
                except Exception as e:
                    logger.error(f"处理省份 {province['name']} 失败: {e}")
                    continue
            
            # 导出数据
            if all_data:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"全国列车时刻表_{timestamp}.xlsx"
                
                file_path = self.exporter.export_to_excel(
                    data=all_data,
                    filename=filename,
                    sheet_name="列车时刻表"
                )
                
                logger.info(f"数据爬取完成，共获取 {len(all_data)} 条记录")
                logger.info(f"数据已保存到: {file_path}")
                
                return file_path
            else:
                logger.warning("未获取到任何数据")
                return ""
                
        except Exception as e:
            logger.error(f"爬取数据失败: {e}")
            return ""
            
    async def scrape_specific_station(self, station_name: str) -> str:
        """爬取指定车站的时刻表"""
        try:
            # 构建搜索URL
            search_url = f"{self.base_url}?station={station_name}"
            
            await self.scraper.navigate_to(search_url)
            await asyncio.sleep(3)
            
            # 提取时刻表数据
            timetable_data = await self.get_train_timetable(search_url)
            
            if timetable_data:
                # 添加车站信息
                for item in timetable_data:
                    item['车站'] = station_name
                    item['搜索URL'] = search_url
                
                # 导出数据
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{station_name}_列车时刻表_{timestamp}.xlsx"
                
                file_path = self.exporter.export_to_excel(
                    data=timetable_data,
                    filename=filename,
                    sheet_name="列车时刻表"
                )
                
                logger.info(f"车站 {station_name} 时刻表爬取完成，共获取 {len(timetable_data)} 条记录")
                return file_path
            else:
                logger.warning(f"未找到车站 {station_name} 的时刻表数据")
                return ""
                
        except Exception as e:
            logger.error(f"爬取车站 {station_name} 时刻表失败: {e}")
            return ""

    async def scrape_single_station(self, station_name: str) -> str:
        """爬取单个车站的时刻表（使用配置文件中的URL）"""
        try:
            if not self.unified_config:
                logger.error("❌ 需要统一配置管理器")
                return ""
            
            # 从配置中查找车站URL
            station_url = None
            station_province = None
            
            for province_name, province_data in self.unified_config.config.get("provinces", {}).items():
                stations = province_data.get("stations", {})
                if station_name in stations:
                    station_url = stations[station_name].get("url")
                    station_province = province_name
                    break
            
            if not station_url:
                logger.error(f"❌ 未找到车站 {station_name} 的配置信息")
                return ""
            
            logger.info(f"🚄 开始爬取车站: {station_name} (省份: {station_province})")
            
            # 反爬虫延迟
            await self._anti_crawler_delay()
            
            # 获取时刻表数据
            timetable_data = await self.get_train_timetable(station_url)
            
            if timetable_data:
                # 使用多工作表导出，即使只有一个车站
                station_data_dict = {station_name: timetable_data}
                
                # 导出数据
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{station_name}_列车时刻表_{timestamp}.xlsx"
                
                file_path = self.exporter.export_multiple_sheets(
                    data_dict=station_data_dict,
                    filename=filename
                )
                
                logger.info(f"✅ 车站 {station_name} 时刻表爬取完成，共获取 {len(timetable_data)} 条记录")
                logger.info(f"📁 文件保存至: {file_path}")
                logger.info(f"📊 创建了 1 个工作表: {station_name}")
                return file_path
            else:
                logger.warning(f"⚠️ 未找到车站 {station_name} 的时刻表数据")
                return ""
                
        except Exception as e:
            logger.error(f"❌ 爬取车站 {station_name} 时刻表失败: {e}")
            return ""

    async def scrape_province_stations(self, province_name: str) -> str:
        """爬取指定省份所有车站的时刻表"""
        try:
            if not self.unified_config:
                logger.error("❌ 需要统一配置管理器")
                return ""
            
            # 获取省份配置
            provinces = self.unified_config.config.get("provinces", {})
            if province_name not in provinces:
                logger.error(f"❌ 未找到省份 {province_name} 的配置信息")
                return ""
            
            province_data = provinces[province_name]
            stations = province_data.get("stations", {})
            
            if not stations:
                logger.warning(f"⚠️ 省份 {province_name} 没有配置车站信息")
                return ""
            
            logger.info(f"🚄 开始爬取省份: {province_name}，共 {len(stations)} 个车站")
            
            # 按车站分组数据
            station_data_dict = {}
            success_count = 0
            
            for station_name, station_info in stations.items():
                if not station_info.get("enabled", True):
                    continue
                
                station_url = station_info.get("url")
                if not station_url:
                    continue
                
                logger.info(f"📍 正在处理车站: {station_name}")
                
                # 反爬虫延迟
                await self._anti_crawler_delay()
                
                # 获取时刻表数据
                timetable_data = await self.get_train_timetable(station_url)
                
                if timetable_data:
                    # 按车站名称分组数据
                    station_data_dict[station_name] = timetable_data
                    success_count += 1
                    logger.info(f"✅ {station_name}: 获取到 {len(timetable_data)} 条记录")
                else:
                    logger.warning(f"⚠️ {station_name}: 未获取到数据")
            
            if station_data_dict:
                # 导出数据到多个工作表
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{province_name}_列车时刻表_{timestamp}.xlsx"
                
                file_path = self.exporter.export_multiple_sheets(
                    data_dict=station_data_dict,
                    filename=filename
                )
                
                total_records = sum(len(data) for data in station_data_dict.values())
                logger.info(f"✅ 省份 {province_name} 爬取完成，成功处理 {success_count} 个车站，共获取 {total_records} 条记录")
                logger.info(f"📁 文件保存至: {file_path}")
                logger.info(f"📊 创建了 {len(station_data_dict)} 个工作表")
                return file_path
            else:
                logger.warning(f"⚠️ 省份 {province_name} 未获取到任何时刻表数据")
                return ""
                
        except Exception as e:
            logger.error(f"❌ 爬取省份 {province_name} 时刻表失败: {e}")
            return ""

    async def scrape_all_enabled_provinces(self, progress_tracker=None) -> str:
        """根据配置文件爬取所有启用的省份和车站"""
        try:
            if not self.unified_config:
                logger.error("❌ 统一配置未加载")
                return ""
            
            # 设置进度跟踪器
            self.progress_tracker = progress_tracker
            
            config = self.unified_config.config
            provinces = config.get('provinces', {})
            
            if not provinces:
                logger.error("❌ 配置文件中没有省份信息")
                return ""
            
            # 获取所有启用的省份
            enabled_provinces = []
            for province_name, province_info in provinces.items():
                if province_info.get('enabled', False):
                    enabled_provinces.append({
                        'name': province_name,
                        'info': province_info
                    })
            
            if not enabled_provinces:
                logger.warning("⚠️ 配置文件中没有启用的省份")
                return ""
            
            # 检查断点续传
            if self.progress_tracker:
                resume_info = self.progress_tracker.get_resume_point()
                completed_provinces = resume_info.get('completed_provinces', [])
                completed_stations = resume_info.get('completed_stations', [])
                current_province = resume_info.get('current_province')
                
                if completed_provinces or completed_stations or current_province:
                    logger.info(f"🔄 检测到断点续传，已完成省份: {completed_provinces}")
                    logger.info(f"🔄 已完成车站: {completed_stations}")
                    if current_province:
                        logger.info(f"🔄 当前处理省份: {current_province}")
                    
                    # 过滤已完成的省份
                    enabled_provinces = [p for p in enabled_provinces if p['name'] not in completed_provinces]
                    
                    if not enabled_provinces:
                        logger.info("✅ 所有省份已完成，无需续传")
                        return ""
            
            # 初始化进度跟踪
            if self.progress_tracker:
                self.progress_tracker.progress["total_provinces"] = len(enabled_provinces)
                self.progress_tracker.progress["start_time"] = datetime.now().isoformat()
                self.progress_tracker.save_progress()
            
            logger.info(f"🚄 开始爬取 {len(enabled_provinces)} 个启用的省份")
            
            all_data = {}
            total_records = 0
            
            # 如果是断点续传，加载已完成的数据
            if self.progress_tracker:
                resume_info = self.progress_tracker.get_resume_point()
                completed_provinces = resume_info.get('completed_provinces', [])
                completed_stations = resume_info.get('completed_stations', [])
                
                # 如果有任何已完成的数据，就加载临时文件
                if completed_provinces or completed_stations:
                    logger.info(f"🔄 检测到已完成数据，开始加载临时文件...")
                    from pathlib import Path
                    # 查找最新的临时文件（按车站名命名的）
                    temp_dir = Path("output")
                    temp_files = list(temp_dir.glob("全国列车时刻表_*.xlsx"))
                    if temp_files:
                        # 按修改时间排序，取最新的
                        temp_file = max(temp_files, key=lambda f: f.stat().st_mtime)
                        logger.info(f"🔄 找到临时文件: {temp_file.name}")
                    else:
                        temp_file = None
                    if temp_file.exists():
                        try:
                            import pandas as pd
                            existing_data = pd.read_excel(temp_file, sheet_name=None)
                            for sheet_name, df in existing_data.items():
                                all_data[sheet_name] = df.to_dict('records')
                                total_records += len(df)
                                logger.info(f"🔄 加载已完成数据 {sheet_name}: {len(df)} 条")
                        except Exception as e:
                            logger.warning(f"⚠️ 加载已完成数据失败: {e}")
            
            for province in enabled_provinces:
                # 检查中断
                if self.interrupted:
                    logger.warning("⚠️ 检测到中断信号，停止爬取")
                    return ""  # 优雅退出，不抛出异常
                
                province_name = province['name']
                province_info = province['info']
                
                # 更新当前处理的省份
                if self.progress_tracker:
                    self.progress_tracker.set_current_province(province_name)
                
                stations = province_info.get('stations', {})
                
                if not stations:
                    logger.warning(f"⚠️ 省份 {province_name} 没有车站信息")
                    continue
                
                # 获取启用的车站
                enabled_stations = []
                for station_name, station_info in stations.items():
                    if station_info.get('enabled', False):
                        enabled_stations.append({
                            'name': station_name,
                            'url': station_info.get('url', ''),
                            'info': station_info
                        })
                
                if not enabled_stations:
                    logger.warning(f"⚠️ 省份 {province_name} 没有启用的车站")
                    continue
                
                logger.info(f"📍 省份 {province_name} 有 {len(enabled_stations)} 个启用的车站")
                
                # 初始化省份数据，如果已有数据则使用已有数据
                province_data = all_data.get(province_name, [])
                for station in enabled_stations:
                    # 检查断点续传：跳过已完成的车站
                    if self.progress_tracker and station['name'] in completed_stations:
                        logger.info(f"⏭️ 车站 {station['name']} 已完成，跳过")
                        continue
                    
                    # 检查中断
                    if self.interrupted:
                        logger.warning("⚠️ 检测到中断信号，停止爬取")
                        return ""  # 优雅退出，不抛出异常
                    
                    # 更新当前处理的车站
                    if self.progress_tracker:
                        self.progress_tracker.set_current_station(station['name'])
                    
                    try:
                        logger.info(f"🚄 正在爬取车站: {station['name']}")
                        
                        # 爬取车站数据
                        station_data = await self.get_train_timetable(station['url'])
                        
                        if station_data:
                            # 添加省份和车站信息
                            for item in station_data:
                                item['省份'] = province_name
                                item['车站'] = station['name']
                                # 确保"车站列车时刻表"列存在
                                if '车站列车时刻表' not in item:
                                    item['车站列车时刻表'] = f"{province_name}-{station['name']}"
                            
                            province_data.extend(station_data)
                            logger.info(f"✅ 车站 {station['name']} 获取到 {len(station_data)} 条数据")
                            
                            # 标记车站完成
                            if self.progress_tracker:
                                self.progress_tracker.mark_station_completed(station['name'])
                            
                            # 实时保存：每爬取一个车站就保存到同一个临时文件
                            if province_data:
                                all_data[province_name] = province_data
                                try:
                                    # 使用当前车站名作为临时文件名
                                    temp_filename = f"全国列车时刻表_{station['name']}"
                                    temp_file_path = self.exporter.export_multiple_sheets(
                                        data_dict=all_data,
                                        filename=temp_filename,
                                        include_timestamp=False  # 不添加时间戳
                                    )
                                    logger.info(f"💾 实时保存完成: {temp_file_path}")
                                except Exception as e:
                                    logger.warning(f"⚠️ 实时保存失败: {e}")
                        else:
                            logger.warning(f"⚠️ 车站 {station['name']} 没有获取到数据")
                        
                        # 反爬虫延迟
                        await self._anti_crawler_delay()
                        
                    except Exception as e:
                        logger.error(f"❌ 爬取车站 {station['name']} 失败: {e}")
                        continue
                
                if province_data:
                    all_data[province_name] = province_data
                    total_records += len(province_data)
                    logger.info(f"✅ 省份 {province_name} 完成，共 {len(province_data)} 条数据")
                    
                    # 标记省份完成
                    if self.progress_tracker:
                        self.progress_tracker.mark_province_completed(province_name)
                        
                        # 显示进度
                        progress = self.progress_tracker.get_progress_percentage()
                        logger.info(f"📊 总体进度: {progress:.1f}%")
                else:
                    logger.warning(f"⚠️ 省份 {province_name} 没有获取到任何数据")
            
            # 最终导出：重命名为正式文件名
            if all_data:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                final_filename = f"全国列车时刻表_{timestamp}"
                
                final_file_path = self.exporter.export_multiple_sheets(
                    data_dict=all_data,
                    filename=final_filename
                )
                
                # 清理临时文件
                try:
                    from pathlib import Path
                    temp_dir = Path("output")
                    temp_files = list(temp_dir.glob("全国列车时刻表_*.xlsx"))
                    for temp_file in temp_files:
                        # 跳过最终文件（包含时间戳的）
                        if "_" in temp_file.stem and len(temp_file.stem.split("_")) > 2:
                            continue
                        temp_file.unlink()
                        logger.info(f"🗑️ 已删除临时文件: {temp_file.name}")
                except Exception as e:
                    logger.warning(f"⚠️ 删除临时文件失败: {e}")
                
                logger.info(f"🎉 数据爬取完成！")
                logger.info(f"📊 共爬取 {len(enabled_provinces)} 个省份")
                logger.info(f"📊 共获取 {total_records} 条记录")
                logger.info(f"📁 数据已保存到: {final_file_path}")
                
                return final_file_path
            else:
                logger.warning("⚠️ 未获取到任何数据")
                return ""
                
        except Exception as e:
            logger.error(f"❌ 爬取数据失败: {e}")
            return ""


async def main():
    """主函数"""
    # 配置日志
    logger.add(
        "train_scraper.log",
        level="INFO",
        rotation="10 MB",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}"
    )
    
    async with TrainTimetableScraper() as scraper:
        try:
            # 选择爬取模式
            print("请选择爬取模式:")
            print("1. 爬取所有数据 (限制省份和车站数量)")
            print("2. 爬取指定车站")
            print("3. 仅获取省份和车站列表")
            
            choice = input("请输入选择 (1-3): ").strip()
            
            if choice == "1":
                max_provinces = int(input("最大省份数量 (默认5): ") or "5")
                max_stations = int(input("每省份最大车站数量 (默认3): ") or "3")
                
                file_path = await scraper.scrape_all_data(max_provinces, max_stations)
                if file_path:
                    print(f"数据已保存到: {file_path}")
                    
            elif choice == "2":
                station_name = input("请输入车站名称: ").strip()
                if station_name:
                    file_path = await scraper.scrape_specific_station(station_name)
                    if file_path:
                        print(f"数据已保存到: {file_path}")
                        
            elif choice == "3":
                provinces = await scraper.get_provinces_list()
                if provinces:
                    # 保存省份列表
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    filename = f"省份列表_{timestamp}.xlsx"
                    
                    file_path = scraper.exporter.export_to_excel(
                        data=provinces,
                        filename=filename,
                        sheet_name="省份列表"
                    )
                    print(f"省份列表已保存到: {file_path}")
                    
                    # 显示前几个省份的车站
                    for i, province in enumerate(provinces[:3]):
                        print(f"\n正在获取 {province['name']} 的车站列表...")
                        stations = await scraper.get_stations_by_province(province['url'])
                        print(f"{province['name']} 共有 {len(stations)} 个车站")
                        for station in stations[:5]:  # 显示前5个车站
                            print(f"  - {station['name']}")
                        if len(stations) > 5:
                            print(f"  ... 还有 {len(stations) - 5} 个车站")
            else:
                print("无效选择")
                
        except KeyboardInterrupt:
            print("\n用户中断操作")
        except Exception as e:
            logger.error(f"程序执行失败: {e}")


if __name__ == "__main__":
    asyncio.run(main())
