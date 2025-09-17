"""
配置管理模块
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from loguru import logger


class ConfigManager:
    """配置管理器"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self.config_dir.mkdir(exist_ok=True)
        
        # 配置文件路径
        self.provinces_config_file = self.config_dir / "provinces_config.json"
        self.stations_config_file = self.config_dir / "stations_config.json"
        self.progress_file = self.config_dir / "progress.json"
        
    def create_provinces_config(self, provinces_data: List[Dict[str, Any]]) -> str:
        """
        创建省份配置文件
        
        Args:
            provinces_data: 省份数据列表
            
        Returns:
            配置文件路径
        """
        try:
            config_data = {
                "metadata": {
                    "created_at": datetime.now().isoformat(),
                    "total_provinces": len(provinces_data),
                    "description": "省份爬取配置"
                },
                "provinces": []
            }
            
            for province in provinces_data:
                province_config = {
                    "name": province["name"],
                    "url": province["url"],
                    "enabled": True,  # 默认启用
                    "priority": 1,    # 优先级 1-5，1最高
                    "max_stations": 10,  # 每个省份最大车站数
                    "status": "pending",  # pending, in_progress, completed, failed
                    "created_at": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat()
                }
                config_data["provinces"].append(province_config)
            
            with open(self.provinces_config_file, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, ensure_ascii=False, indent=2)
                
            logger.info(f"省份配置文件已创建: {self.provinces_config_file}")
            return str(self.provinces_config_file)
            
        except Exception as e:
            logger.error(f"创建省份配置文件失败: {e}")
            raise
            
    def create_stations_config(self, province_name: str, stations_data: List[Dict[str, Any]]) -> str:
        """
        创建车站配置文件
        
        Args:
            province_name: 省份名称
            stations_data: 车站数据列表
            
        Returns:
            配置文件路径
        """
        try:
            config_data = {
                "metadata": {
                    "created_at": datetime.now().isoformat(),
                    "province": province_name,
                    "total_stations": len(stations_data),
                    "description": f"{province_name}省车站爬取配置"
                },
                "stations": []
            }
            
            for station in stations_data:
                station_config = {
                    "name": station["name"],
                    "url": station["url"],
                    "enabled": True,  # 默认启用
                    "priority": 1,    # 优先级 1-5，1最高
                    "status": "pending",  # pending, in_progress, completed, failed
                    "created_at": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat()
                }
                config_data["stations"].append(station_config)
            
            # 为每个省份创建单独的车站配置文件
            stations_config_file = self.config_dir / f"stations_{province_name}_config.json"
            
            with open(stations_config_file, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, ensure_ascii=False, indent=2)
                
            logger.info(f"车站配置文件已创建: {stations_config_file}")
            return str(stations_config_file)
            
        except Exception as e:
            logger.error(f"创建车站配置文件失败: {e}")
            raise
            
    def load_provinces_config(self) -> Dict[str, Any]:
        """加载省份配置"""
        try:
            if not self.provinces_config_file.exists():
                return {}
                
            with open(self.provinces_config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
                
        except Exception as e:
            logger.error(f"加载省份配置失败: {e}")
            return {}
            
    def load_stations_config(self, province_name: str) -> Dict[str, Any]:
        """加载指定省份的车站配置"""
        try:
            stations_config_file = self.config_dir / f"stations_{province_name}_config.json"
            if not stations_config_file.exists():
                return {}
                
            with open(stations_config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
                
        except Exception as e:
            logger.error(f"加载车站配置失败: {e}")
            return {}
            
    def get_enabled_provinces(self) -> List[Dict[str, Any]]:
        """获取启用的省份列表"""
        config = self.load_provinces_config()
        if not config or 'provinces' not in config:
            return []
            
        enabled_provinces = [
            province for province in config['provinces'] 
            if province.get('enabled', True)
        ]
        
        # 按优先级排序
        enabled_provinces.sort(key=lambda x: x.get('priority', 1))
        return enabled_provinces
        
    def get_enabled_stations(self, province_name: str) -> List[Dict[str, Any]]:
        """获取指定省份启用的车站列表"""
        config = self.load_stations_config(province_name)
        if not config or 'stations' not in config:
            return []
            
        enabled_stations = [
            station for station in config['stations'] 
            if station.get('enabled', True)
        ]
        
        # 按优先级排序
        enabled_stations.sort(key=lambda x: x.get('priority', 1))
        return enabled_stations
        
    def update_province_status(self, province_name: str, status: str, **kwargs):
        """更新省份状态"""
        try:
            config = self.load_provinces_config()
            if not config or 'provinces' not in config:
                return
                
            for province in config['provinces']:
                if province['name'] == province_name:
                    province['status'] = status
                    province['updated_at'] = datetime.now().isoformat()
                    for key, value in kwargs.items():
                        province[key] = value
                    break
                    
            with open(self.provinces_config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"更新省份状态失败: {e}")
            
    def update_station_status(self, province_name: str, station_name: str, status: str, **kwargs):
        """更新车站状态"""
        try:
            config = self.load_stations_config(province_name)
            if not config or 'stations' not in config:
                return
                
            for station in config['stations']:
                if station['name'] == station_name:
                    station['status'] = status
                    station['updated_at'] = datetime.now().isoformat()
                    for key, value in kwargs.items():
                        station[key] = value
                    break
                    
            stations_config_file = self.config_dir / f"stations_{province_name}_config.json"
            with open(stations_config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"更新车站状态失败: {e}")
            
    def save_progress(self, progress_data: Dict[str, Any]):
        """保存进度信息"""
        try:
            progress_data['updated_at'] = datetime.now().isoformat()
            
            with open(self.progress_file, 'w', encoding='utf-8') as f:
                json.dump(progress_data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"保存进度失败: {e}")
            
    def load_progress(self) -> Dict[str, Any]:
        """加载进度信息"""
        try:
            if not self.progress_file.exists():
                return {}
                
            with open(self.progress_file, 'r', encoding='utf-8') as f:
                return json.load(f)
                
        except Exception as e:
            logger.error(f"加载进度失败: {e}")
            return {}
            
    def get_progress_summary(self) -> Dict[str, Any]:
        """获取进度摘要"""
        try:
            provinces_config = self.load_provinces_config()
            progress = self.load_progress()
            
            if not provinces_config or 'provinces' not in provinces_config:
                return {"error": "没有找到省份配置"}
                
            provinces = provinces_config['provinces']
            total_provinces = len(provinces)
            completed_provinces = len([p for p in provinces if p.get('status') == 'completed'])
            in_progress_provinces = len([p for p in provinces if p.get('status') == 'in_progress'])
            failed_provinces = len([p for p in provinces if p.get('status') == 'failed'])
            pending_provinces = len([p for p in provinces if p.get('status') == 'pending'])
            
            summary = {
                "total_provinces": total_provinces,
                "completed_provinces": completed_provinces,
                "in_progress_provinces": in_progress_provinces,
                "failed_provinces": failed_provinces,
                "pending_provinces": pending_provinces,
                "progress_percentage": round((completed_provinces / total_provinces * 100), 2) if total_provinces > 0 else 0,
                "last_updated": progress.get('updated_at', '未知')
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"获取进度摘要失败: {e}")
            return {"error": str(e)}
            
    def reset_progress(self):
        """重置进度"""
        try:
            # 重置省份状态
            config = self.load_provinces_config()
            if config and 'provinces' in config:
                for province in config['provinces']:
                    province['status'] = 'pending'
                    province['updated_at'] = datetime.now().isoformat()
                    
                with open(self.provinces_config_file, 'w', encoding='utf-8') as f:
                    json.dump(config, f, ensure_ascii=False, indent=2)
                    
            # 重置车站状态
            for config_file in self.config_dir.glob("stations_*_config.json"):
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                        
                    if 'stations' in config:
                        for station in config['stations']:
                            station['status'] = 'pending'
                            station['updated_at'] = datetime.now().isoformat()
                            
                    with open(config_file, 'w', encoding='utf-8') as f:
                        json.dump(config, f, ensure_ascii=False, indent=2)
                        
                except Exception as e:
                    logger.warning(f"重置车站配置失败 {config_file}: {e}")
                    
            # 删除进度文件
            if self.progress_file.exists():
                self.progress_file.unlink()
                
            logger.info("进度已重置")
            
        except Exception as e:
            logger.error(f"重置进度失败: {e}")
