"""
统一配置管理器模块

功能说明:
- 管理统一的配置文件 (config/unified_config.json)
- 提供配置的加载、保存、访问功能
- 支持反爬虫配置管理
- 提供省份和车站配置的便捷访问方法
- 支持配置验证和默认值设置

主要类:
- UnifiedConfigManager: 统一配置管理器

作者: AI Assistant
版本: 2.0.0
更新时间: 2025-09-17
"""

import json
import random
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from loguru import logger


class UnifiedConfigManager:
    """
    统一配置管理器类
    
    功能:
    - 加载和保存统一配置文件
    - 提供配置项的便捷访问方法
    - 管理反爬虫配置
    - 处理省份和车站配置
    """
    
    def __init__(self, config_file: str = "config/unified_config.json"):
        """
        初始化配置管理器
        
        Args:
            config_file: 配置文件路径，默认为"config/unified_config.json"
        """
        self.config_file = Path(config_file)  # 配置文件路径
        self.config = self.load_config()      # 加载配置
        
    def load_config(self) -> Dict[str, Any]:
        """
        加载配置文件
        
        Returns:
            Dict[str, Any]: 配置数据字典，如果加载失败返回空字典
        """
        try:
            if not self.config_file.exists():
                logger.error(f"配置文件不存在: {self.config_file}")
                return {}
                
            with open(self.config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
                
            logger.info(f"配置文件加载成功: {self.config_file}")
            return config
            
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            return {}
            
    def save_config(self):
        """
        保存配置文件
        
        将当前配置保存到JSON文件中，并更新最后修改时间
        """
        try:
            # 更新最后修改时间
            self.config['metadata']['last_updated'] = datetime.now().isoformat()
            
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
                
            logger.info("配置文件保存成功")
            
        except Exception as e:
            logger.error(f"保存配置文件失败: {e}")
            
    def get_anti_crawler_config(self) -> Dict[str, Any]:
        """
        获取反爬虫配置
        
        Returns:
            Dict[str, Any]: 反爬虫配置字典
        """
        return self.config.get('anti_scraping', {})
        
    def get_scraper_config(self) -> Dict[str, Any]:
        """
        获取爬虫配置
        
        Returns:
            Dict[str, Any]: 爬虫配置字典
        """
        return self.config.get('scraper_config', {})
        
    def get_data_config(self) -> Dict[str, Any]:
        """
        获取数据配置
        
        Returns:
            Dict[str, Any]: 数据配置字典
        """
        return self.config.get('data_config', {})
        
    def get_enabled_provinces(self) -> List[Dict[str, Any]]:
        """
        获取启用的省份列表
        
        Returns:
            List[Dict[str, Any]]: 启用的省份列表，按优先级排序
        """
        provinces_config = self.config.get('provinces', {})
        enabled_provinces = []
        
        # 遍历所有省份，筛选启用的省份
        for province_name, province_config in provinces_config.items():
            if province_config.get('enabled', False):
                enabled_provinces.append({
                    'name': province_name,
                    'config': province_config
                })
                
        # 按优先级排序
        enabled_provinces.sort(key=lambda x: x['config'].get('priority', 999))
        return enabled_provinces
        
    def get_enabled_stations(self, province_name: str) -> List[Dict[str, Any]]:
        """
        获取指定省份启用的车站列表
        
        Args:
            province_name: 省份名称
            
        Returns:
            List[Dict[str, Any]]: 启用的车站列表，按优先级排序，受max_stations限制
        """
        provinces_config = self.config.get('provinces', {})
        province_config = provinces_config.get(province_name, {})
        stations_config = province_config.get('stations', {})
        
        enabled_stations = []
        # 遍历所有车站，筛选启用的车站
        for station_name, station_config in stations_config.items():
            if station_config.get('enabled', False):
                enabled_stations.append({
                    'name': station_name,
                    'url': station_config.get('url', ''),
                    'config': station_config
                })
                
        # 按优先级排序
        enabled_stations.sort(key=lambda x: x['config'].get('priority', 999))
        
        # 限制数量
        max_stations = province_config.get('max_stations', 10)
        return enabled_stations[:max_stations]
        
    def set_province_enabled(self, province_name: str, enabled: bool):
        """设置省份启用状态"""
        provinces_config = self.config.get('provinces', {})
        if province_name in provinces_config:
            provinces_config[province_name]['enabled'] = enabled
            self.save_config()
            logger.info(f"省份 {province_name} 设置为 {'启用' if enabled else '禁用'}")
        else:
            logger.warning(f"省份 {province_name} 不存在")
            
    def set_station_enabled(self, province_name: str, station_name: str, enabled: bool):
        """设置车站启用状态"""
        provinces_config = self.config.get('provinces', {})
        if province_name in provinces_config:
            stations_config = provinces_config[province_name].get('stations', {})
            if station_name in stations_config:
                stations_config[station_name]['enabled'] = enabled
                self.save_config()
                logger.info(f"车站 {province_name}-{station_name} 设置为 {'启用' if enabled else '禁用'}")
            else:
                logger.warning(f"车站 {station_name} 在省份 {province_name} 中不存在")
        else:
            logger.warning(f"省份 {province_name} 不存在")
            
    def get_random_user_agent(self) -> str:
        """获取随机User-Agent"""
        user_agents = self.get_anti_crawler_config().get('user_agents', [])
        if user_agents:
            return random.choice(user_agents)
        return "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        
    def get_random_delay(self) -> float:
        """获取随机延迟时间"""
        anti_config = self.get_anti_crawler_config()
        min_delay = anti_config.get('min_delay', 3)
        max_delay = anti_config.get('max_delay', 8)
        return random.uniform(min_delay, max_delay)
        
    def get_request_interval(self) -> float:
        """获取请求间隔时间"""
        interval_config = self.get_anti_crawler_config().get('request_interval', {})
        min_interval = interval_config.get('min_seconds', 1)
        max_interval = interval_config.get('max_seconds', 3)
        return random.uniform(min_interval, max_interval)
        
    def get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        headers = self.get_anti_crawler_config().get('headers', {})
        headers['User-Agent'] = self.get_random_user_agent()
        return headers
        
    def get_retry_config(self) -> Dict[str, Any]:
        """获取重试配置"""
        anti_config = self.get_anti_crawler_config()
        return {
            'max_retries': anti_config.get('max_retries', 3),
            'retry_delay': anti_config.get('retry_delay', 5),
            'timeout': anti_config.get('request_timeout', 30)
        }
    
    def get_page_load_delay(self) -> float:
        """获取页面加载延迟"""
        anti_config = self.get_anti_crawler_config()
        return anti_config.get('page_load_delay', 2)
    
    def should_randomize_delay(self) -> bool:
        """是否随机化延迟"""
        anti_config = self.get_anti_crawler_config()
        return anti_config.get('randomize_delay', True)
        
    def get_browser_config(self) -> Dict[str, Any]:
        """获取浏览器配置"""
        scraper_config = self.get_scraper_config()
        return {
            'headless': scraper_config.get('headless', False),
            'viewport': scraper_config.get('viewport', {'width': 1920, 'height': 1080}),
            'user_agent': self.get_random_user_agent()
        }
        
    def get_progress_summary(self) -> Dict[str, Any]:
        """获取进度摘要"""
        provinces_config = self.config.get('provinces', {})
        
        total_provinces = len(provinces_config)
        enabled_provinces = len([p for p in provinces_config.values() if p.get('enabled', False)])
        
        total_stations = 0
        enabled_stations = 0
        
        for province_config in provinces_config.values():
            stations = province_config.get('stations', {})
            total_stations += len(stations)
            enabled_stations += len([s for s in stations.values() if s.get('enabled', False)])
            
        return {
            'total_provinces': total_provinces,
            'enabled_provinces': enabled_provinces,
            'total_stations': total_stations,
            'enabled_stations': enabled_stations,
            'progress_percentage': round((enabled_provinces / total_provinces * 100), 2) if total_provinces > 0 else 0,
            'last_updated': self.config.get('metadata', {}).get('last_updated', '未知')
        }
        
    def list_provinces(self) -> List[Dict[str, Any]]:
        """列出所有省份"""
        provinces_config = self.config.get('provinces', {})
        provinces = []
        
        for province_name, province_config in provinces_config.items():
            enabled_stations = len([s for s in province_config.get('stations', {}).values() if s.get('enabled', False)])
            total_stations = len(province_config.get('stations', {}))
            
            provinces.append({
                'name': province_name,
                'enabled': province_config.get('enabled', False),
                'priority': province_config.get('priority', 999),
                'enabled_stations': enabled_stations,
                'total_stations': total_stations,
                'max_stations': province_config.get('max_stations', 10)
            })
            
        # 按优先级排序
        provinces.sort(key=lambda x: x['priority'])
        return provinces
        
    def list_stations(self, province_name: str) -> List[Dict[str, Any]]:
        """列出指定省份的车站"""
        provinces_config = self.config.get('provinces', {})
        province_config = provinces_config.get(province_name, {})
        stations_config = province_config.get('stations', {})
        
        stations = []
        for station_name, station_config in stations_config.items():
            stations.append({
                'name': station_name,
                'enabled': station_config.get('enabled', False),
                'priority': station_config.get('priority', 999)
            })
            
        # 按优先级排序
        stations.sort(key=lambda x: x['priority'])
        return stations
        
    def enable_all_provinces(self):
        """启用所有省份"""
        provinces_config = self.config.get('provinces', {})
        for province_name in provinces_config:
            provinces_config[province_name]['enabled'] = True
        self.save_config()
        logger.info("已启用所有省份")
        
    def disable_all_provinces(self):
        """禁用所有省份"""
        provinces_config = self.config.get('provinces', {})
        for province_name in provinces_config:
            provinces_config[province_name]['enabled'] = False
        self.save_config()
        logger.info("已禁用所有省份")
        
    def enable_all_stations(self, province_name: str = None):
        """启用所有车站或指定省份的车站"""
        provinces_config = self.config.get('provinces', {})
        
        if province_name:
            if province_name in provinces_config:
                stations_config = provinces_config[province_name].get('stations', {})
                for station_name in stations_config:
                    stations_config[station_name]['enabled'] = True
                self.save_config()
                logger.info(f"已启用省份 {province_name} 的所有车站")
            else:
                logger.warning(f"省份 {province_name} 不存在")
        else:
            for province_config in provinces_config.values():
                stations_config = province_config.get('stations', {})
                for station_name in stations_config:
                    stations_config[station_name]['enabled'] = True
            self.save_config()
            logger.info("已启用所有车站")
            
    def disable_all_stations(self, province_name: str = None):
        """禁用所有车站或指定省份的车站"""
        provinces_config = self.config.get('provinces', {})
        
        if province_name:
            if province_name in provinces_config:
                stations_config = provinces_config[province_name].get('stations', {})
                for station_name in stations_config:
                    stations_config[station_name]['enabled'] = False
                self.save_config()
                logger.info(f"已禁用省份 {province_name} 的所有车站")
            else:
                logger.warning(f"省份 {province_name} 不存在")
        else:
            for province_config in provinces_config.values():
                stations_config = province_config.get('stations', {})
                for station_name in stations_config:
                    stations_config[station_name]['enabled'] = False
            self.save_config()
            logger.info("已禁用所有车站")
