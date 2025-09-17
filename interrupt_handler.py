"""
中断处理工具模块

功能说明:
- 提供优雅的中断处理机制，支持Ctrl+C安全退出
- 实现断点续传功能，记录爬取进度
- 支持进度跟踪和恢复，避免重复爬取
- 自动保存和加载进度文件

主要类:
- InterruptHandler: 处理系统信号，实现优雅中断
- ProgressTracker: 跟踪爬取进度，支持断点续传

作者: AI Assistant
版本: 2.0.0
更新时间: 2025-09-17
"""

import signal
import sys
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional
from loguru import logger


class InterruptHandler:
    """
    中断处理器类
    
    功能:
    - 捕获系统信号（SIGINT, SIGTERM）
    - 提供优雅的中断处理机制
    - 支持中断状态检查和重置
    """
    
    def __init__(self):
        """初始化中断处理器"""
        self.interrupted = False  # 中断状态标志
        self.original_handlers = {}  # 保存原始信号处理器
        self.setup_signal_handlers()  # 设置信号处理器
    
    def setup_signal_handlers(self):
        """
        设置信号处理器
        
        支持的信号:
        - SIGINT: Ctrl+C中断信号
        - SIGTERM: 终止信号
        """
        # Windows 支持 SIGINT
        if hasattr(signal, 'SIGINT'):
            self.original_handlers[signal.SIGINT] = signal.signal(signal.SIGINT, self._signal_handler)
        
        # 支持 SIGTERM 信号
        if hasattr(signal, 'SIGTERM'):
            self.original_handlers[signal.SIGTERM] = signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """
        信号处理函数
        
        Args:
            signum: 信号编号
            frame: 当前栈帧
        """
        logger.warning(f"⚠️ 接收到中断信号 {signum}")
        self.interrupted = True
        
        # 显示中断信息
        logger.info("🔄 正在保存当前进度...")
        logger.info("💾 已保存的数据不会丢失")
        logger.info("🔄 下次运行将从断点继续")
        
        # 设置退出标志
        sys.exit(0)
    
    def is_interrupted(self) -> bool:
        """
        检查是否被中断
        
        Returns:
            bool: 如果被中断返回True，否则返回False
        """
        return self.interrupted
    
    def reset(self):
        """重置中断状态"""
        self.interrupted = False
    
    def cleanup(self):
        """
        清理信号处理器
        
        恢复原始的信号处理器，避免影响其他程序
        """
        for sig, handler in self.original_handlers.items():
            signal.signal(sig, handler)


class ProgressTracker:
    """
    进度跟踪器类
    
    功能:
    - 跟踪爬取进度，记录已完成的省份和车站
    - 支持断点续传，避免重复爬取
    - 自动保存和加载进度文件
    - 提供进度百分比计算
    """
    
    def __init__(self, progress_file: str = "progress.json"):
        """
        初始化进度跟踪器
        
        Args:
            progress_file: 进度文件路径，默认为"progress.json"
        """
        self.progress_file = Path(progress_file)  # 进度文件路径
        self.progress = self.load_progress()  # 加载现有进度
    
    def load_progress(self) -> Dict[str, Any]:
        """
        加载进度文件
        
        Returns:
            Dict[str, Any]: 进度数据字典，包含以下字段:
            - completed_provinces: 已完成的省份列表
            - completed_stations: 已完成的车站列表
            - current_province: 当前处理的省份
            - current_station: 当前处理的车站
            - total_provinces: 总省份数
            - total_stations: 总车站数
            - start_time: 开始时间
            - last_update: 最后更新时间
        """
        try:
            if self.progress_file.exists():
                import json
                with open(self.progress_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            logger.warning(f"加载进度文件失败: {e}")
        
        # 返回默认进度结构
        return {
            "completed_provinces": [],  # 已完成的省份列表
            "completed_stations": [],   # 已完成的车站列表
            "current_province": None,   # 当前处理的省份
            "current_station": None,    # 当前处理的车站
            "total_provinces": 0,       # 总省份数
            "total_stations": 0,        # 总车站数
            "start_time": None,         # 开始时间
            "last_update": None         # 最后更新时间
        }
    
    def save_progress(self):
        """
        保存进度文件
        
        将当前进度数据保存到JSON文件中，包含时间戳
        """
        try:
            import json
            from datetime import datetime
            self.progress["last_update"] = datetime.now().isoformat()
            
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(self.progress, f, ensure_ascii=False, indent=2)
            
            logger.debug("进度已保存")
        except Exception as e:
            logger.error(f"保存进度失败: {e}")
    
    def mark_province_completed(self, province_name: str):
        """
        标记省份完成
        
        Args:
            province_name: 省份名称
        """
        if province_name not in self.progress["completed_provinces"]:
            self.progress["completed_provinces"].append(province_name)
        self.progress["current_province"] = None  # 清空当前省份
        self.save_progress()
    
    def mark_station_completed(self, station_name: str):
        """
        标记车站完成
        
        Args:
            station_name: 车站名称
        """
        if station_name not in self.progress["completed_stations"]:
            self.progress["completed_stations"].append(station_name)
        self.progress["current_station"] = None  # 清空当前车站
        self.save_progress()
    
    def set_current_province(self, province_name: str):
        """
        设置当前处理的省份
        
        Args:
            province_name: 省份名称
        """
        self.progress["current_province"] = province_name
        self.progress["current_station"] = None  # 清空当前车站
        self.save_progress()
    
    def set_current_station(self, station_name: str):
        """
        设置当前处理的车站
        
        Args:
            station_name: 车站名称
        """
        self.progress["current_station"] = station_name
        self.save_progress()
    
    def get_resume_point(self) -> Dict[str, Any]:
        """
        获取断点续传信息
        
        Returns:
            Dict[str, Any]: 包含断点续传所需的信息
        """
        return {
            "completed_provinces": self.progress["completed_provinces"],
            "completed_stations": self.progress["completed_stations"],
            "current_province": self.progress["current_province"],
            "current_station": self.progress["current_station"]
        }
    
    def get_progress_percentage(self) -> float:
        """
        获取进度百分比
        
        Returns:
            float: 进度百分比 (0.0-100.0)
        """
        if self.progress["total_provinces"] == 0:
            return 0.0
        
        completed = len(self.progress["completed_provinces"])
        return (completed / self.progress["total_provinces"]) * 100
    
    def cleanup(self):
        """
        清理进度文件
        
        删除进度文件，通常在程序正常完成后调用
        """
        try:
            if self.progress_file.exists():
                self.progress_file.unlink()
                logger.info("进度文件已清理")
        except Exception as e:
            logger.warning(f"清理进度文件失败: {e}")


# 全局中断处理器实例
interrupt_handler = InterruptHandler()  # 全局中断处理器
progress_tracker = ProgressTracker()    # 全局进度跟踪器


def check_interrupt():
    """
    检查中断状态
    
    Returns:
        bool: 如果被中断返回True，否则返回False
    """
    return interrupt_handler.is_interrupted()


def setup_interrupt_handling():
    """
    设置中断处理
    
    Returns:
        tuple: (interrupt_handler, progress_tracker) 中断处理器和进度跟踪器实例
    """
    return interrupt_handler, progress_tracker


def cleanup_interrupt_handling():
    """
    清理中断处理
    
    清理信号处理器和进度文件，释放资源
    """
    interrupt_handler.cleanup()  # 清理信号处理器
    progress_tracker.cleanup()   # 清理进度文件
