"""
基于Playwright的爬虫核心模块
"""
import asyncio
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from playwright.async_api import async_playwright, Browser, Page, BrowserContext
from loguru import logger
from ..config import config


class WebScraper:
    """Web爬虫类"""
    
    def __init__(self):
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.data: List[Dict[str, Any]] = []
        
    async def __aenter__(self):
        """异步上下文管理器入口"""
        await self.start_browser()
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口"""
        await self.close_browser()
        
    async def start_browser(self):
        """启动浏览器"""
        try:
            playwright = await async_playwright().start()
            self.browser = await playwright.chromium.launch(
                headless=config.BROWSER_CONFIG['headless']
            )
            self.context = await self.browser.new_context(
                viewport=config.BROWSER_CONFIG['viewport'],
                user_agent=config.BROWSER_CONFIG['user_agent']
            )
            self.page = await self.context.new_page()
            logger.info("浏览器启动成功")
        except Exception as e:
            logger.error(f"启动浏览器失败: {e}")
            raise
            
    async def close_browser(self):
        """关闭浏览器"""
        try:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            logger.info("浏览器已关闭")
        except Exception as e:
            logger.error(f"关闭浏览器失败: {e}")
            
    async def navigate_to(self, url: str, wait_for_selector: Optional[str] = None):
        """导航到指定URL"""
        try:
            logger.info(f"正在访问: {url}")
            await self.page.goto(url, timeout=config.SCRAPER_CONFIG['timeout'])
            
            if wait_for_selector:
                await self.page.wait_for_selector(wait_for_selector, timeout=config.SCRAPER_CONFIG['timeout'])
                
            # 等待页面加载完成
            await asyncio.sleep(config.SCRAPER_CONFIG['wait_after_load'] / 1000)
            logger.info(f"页面加载完成: {url}")
            
        except Exception as e:
            logger.error(f"访问页面失败 {url}: {e}")
            raise
            
    async def extract_data(self, selectors: Dict[str, str]) -> Dict[str, Any]:
        """根据选择器提取数据"""
        try:
            data = {}
            for key, selector in selectors.items():
                try:
                    element = await self.page.query_selector(selector)
                    if element:
                        text_content = await element.text_content()
                        data[key] = text_content.strip() if text_content else ""
                    else:
                        data[key] = ""
                        logger.warning(f"未找到选择器: {selector}")
                except Exception as e:
                    logger.error(f"提取数据失败 {key}: {e}")
                    data[key] = ""
            return data
        except Exception as e:
            logger.error(f"数据提取失败: {e}")
            return {}
            
    async def extract_multiple_data(self, container_selector: str, item_selectors: Dict[str, str]) -> List[Dict[str, Any]]:
        """提取多个相似元素的数据"""
        try:
            items = await self.page.query_selector_all(container_selector)
            data_list = []
            
            for item in items:
                item_data = {}
                for key, selector in item_selectors.items():
                    try:
                        element = await item.query_selector(selector)
                        if element:
                            text_content = await element.text_content()
                            item_data[key] = text_content.strip() if text_content else ""
                        else:
                            item_data[key] = ""
                    except Exception as e:
                        logger.error(f"提取项目数据失败 {key}: {e}")
                        item_data[key] = ""
                data_list.append(item_data)
                
            logger.info(f"成功提取 {len(data_list)} 条数据")
            return data_list
        except Exception as e:
            logger.error(f"批量数据提取失败: {e}")
            return []
            
    async def click_element(self, selector: str, wait_for_selector: Optional[str] = None):
        """点击元素"""
        try:
            await self.page.click(selector)
            if wait_for_selector:
                await self.page.wait_for_selector(wait_for_selector, timeout=config.SCRAPER_CONFIG['timeout'])
            await asyncio.sleep(config.SCRAPER_CONFIG['delay_between_requests'] / 1000)
            logger.info(f"点击元素成功: {selector}")
        except Exception as e:
            logger.error(f"点击元素失败 {selector}: {e}")
            raise
            
    async def scroll_to_bottom(self, pause_time: float = 1.0):
        """滚动到页面底部"""
        try:
            await self.page.evaluate("""
                () => {
                    return new Promise((resolve) => {
                        let totalHeight = 0;
                        const distance = 100;
                        const timer = setInterval(() => {
                            const scrollHeight = document.body.scrollHeight;
                            window.scrollBy(0, distance);
                            totalHeight += distance;
                            
                            if(totalHeight >= scrollHeight){
                                clearInterval(timer);
                                resolve();
                            }
                        }, 100);
                    });
                }
            """)
            await asyncio.sleep(pause_time)
            logger.info("页面滚动到底部完成")
        except Exception as e:
            logger.error(f"页面滚动失败: {e}")
            
    def add_data(self, data: Dict[str, Any]):
        """添加数据到列表"""
        data['scraped_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        self.data.append(data)
        
    def add_multiple_data(self, data_list: List[Dict[str, Any]]):
        """批量添加数据"""
        for data in data_list:
            self.add_data(data)
            
    def get_data(self) -> List[Dict[str, Any]]:
        """获取所有数据"""
        return self.data.copy()
        
    def clear_data(self):
        """清空数据"""
        self.data.clear()
