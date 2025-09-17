"""
Excel数据导出模块

功能说明:
- 提供Excel文件导出功能
- 支持单工作表和多工作表导出
- 自动处理列顺序和格式化
- 支持时间戳文件名生成
- 集成标准列定义，确保输出一致性

主要类:
- ExcelExporter: Excel数据导出器

作者: AI Assistant
版本: 2.0.0
更新时间: 2025-09-17
"""

import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from loguru import logger
from ..config import config


class ExcelExporter:
    """
    Excel数据导出类
    
    功能:
    - 将爬取的数据导出为Excel文件
    - 支持单工作表和多工作表格式
    - 自动处理列顺序和格式化
    - 支持时间戳文件名生成
    """
    
    def __init__(self):
        """
        初始化Excel导出器
        
        创建输出目录并设置基本配置
        """
        self.output_dir = Path(config.OUTPUT_CONFIG['output_dir'])  # 输出目录
        self.output_dir.mkdir(exist_ok=True)  # 确保输出目录存在
        
    def export_to_excel(self, 
                       data: List[Dict[str, Any]], 
                       filename: Optional[str] = None,
                       sheet_name: str = "数据",
                       include_timestamp: bool = True) -> str:
        """
        将数据导出到Excel文件
        
        Args:
            data: 要导出的数据列表
            filename: 文件名，如果为None则使用配置中的默认文件名
            sheet_name: 工作表名称
            include_timestamp: 是否在文件名中包含时间戳
            
        Returns:
            导出的文件路径
        """
        try:
            if not data:
                logger.warning("没有数据需要导出")
                return ""
                
            # 生成文件名
            if filename is None:
                filename = config.OUTPUT_CONFIG['excel_file']
                
            if include_timestamp:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                name_parts = filename.rsplit('.', 1)
                if len(name_parts) == 2:
                    filename = f"{name_parts[0]}_{timestamp}.{name_parts[1]}"
                else:
                    filename = f"{filename}_{timestamp}.xlsx"
                    
            file_path = self.output_dir / filename
            
            # 创建DataFrame（确保列顺序正确）
            df = self._create_ordered_dataframe(data)
            
            # 备份现有文件
            if config.OUTPUT_CONFIG['backup_enabled'] and file_path.exists():
                self._backup_file(file_path)
                
            # 导出到Excel
            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name=sheet_name, index=False)
                
                # 获取工作表对象以进行格式化
                worksheet = writer.sheets[sheet_name]
                self._format_worksheet(worksheet, df)
                
            logger.info(f"数据已成功导出到: {file_path}")
            logger.info(f"共导出 {len(data)} 条记录")
            
            return str(file_path)
            
        except Exception as e:
            logger.error(f"导出Excel文件失败: {e}")
            raise
            
    def export_multiple_sheets(self, 
                              data_dict: Dict[str, List[Dict[str, Any]]], 
                              filename: Optional[str] = None,
                              include_timestamp: bool = True) -> str:
        """
        将多个数据集导出到同一个Excel文件的不同工作表
        
        Args:
            data_dict: 字典，键为工作表名称，值为数据列表
            filename: 文件名
            include_timestamp: 是否在文件名中包含时间戳
            
        Returns:
            导出的文件路径
        """
        try:
            if not data_dict:
                logger.warning("没有数据需要导出")
                return ""
                
            # 生成文件名
            if filename is None:
                filename = config.OUTPUT_CONFIG['excel_file']
                
            if include_timestamp:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                name_parts = filename.rsplit('.', 1)
                if len(name_parts) == 2:
                    filename = f"{name_parts[0]}_{timestamp}.{name_parts[1]}"
                else:
                    filename = f"{filename}_{timestamp}.xlsx"
            else:
                # 确保文件名有.xlsx扩展名
                if not filename.endswith('.xlsx'):
                    filename = f"{filename}.xlsx"
                    
            file_path = self.output_dir / filename
            
            # 备份现有文件
            if config.OUTPUT_CONFIG['backup_enabled'] and file_path.exists():
                self._backup_file(file_path)
                
            # 导出到Excel
            with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                for sheet_name, data in data_dict.items():
                    if data:  # 只导出非空数据
                        # 确保列顺序按照标准顺序排列
                        df = self._create_ordered_dataframe(data)
                        df.to_excel(writer, sheet_name=sheet_name, index=False)
                        
                        # 格式化工作表
                        worksheet = writer.sheets[sheet_name]
                        self._format_worksheet(worksheet, df)
                        
            total_records = sum(len(data) for data in data_dict.values() if data)
            logger.info(f"数据已成功导出到: {file_path}")
            logger.info(f"共导出 {total_records} 条记录到 {len(data_dict)} 个工作表")
            
            return str(file_path)
            
        except Exception as e:
            logger.error(f"导出多工作表Excel文件失败: {e}")
            raise
            
    def _create_ordered_dataframe(self, data: List[Dict[str, Any]]) -> pd.DataFrame:
        """创建按标准顺序排列的DataFrame"""
        if not data:
            return pd.DataFrame()
        
        # 从爬虫类导入标准列定义
        from ..scrapers.train_timetable_scraper import TrainTimetableScraper
        standard_columns = TrainTimetableScraper.STANDARD_COLUMNS
        
        # 创建DataFrame
        df = pd.DataFrame(data)
        
        # 重新排列列顺序，确保按照标准顺序
        ordered_columns = []
        for col in standard_columns:
            if col in df.columns:
                ordered_columns.append(col)
        
        # 添加其他可能存在的列（如省份、车站等）
        for col in df.columns:
            if col not in ordered_columns:
                ordered_columns.append(col)
        
        # 重新排列DataFrame的列
        df = df[ordered_columns]
        
        return df
    
    def _backup_file(self, file_path: Path):
        """备份现有文件"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_path = file_path.parent / f"{file_path.stem}_backup_{timestamp}{file_path.suffix}"
            file_path.rename(backup_path)
            logger.info(f"已备份原文件到: {backup_path}")
        except Exception as e:
            logger.warning(f"备份文件失败: {e}")
            
    def _format_worksheet(self, worksheet, df: pd.DataFrame):
        """格式化工作表"""
        try:
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            
            # 设置标题行样式
            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            header_alignment = Alignment(horizontal="center", vertical="center")
            
            # 设置边框
            thin_border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )
            
            # 应用标题行样式
            for col_num, column_title in enumerate(df.columns, 1):
                cell = worksheet.cell(row=1, column=col_num)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
                cell.border = thin_border
                
            # 自动调整列宽
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                        
                adjusted_width = min(max_length + 2, 50)  # 最大宽度限制为50
                worksheet.column_dimensions[column_letter].width = adjusted_width
                
            # 为所有数据单元格添加边框
            for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
                for cell in row:
                    cell.border = thin_border
                    
            logger.info("工作表格式化完成")
            
        except Exception as e:
            logger.warning(f"格式化工作表失败: {e}")
            
    def get_export_summary(self, file_path: str) -> Dict[str, Any]:
        """获取导出文件摘要信息"""
        try:
            path = Path(file_path)
            if not path.exists():
                return {}
                
            # 读取Excel文件获取信息
            excel_file = pd.ExcelFile(file_path)
            
            summary = {
                'file_path': str(path),
                'file_size': path.stat().st_size,
                'created_time': datetime.fromtimestamp(path.stat().st_ctime),
                'modified_time': datetime.fromtimestamp(path.stat().st_mtime),
                'sheets': {}
            }
            
            for sheet_name in excel_file.sheet_names:
                df = pd.read_excel(file_path, sheet_name=sheet_name)
                summary['sheets'][sheet_name] = {
                    'rows': len(df),
                    'columns': len(df.columns),
                    'column_names': list(df.columns)
                }
                
            return summary
            
        except Exception as e:
            logger.error(f"获取导出摘要失败: {e}")
            return {}
