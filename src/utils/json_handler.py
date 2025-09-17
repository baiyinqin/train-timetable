"""
JSON数据处理模块

功能说明:
- 提供JSON文件的读写功能
- 支持数据格式化和美化输出
- 自动处理文件路径和时间戳
- 支持数据验证和错误处理
- 提供便捷的数据转换方法

主要类:
- JSONHandler: JSON数据处理器

作者: AI Assistant
版本: 2.0.0
更新时间: 2025-09-17
"""

import json
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from loguru import logger


class JSONHandler:
    """
    JSON数据处理器类
    
    功能:
    - 将爬取的数据保存为JSON格式
    - 提供JSON文件的读写功能
    - 支持数据格式化和美化输出
    - 自动处理文件路径和时间戳
    """
    
    def __init__(self, output_dir: str = "output"):
        """
        初始化JSON处理器
        
        Args:
            output_dir: 输出目录路径
        """
        self.output_dir = Path(output_dir)  # 输出目录
        self.output_dir.mkdir(exist_ok=True)  # 确保输出目录存在
        
    def save_to_json(self, 
                    data: List[Dict[str, Any]], 
                    filename: str,
                    include_timestamp: bool = True) -> str:
        """
        将数据保存为JSON文件
        
        Args:
            data: 要保存的数据列表
            filename: 文件名（不包含扩展名）
            include_timestamp: 是否在文件名中包含时间戳
            
        Returns:
            保存的文件路径
        """
        try:
            if not data:
                logger.warning("没有数据需要保存")
                return ""
                
            # 生成文件名
            if include_timestamp:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"{filename}_{timestamp}.json"
            else:
                filename = f"{filename}.json"
                
            file_path = self.output_dir / filename
            
            # 添加元数据
            json_data = {
                "metadata": {
                    "created_at": datetime.now().isoformat(),
                    "total_records": len(data),
                    "data_type": "train_timetable"
                },
                "data": data
            }
            
            # 保存为JSON文件
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
                
            logger.info(f"数据已保存到JSON文件: {file_path}")
            logger.info(f"共保存 {len(data)} 条记录")
            
            return str(file_path)
            
        except Exception as e:
            logger.error(f"保存JSON文件失败: {e}")
            raise
            
    def load_from_json(self, file_path: str) -> List[Dict[str, Any]]:
        """
        从JSON文件加载数据
        
        Args:
            file_path: JSON文件路径
            
        Returns:
            数据列表
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                json_data = json.load(f)
                
            if isinstance(json_data, dict) and 'data' in json_data:
                data = json_data['data']
                metadata = json_data.get('metadata', {})
                logger.info(f"从JSON文件加载 {len(data)} 条记录")
                logger.info(f"文件创建时间: {metadata.get('created_at', '未知')}")
                return data
            else:
                # 兼容旧格式
                return json_data if isinstance(json_data, list) else []
                
        except Exception as e:
            logger.error(f"加载JSON文件失败: {e}")
            return []
            
    def json_to_excel(self, json_file_path: str, excel_file_path: Optional[str] = None) -> str:
        """
        将JSON文件转换为Excel文件
        
        Args:
            json_file_path: JSON文件路径
            excel_file_path: Excel文件路径（可选）
            
        Returns:
            Excel文件路径
        """
        try:
            # 加载JSON数据
            data = self.load_from_json(json_file_path)
            if not data:
                logger.warning("JSON文件中没有数据")
                return ""
                
            # 生成Excel文件名
            if excel_file_path is None:
                json_path = Path(json_file_path)
                excel_file_path = self.output_dir / f"{json_path.stem}.xlsx"
                
            # 转换为DataFrame并保存
            df = pd.DataFrame(data)
            df.to_excel(excel_file_path, index=False, engine='openpyxl')
            
            logger.info(f"JSON数据已转换为Excel文件: {excel_file_path}")
            return str(excel_file_path)
            
        except Exception as e:
            logger.error(f"JSON转Excel失败: {e}")
            raise
            
    def merge_json_files(self, 
                        json_files: List[str], 
                        output_filename: str) -> str:
        """
        合并多个JSON文件
        
        Args:
            json_files: JSON文件路径列表
            output_filename: 输出文件名
            
        Returns:
            合并后的文件路径
        """
        try:
            all_data = []
            
            for json_file in json_files:
                data = self.load_from_json(json_file)
                all_data.extend(data)
                
            if all_data:
                file_path = self.save_to_json(all_data, output_filename)
                logger.info(f"合并了 {len(json_files)} 个JSON文件，共 {len(all_data)} 条记录")
                return file_path
            else:
                logger.warning("没有数据需要合并")
                return ""
                
        except Exception as e:
            logger.error(f"合并JSON文件失败: {e}")
            raise
            
    def get_json_summary(self, file_path: str) -> Dict[str, Any]:
        """
        获取JSON文件摘要信息
        
        Args:
            file_path: JSON文件路径
            
        Returns:
            摘要信息字典
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                json_data = json.load(f)
                
            if isinstance(json_data, dict) and 'data' in json_data:
                data = json_data['data']
                metadata = json_data.get('metadata', {})
                
                # 分析数据结构
                if data:
                    sample_record = data[0]
                    columns = list(sample_record.keys())
                else:
                    columns = []
                    
                summary = {
                    'file_path': file_path,
                    'file_size': Path(file_path).stat().st_size,
                    'total_records': len(data),
                    'columns': columns,
                    'created_at': metadata.get('created_at'),
                    'data_type': metadata.get('data_type')
                }
                
                return summary
            else:
                return {'error': 'Invalid JSON format'}
                
        except Exception as e:
            logger.error(f"获取JSON摘要失败: {e}")
            return {'error': str(e)}
            
    def filter_data(self, 
                   data: List[Dict[str, Any]], 
                   filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        根据条件过滤数据
        
        Args:
            data: 原始数据
            filters: 过滤条件字典
            
        Returns:
            过滤后的数据
        """
        try:
            filtered_data = []
            
            for record in data:
                match = True
                for key, value in filters.items():
                    if key not in record:
                        match = False
                        break
                    if isinstance(value, str):
                        if value.lower() not in str(record[key]).lower():
                            match = False
                            break
                    else:
                        if record[key] != value:
                            match = False
                            break
                            
                if match:
                    filtered_data.append(record)
                    
            logger.info(f"过滤前: {len(data)} 条记录，过滤后: {len(filtered_data)} 条记录")
            return filtered_data
            
        except Exception as e:
            logger.error(f"数据过滤失败: {e}")
            return data
