"""
列车时刻表爬虫配置文件
"""
import os
from dotenv import load_dotenv

load_dotenv()

# 浏览器配置
BROWSER_CONFIG = {
    'headless': os.getenv('HEADLESS', 'False').lower() == 'true',  # 默认显示浏览器
    'viewport': {'width': 1920, 'height': 1080},
    'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

# 爬虫配置
SCRAPER_CONFIG = {
    'timeout': int(os.getenv('TIMEOUT', '30000')),  # 30秒
    'wait_after_load': int(os.getenv('WAIT_AFTER_LOAD', '3000')),  # 3秒
    'max_retries': int(os.getenv('MAX_RETRIES', '3')),
    'delay_between_requests': int(os.getenv('DELAY_BETWEEN_REQUESTS', '2000'))  # 2秒
}

# 输出配置
OUTPUT_CONFIG = {
    'excel_file': os.getenv('EXCEL_FILE', '列车时刻表.xlsx'),
    'output_dir': os.getenv('OUTPUT_DIR', 'output'),
    'backup_enabled': os.getenv('BACKUP_ENABLED', 'True').lower() == 'true'
}

# 日志配置
LOG_CONFIG = {
    'level': os.getenv('LOG_LEVEL', 'INFO'),
    'file': os.getenv('LOG_FILE', 'train_scraper.log'),
    'rotation': os.getenv('LOG_ROTATION', '10 MB')
}
