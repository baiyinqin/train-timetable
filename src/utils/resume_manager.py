"""
断点续传管理器
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from loguru import logger


class ResumeManager:
    """断点续传管理器"""
    
    def __init__(self, progress_file: str = "config/progress.json"):
        self.progress_file = Path(progress_file)
        self.progress_file.parent.mkdir(exist_ok=True)
        self.progress_data = self.load_progress()
        
    def load_progress(self) -> Dict[str, Any]:
        """加载进度数据"""
        try:
            if not self.progress_file.exists():
                return self._create_initial_progress()
                
            with open(self.progress_file, 'r', encoding='utf-8') as f:
                progress = json.load(f)
                
            logger.info(f"进度文件加载成功: {self.progress_file}")
            return progress
            
        except Exception as e:
            logger.error(f"加载进度文件失败: {e}")
            return self._create_initial_progress()
            
    def _create_initial_progress(self) -> Dict[str, Any]:
        """创建初始进度数据"""
        return {
            "metadata": {
                "created_at": datetime.now().isoformat(),
                "last_updated": datetime.now().isoformat(),
                "status": "running",
                "version": "1.0.0"
            },
            "current_province": None,
            "current_station": None,
            "completed_provinces": [],
            "completed_stations": [],
            "failed_provinces": [],
            "failed_stations": [],
            "total_timetables": 0,
            "session_stats": {
                "start_time": datetime.now().isoformat(),
                "last_activity": datetime.now().isoformat(),
                "total_requests": 0,
                "successful_requests": 0,
                "failed_requests": 0
            }
        }
        
    def save_progress(self):
        """保存进度数据"""
        try:
            self.progress_data["metadata"]["last_updated"] = datetime.now().isoformat()
            self.progress_data["session_stats"]["last_activity"] = datetime.now().isoformat()
            
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(self.progress_data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"保存进度文件失败: {e}")
            
    def get_resume_point(self) -> Dict[str, Any]:
        """获取断点续传位置"""
        return {
            "current_province": self.progress_data.get("current_province"),
            "current_station": self.progress_data.get("current_station"),
            "completed_provinces": self.progress_data.get("completed_provinces", []),
            "completed_stations": self.progress_data.get("completed_stations", [])
        }
        
    def set_current_province(self, province_name: str):
        """设置当前处理的省份"""
        self.progress_data["current_province"] = province_name
        self.save_progress()
        logger.info(f"设置当前省份: {province_name}")
        
    def set_current_station(self, province_name: str, station_name: str):
        """设置当前处理的车站"""
        self.progress_data["current_province"] = province_name
        self.progress_data["current_station"] = station_name
        self.save_progress()
        logger.info(f"设置当前车站: {province_name} - {station_name}")
        
    def mark_province_completed(self, province_name: str, timetables_count: int = 0):
        """标记省份完成"""
        if province_name not in self.progress_data["completed_provinces"]:
            self.progress_data["completed_provinces"].append(province_name)
            
        # 移除失败记录（如果存在）
        if province_name in self.progress_data["failed_provinces"]:
            self.progress_data["failed_provinces"].remove(province_name)
            
        self.progress_data["total_timetables"] += timetables_count
        self.progress_data["session_stats"]["successful_requests"] += 1
        self.save_progress()
        logger.info(f"省份 {province_name} 标记为完成，获取 {timetables_count} 条时刻表")
        
    def mark_station_completed(self, province_name: str, station_name: str, timetables_count: int = 0):
        """标记车站完成"""
        station_key = f"{province_name}:{station_name}"
        if station_key not in self.progress_data["completed_stations"]:
            self.progress_data["completed_stations"].append(station_key)
            
        # 移除失败记录（如果存在）
        if station_key in self.progress_data["failed_stations"]:
            self.progress_data["failed_stations"].remove(station_key)
            
        self.progress_data["total_timetables"] += timetables_count
        self.progress_data["session_stats"]["successful_requests"] += 1
        self.save_progress()
        logger.info(f"车站 {station_key} 标记为完成，获取 {timetables_count} 条时刻表")
        
    def mark_province_failed(self, province_name: str, error: str = ""):
        """标记省份失败"""
        if province_name not in self.progress_data["failed_provinces"]:
            self.progress_data["failed_provinces"].append(province_name)
            
        self.progress_data["session_stats"]["failed_requests"] += 1
        self.save_progress()
        logger.warning(f"省份 {province_name} 标记为失败: {error}")
        
    def mark_station_failed(self, province_name: str, station_name: str, error: str = ""):
        """标记车站失败"""
        station_key = f"{province_name}:{station_name}"
        if station_key not in self.progress_data["failed_stations"]:
            self.progress_data["failed_stations"].append(station_key)
            
        self.progress_data["session_stats"]["failed_requests"] += 1
        self.save_progress()
        logger.warning(f"车站 {station_key} 标记为失败: {error}")
        
    def increment_request_count(self):
        """增加请求计数"""
        self.progress_data["session_stats"]["total_requests"] += 1
        self.save_progress()
        
    def get_progress_summary(self) -> Dict[str, Any]:
        """获取进度摘要"""
        completed_provinces = len(self.progress_data.get("completed_provinces", []))
        completed_stations = len(self.progress_data.get("completed_stations", []))
        failed_provinces = len(self.progress_data.get("failed_provinces", []))
        failed_stations = len(self.progress_data.get("failed_stations", []))
        total_timetables = self.progress_data.get("total_timetables", 0)
        
        session_stats = self.progress_data.get("session_stats", {})
        
        return {
            "current_province": self.progress_data.get("current_province"),
            "current_station": self.progress_data.get("current_station"),
            "completed_provinces": completed_provinces,
            "completed_stations": completed_stations,
            "failed_provinces": failed_provinces,
            "failed_stations": failed_stations,
            "total_timetables": total_timetables,
            "session_stats": session_stats,
            "last_updated": self.progress_data.get("metadata", {}).get("last_updated")
        }
        
    def reset_progress(self):
        """重置进度"""
        self.progress_data = self._create_initial_progress()
        self.save_progress()
        logger.info("进度已重置")
        
    def is_province_completed(self, province_name: str) -> bool:
        """检查省份是否已完成"""
        return province_name in self.progress_data.get("completed_provinces", [])
        
    def is_station_completed(self, province_name: str, station_name: str) -> bool:
        """检查车站是否已完成"""
        station_key = f"{province_name}:{station_name}"
        return station_key in self.progress_data.get("completed_stations", [])
        
    def get_next_province_to_process(self, enabled_provinces: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """获取下一个需要处理的省份"""
        completed_provinces = set(self.progress_data.get("completed_provinces", []))
        
        for province_info in enabled_provinces:
            province_name = province_info['name']
            if province_name not in completed_provinces:
                return province_info
                
        return None
        
    def get_next_station_to_process(self, province_name: str, enabled_stations: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """获取下一个需要处理的车站"""
        completed_stations = set(self.progress_data.get("completed_stations", []))
        
        for station_info in enabled_stations:
            station_name = station_info['name']
            station_key = f"{province_name}:{station_name}"
            if station_key not in completed_stations:
                return station_info
                
        return None
