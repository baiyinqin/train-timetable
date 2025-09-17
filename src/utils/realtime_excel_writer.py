"""
实时Excel写入器模块

功能说明:
- 提供实时Excel文件写入功能
- 使用多线程异步写入，避免阻塞主程序
- 支持队列机制，确保数据写入的可靠性
- 自动处理Excel文件初始化和格式化
- 支持优雅停止和资源清理

主要类:
- RealtimeExcelWriter: 实时Excel写入器

作者: AI Assistant
版本: 2.0.0
更新时间: 2025-09-17
"""

import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from loguru import logger
import threading
import queue


class RealtimeExcelWriter:
    """
    实时Excel写入器类
    
    功能:
    - 实时将爬取的数据写入Excel文件
    - 使用多线程异步写入，提高性能
    - 支持队列机制，确保数据不丢失
    - 自动处理Excel文件格式和初始化
    """
    
    def __init__(self, output_file: str = "output/train_timetables.xlsx", auto_init: bool = True):
        """
        初始化实时Excel写入器
        
        Args:
            output_file: 输出Excel文件路径
            auto_init: 是否自动初始化Excel文件和启动写入线程
        """
        self.output_file = Path(output_file)  # 输出文件路径
        self.output_file.parent.mkdir(exist_ok=True)  # 确保输出目录存在
        
        # 创建写入队列和线程控制
        self.write_queue = queue.Queue()  # 写入队列
        self.writer_thread = None         # 写入线程
        self.stop_writing = False         # 停止写入标志
        
        # 只有在需要时才初始化Excel文件和启动线程
        if auto_init:
            # 初始化Excel文件
            self._initialize_excel_file()
            
            # 启动写入线程
            self._start_writer_thread()
        
    def _initialize_excel_file(self):
        """初始化Excel文件"""
        try:
            if not self.output_file.exists():
                # 创建空的DataFrame
                empty_df = pd.DataFrame(columns=[
                    '省份', '车站', '车次', '列车类型', '始发站', '经过站', '终点站',
                    '发车时间', '到达时间', '爬取时间', '数据来源'
                ])
                empty_df.to_excel(self.output_file, index=False, engine='openpyxl')
                logger.info(f"Excel文件初始化完成: {self.output_file}")
            else:
                logger.info(f"Excel文件已存在: {self.output_file}")
                
        except Exception as e:
            logger.error(f"初始化Excel文件失败: {e}")
            
    def _start_writer_thread(self):
        """启动写入线程"""
        self.writer_thread = threading.Thread(target=self._writer_worker, daemon=True)
        self.writer_thread.start()
        logger.info("Excel写入线程已启动")
        
    def _writer_worker(self):
        """写入工作线程"""
        while not self.stop_writing:
            try:
                # 从队列获取数据
                data_batch = self.write_queue.get(timeout=1)
                
                if data_batch is None:  # 停止信号
                    break
                    
                # 写入数据
                self._write_batch_to_excel(data_batch)
                self.write_queue.task_done()
                
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Excel写入线程错误: {e}")
                
    def _write_batch_to_excel(self, data_batch: List[Dict[str, Any]]):
        """批量写入数据到Excel"""
        try:
            # 读取现有数据
            existing_df = pd.read_excel(self.output_file, engine='openpyxl')
            
            # 创建新数据DataFrame
            new_data = []
            for item in data_batch:
                new_data.append({
                    '省份': item.get('province', ''),
                    '车站': item.get('station', ''),
                    '车次': item.get('train_number', ''),
                    '列车类型': item.get('train_type', ''),
                    '始发站': item.get('start_station', ''),
                    '经过站': item.get('pass_station', ''),
                    '终点站': item.get('end_station', ''),
                    '发车时间': item.get('departure_time', ''),
                    '到达时间': item.get('arrival_time', ''),
                    '爬取时间': item.get('scraped_at', datetime.now().isoformat()),
                    '数据来源': item.get('source', 'qq.ip138.com')
                })
                
            new_df = pd.DataFrame(new_data)
            
            # 合并数据
            combined_df = pd.concat([existing_df, new_df], ignore_index=True)
            
            # 写入Excel文件
            combined_df.to_excel(self.output_file, index=False, engine='openpyxl')
            
            logger.info(f"成功写入 {len(new_data)} 条记录到Excel文件")
            
        except Exception as e:
            logger.error(f"写入Excel文件失败: {e}")
            
    def add_timetable_data(self, province_name: str, station_name: str, timetables: List[Dict[str, Any]]):
        """添加时刻表数据"""
        try:
            # 准备数据批次
            data_batch = []
            for timetable in timetables:
                data_batch.append({
                    'province': province_name,
                    'station': station_name,
                    'train_number': timetable.get('车次', ''),
                    'train_type': timetable.get('列车类型', ''),
                    'start_station': timetable.get('始发站', ''),
                    'pass_station': timetable.get('经过站', ''),
                    'end_station': timetable.get('终点站', ''),
                    'departure_time': timetable.get('发车时间', ''),
                    'arrival_time': timetable.get('到达时间', ''),
                    'scraped_at': datetime.now().isoformat(),
                    'source': 'qq.ip138.com'
                })
                
            # 添加到写入队列
            self.write_queue.put(data_batch)
            
        except Exception as e:
            logger.error(f"添加时刻表数据失败: {e}")
            
    def add_single_timetable(self, province_name: str, station_name: str, timetable: Dict[str, Any]):
        """添加单条时刻表数据"""
        self.add_timetable_data(province_name, station_name, [timetable])
        
    def get_file_info(self) -> Dict[str, Any]:
        """获取文件信息"""
        try:
            if self.output_file.exists():
                file_size = self.output_file.stat().st_size
                df = pd.read_excel(self.output_file, engine='openpyxl')
                return {
                    'file_path': str(self.output_file),
                    'file_size': file_size,
                    'total_records': len(df),
                    'last_modified': datetime.fromtimestamp(self.output_file.stat().st_mtime).isoformat()
                }
            else:
                return {'error': '文件不存在'}
                
        except Exception as e:
            return {'error': str(e)}
            
    def wait_for_completion(self, timeout: int = 30):
        """等待写入完成"""
        try:
            self.write_queue.join()
            logger.info("所有数据写入完成")
        except Exception as e:
            logger.error(f"等待写入完成失败: {e}")
            
    def stop(self):
        """停止写入器"""
        try:
            self.stop_writing = True
            self.write_queue.put(None)  # 发送停止信号
            
            if self.writer_thread and self.writer_thread.is_alive():
                self.writer_thread.join(timeout=5)
                
            logger.info("Excel写入器已停止")
            
        except Exception as e:
            logger.error(f"停止Excel写入器失败: {e}")
            
    def __del__(self):
        """析构函数"""
        self.stop()
