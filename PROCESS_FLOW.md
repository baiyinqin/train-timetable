# 🚄 列车时刻表爬虫流程说明

## 📋 整体流程图

```mermaid
graph TD
    A[程序启动] --> B[初始化配置]
    B --> C[检查断点续传]
    C --> D{是否有断点?}
    D -->|是| E[加载已完成数据]
    D -->|否| F[开始全新爬取]
    E --> G[获取启用的省份列表]
    F --> G
    G --> H[遍历省份]
    H --> I[获取省份的车站列表]
    I --> J[遍历车站]
    J --> K[爬取车站时刻表]
    K --> L[数据标准化]
    L --> M[实时保存到Excel]
    M --> N[反爬虫延迟]
    N --> O{还有车站?}
    O -->|是| J
    O -->|否| P{还有省份?}
    P -->|是| H
    P -->|否| Q[生成最终文件]
    Q --> R[清理临时文件]
    R --> S[程序结束]
    
    T[用户中断Ctrl+C] --> U[保存进度]
    U --> V[生成中断文件]
    V --> W[优雅退出]
```

## 🔄 详细流程说明

### 1. 程序启动阶段

#### 1.1 环境初始化
```python
# main.py
async def main():
    # 设置中断处理
    setup_interrupt_handling()
    
    # 创建进度跟踪器
    progress_tracker = ProgressTracker()
    
    # 创建爬虫实例
    async with TrainTimetableScraper(save_json=False, enable_realtime_excel=False) as scraper:
```

**执行步骤**：
1. 激活conda环境 (`train-timetable`)
2. 检查配置文件是否存在
3. 初始化日志系统
4. 设置信号处理器（处理Ctrl+C中断）

#### 1.2 配置加载
```python
# 加载统一配置文件
config_manager = UnifiedConfigManager()
enabled_provinces = config_manager.get_enabled_provinces()
```

**配置文件结构**：
```json
{
  "provinces": {
    "北京": {
      "enabled": true,
      "priority": 1,
      "max_stations": 10,
      "stations": {
        "北京北": {
          "enabled": true,
          "url": "https://qq.ip138.com/train/beijing/beijingbei.htm"
        }
      }
    }
  }
}
```

### 2. 断点续传检查

#### 2.1 检查进度文件
```python
if self.progress_tracker:
    resume_info = self.progress_tracker.get_resume_point()
    completed_provinces = resume_info.get('completed_provinces', [])
    completed_stations = resume_info.get('completed_stations', [])
```

**进度文件结构** (`progress.json`)：
```json
{
  "completed_provinces": ["北京"],
  "completed_stations": ["北京北", "北京东"],
  "current_province": "天津",
  "current_station": "天津站",
  "last_updated": "2025-09-17T10:30:00"
}
```

#### 2.2 加载已完成数据
```python
# 查找最新的临时文件
temp_files = list(temp_dir.glob("全国列车时刻表_*.xlsx"))
temp_file = max(temp_files, key=lambda f: f.stat().st_mtime)

# 加载已有数据
existing_data = pd.read_excel(temp_file, sheet_name=None)
for sheet_name, df in existing_data.items():
    all_data[sheet_name] = df.to_dict('records')
```

### 3. 数据爬取阶段

#### 3.1 省份遍历
```python
for province in enabled_provinces:
    province_name = province['name']
    province_info = province['info']
    
    # 更新当前处理的省份
    if self.progress_tracker:
        self.progress_tracker.set_current_province(province_name)
```

#### 3.2 车站遍历
```python
for station in enabled_stations:
    # 检查断点续传：跳过已完成的车站
    if self.progress_tracker and station['name'] in completed_stations:
        logger.info(f"⏭️ 车站 {station['name']} 已完成，跳过")
        continue
    
    # 更新当前处理的车站
    if self.progress_tracker:
        self.progress_tracker.set_current_station(station['name'])
```

#### 3.3 网页爬取
```python
async def get_train_timetable(self, station_url: str) -> List[Dict[str, Any]]:
    # 1. 页面导航
    await self.scraper.navigate_to(station_url)
    
    # 2. 等待页面加载
    page_delay = self.unified_config.get_page_load_delay()
    await asyncio.sleep(page_delay)
    
    # 3. 获取车站名称
    station_name = await self._get_station_name_from_page()
    
    # 4. 查找时刻表表格
    tables = await self.scraper.page.query_selector_all("table")
```

#### 3.4 数据提取
```python
# 使用JavaScript直接提取表格数据
table_data = await table.evaluate("""
    () => {
        const rows = Array.from(document.querySelectorAll('tr'));
        const headerRows = 2;  // 跳过2行表头
        return rows.slice(headerRows).map(row => {
            const cells = Array.from(row.querySelectorAll('td, th'));
            return cells.map(cell => {
                const text = cell.textContent || '';
                return text.trim();
            });
        });
    }
""")
```

#### 3.5 数据标准化
```python
def _standardize_timetable_data(self, row_data: Dict[str, str], province_name: str = None, station_name: str = None) -> Dict[str, str]:
    standardized = {}
    
    # 使用标准列定义
    standard_fields = self.STANDARD_COLUMNS[:-1]  # 排除最后一列
    
    # 直接映射到标准字段
    for i, field in enumerate(standard_fields):
        if i in row_data:
            value = row_data[i]
            if value and value.strip() and value != '-':
                standardized[field] = value.strip()
    
    # 添加"车站列车时刻表"列
    if province_name and station_name:
        standardized['车站列车时刻表'] = f"{province_name}-{station_name}"
    
    return standardized
```

### 4. 实时保存阶段

#### 4.1 数据收集
```python
if station_data:
    # 添加省份和车站信息
    for item in station_data:
        item['省份'] = province_name
        item['车站'] = station['name']
        if '车站列车时刻表' not in item:
            item['车站列车时刻表'] = f"{province_name}-{station['name']}"
    
    province_data.extend(station_data)
```

#### 4.2 实时Excel保存
```python
# 每爬取一个车站就保存到同一个临时文件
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
```

#### 4.3 进度更新
```python
# 标记车站完成
if self.progress_tracker:
    self.progress_tracker.mark_station_completed(station['name'])

# 显示进度
progress = self.progress_tracker.get_progress_percentage()
logger.info(f"📊 总体进度: {progress:.1f}%")
```

### 5. 反爬虫机制

#### 5.1 随机延迟
```python
async def _anti_crawler_delay(self):
    if self.unified_config:
        if self.unified_config.should_randomize_delay():
            delay = self.unified_config.get_random_delay()  # 2-5秒随机延迟
        else:
            anti_config = self.unified_config.get_anti_crawler_config()
            delay = anti_config.get('min_delay', 3)
        
        logger.info(f"⏳ 反爬虫延迟: {delay:.2f}秒")
        await asyncio.sleep(delay)
```

#### 5.2 用户代理轮换
```python
def get_random_user_agent(self) -> str:
    user_agents = self.config.get('user_agents', [])
    if user_agents:
        return random.choice(user_agents)
    return "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36..."
```

### 6. 中断处理

#### 6.1 信号捕获
```python
def _setup_signal_handlers(self):
    def signal_handler(signum, frame):
        logger.warning("⚠️ 接收到中断信号，正在保存数据...")
        self.interrupted = True
        
        # 保存进度
        if self.progress_tracker:
            self.progress_tracker.save_progress()
        
        # 中断时生成正式文件
        self._create_final_file_on_interrupt()
        
        # 直接退出程序
        os._exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
```

#### 6.2 中断文件生成
```python
def _create_final_file_on_interrupt(self):
    # 查找最新的临时文件
    temp_files = list(temp_dir.glob("全国列车时刻表_*.xlsx"))
    if temp_files:
        temp_file = max(temp_files, key=lambda f: f.stat().st_mtime)
        
        # 生成正式文件名
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        final_filename = f"全国列车时刻表_中断保存_{timestamp}.xlsx"
        final_file = Path("output") / final_filename
        
        # 重命名临时文件为正式文件
        temp_file.rename(final_file)
```

### 7. 最终文件生成

#### 7.1 数据汇总
```python
# 最终导出：重命名为正式文件名
if all_data:
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    final_filename = f"全国列车时刻表_{timestamp}"
    
    final_file_path = self.exporter.export_multiple_sheets(
        data_dict=all_data,
        filename=final_filename
    )
```

#### 7.2 临时文件清理
```python
# 清理临时文件
temp_files = list(temp_dir.glob("全国列车时刻表_*.xlsx"))
for temp_file in temp_files:
    # 跳过最终文件（包含时间戳的）
    if "_" in temp_file.stem and len(temp_file.stem.split("_")) > 2:
        continue
    temp_file.unlink()
    logger.info(f"🗑️ 已删除临时文件: {temp_file.name}")
```

## 📁 文件生成流程

### 临时文件命名规则
```
全国列车时刻表_车站名.xlsx
例如：全国列车时刻表_北京北.xlsx
```

### 最终文件命名规则
```
全国列车时刻表_YYYYMMDD_HHMMSS.xlsx
例如：全国列车时刻表_20250917_170933.xlsx
```

### 中断文件命名规则
```
全国列车时刻表_中断保存_YYYYMMDD_HHMMSS.xlsx
例如：全国列车时刻表_中断保存_20250917_170538.xlsx
```

## 🔄 断点续传流程

### 续传检查点
1. **省份级别**：检查 `completed_provinces` 列表
2. **车站级别**：检查 `completed_stations` 列表
3. **数据级别**：加载临时Excel文件中的已有数据

### 续传逻辑
```python
# 跳过已完成的省份
enabled_provinces = [p for p in enabled_provinces if p['name'] not in completed_provinces]

# 跳过已完成的车站
if self.progress_tracker and station['name'] in completed_stations:
    logger.info(f"⏭️ 车站 {station['name']} 已完成，跳过")
    continue

# 加载已有数据
if completed_provinces or completed_stations:
    existing_data = pd.read_excel(temp_file, sheet_name=None)
    for sheet_name, df in existing_data.items():
        all_data[sheet_name] = df.to_dict('records')
```

## 📊 数据流转换

### 原始网页数据
```html
<table>
  <tr><th>车次</th><th>列车类型</th><th>始发站</th>...</tr>
  <tr><th>站点名</th><th>发车时间</th><th>站点名</th>...</tr>
  <tr><td>G1</td><td>高速动车</td><td>北京南</td>...</tr>
</table>
```

### 标准化数据
```python
{
    '车次': 'G1',
    '列车类型': '高速动车',
    '始发站': '北京南',
    '始发站发车时间': '06:00',
    '经过站': '天津南',
    '经过站到达时间': '06:30',
    '经过站发车时间': '06:32',
    '终点站': '上海虹桥',
    '终点站到达时间': '11:30',
    '车站列车时刻表': '北京-北京南'
}
```

### Excel输出格式
```
| 车次 | 列车类型 | 始发站 | 始发站发车时间 | 经过站 | 经过站到达时间 | 经过站发车时间 | 终点站 | 终点站到达时间 | 车站列车时刻表 |
|------|----------|--------|----------------|--------|----------------|----------------|--------|----------------|----------------|
| G1   | 高速动车 | 北京南 | 06:00          | 天津南 | 06:30          | 06:32          | 上海虹桥 | 11:30          | 北京-北京南    |
```

## ⚡ 性能优化点

### 1. 内存优化
- 流式处理，避免一次性加载大量数据
- 及时释放不需要的对象
- 使用生成器减少内存占用

### 2. 网络优化
- 随机延迟避免被反爬虫检测
- 用户代理轮换
- 请求重试机制
- 连接池复用

### 3. 存储优化
- 实时保存避免数据丢失
- 增量更新减少重复爬取
- 文件压缩和清理

## 🛡️ 错误处理机制

### 1. 网络错误
```python
try:
    await self.scraper.navigate_to(station_url)
except TimeoutError:
    # 重试逻辑
    if attempt < max_retries - 1:
        await asyncio.sleep(retry_delay)
        continue
```

### 2. 数据错误
```python
try:
    data = parse_data(raw_data)
except ValueError:
    # 数据验证和修复
    logger.warning(f"数据解析失败，跳过该行")
    continue
```

### 3. 系统错误
```python
try:
    save_to_file(data)
except IOError:
    # 文件操作错误处理
    logger.error(f"文件保存失败: {e}")
    return ""
```

## 📈 监控和日志

### 日志级别
- **INFO**: 正常流程信息
- **WARNING**: 警告信息（如数据缺失）
- **ERROR**: 错误信息（如网络失败）
- **DEBUG**: 调试信息（详细执行过程）

### 关键监控点
1. **进度监控**: 实时显示爬取进度
2. **性能监控**: 记录处理时间和内存使用
3. **错误监控**: 统计失败率和错误类型
4. **数据监控**: 验证数据完整性和准确性

## 🎯 事件处理机制

### 1. 系统信号事件

#### 1.1 信号处理器设置
```python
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
```

#### 1.2 支持的信号类型
- **SIGINT**: Ctrl+C中断信号（Windows/Linux/Mac）
- **SIGTERM**: 终止信号（Linux/Mac）

#### 1.3 信号处理流程
```
用户按Ctrl+C → 捕获SIGINT信号 → 设置中断标志 → 保存进度 → 生成中断文件 → 优雅退出
```

### 2. 异步事件处理

#### 2.1 异步上下文管理器
```python
async def __aenter__(self):
    """异步上下文管理器入口"""
    if self.unified_config:
        browser_config = self.unified_config.get_browser_config()
        self.scraper = WebScraper()
        await self.scraper.start_browser()
    else:
        self.scraper = WebScraper()
        await self.scraper.start_browser()
    return self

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
```

#### 2.2 异步事件类型
- **浏览器启动事件**: `await self.scraper.start_browser()`
- **页面导航事件**: `await self.scraper.navigate_to(url)`
- **数据提取事件**: `await self.scraper.page.query_selector_all()`
- **JavaScript执行事件**: `await self.scraper.page.evaluate()`
- **延迟等待事件**: `await asyncio.sleep(delay)`
- **浏览器关闭事件**: `await self.scraper.close_browser()`

### 3. 页面事件处理

#### 3.1 DOM查询事件
```python
# 查找省份链接
province_links = await self.scraper.page.query_selector_all("a[href*='/train/']")

# 查找车站链接
station_links = await self.scraper.page.query_selector_all("a[href*='/train/']")

# 查找表格
tables = await self.scraper.page.query_selector_all("table")

# 查找表格行
rows = await table.query_selector_all("tr")

# 查找表格单元格
cells = await row.query_selector_all("td")
```

#### 3.2 页面交互事件
```python
# 页面滚动事件
await self.scraper.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

# 获取元素属性事件
href = await link.get_attribute('href')
text = await link.text_content()

# 获取页面标题事件
title = await self.scraper.page.title()
```

#### 3.3 JavaScript执行事件
```python
# 表格数据提取事件
table_data = await table.evaluate("""
    () => {
        const rows = Array.from(document.querySelectorAll('tr'));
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
```

### 4. 数据事件处理

#### 4.1 数据验证事件
```python
def _is_valid_timetable_row(self, row_data: Dict[str, str]) -> bool:
    """检查是否是有效的时刻表行"""
    values = list(row_data.values())
    
    # 检查是否包含车次信息
    has_train_number = any(
        value.startswith(prefix) for value in values 
        for prefix in ['G', 'D', 'K', 'T', 'Z', 'C', 'S']
    )
    
    # 检查是否包含时间信息
    has_time = any(':' in value for value in values)
    
    # 检查是否包含站点信息
    has_station = any(len(value) > 1 and not value.isdigit() for value in values)
    
    return has_train_number and has_time and has_station and any(values)
```

#### 4.2 数据标准化事件
```python
def _standardize_timetable_data(self, row_data: Dict[str, str], province_name: str = None, station_name: str = None) -> Dict[str, str]:
    """标准化时刻表数据格式"""
    standardized = {}
    
    # 使用标准列定义
    standard_fields = self.STANDARD_COLUMNS[:-1]
    
    # 直接映射到标准字段
    for i, field in enumerate(standard_fields):
        if i in row_data:
            value = row_data[i]
            if value and value.strip() and value != '-':
                standardized[field] = value.strip()
    
    # 添加"车站列车时刻表"列
    if province_name and station_name:
        standardized['车站列车时刻表'] = f"{province_name}-{station_name}"
    
    return standardized
```

### 5. 文件事件处理

#### 5.1 文件保存事件
```python
# 实时保存事件
temp_file_path = self.exporter.export_multiple_sheets(
    data_dict=all_data,
    filename=temp_filename,
    include_timestamp=False
)

# 最终文件保存事件
final_file_path = self.exporter.export_multiple_sheets(
    data_dict=all_data,
    filename=final_filename
)
```

#### 5.2 文件操作事件
```python
# 文件重命名事件
temp_file.rename(final_file)

# 文件删除事件
temp_file.unlink()

# 文件查找事件
temp_files = list(temp_dir.glob("全国列车时刻表_*.xlsx"))
```

### 6. 进度事件处理

#### 6.1 进度更新事件
```python
# 标记车站完成事件
if self.progress_tracker:
    self.progress_tracker.mark_station_completed(station['name'])

# 标记省份完成事件
if self.progress_tracker:
    self.progress_tracker.mark_province_completed(province_name)

# 设置当前处理位置事件
if self.progress_tracker:
    self.progress_tracker.set_current_province(province_name)
    self.progress_tracker.set_current_station(station['name'])
```

#### 6.2 进度保存事件
```python
# 保存进度到文件事件
if self.progress_tracker:
    self.progress_tracker.save_progress()

# 加载进度文件事件
resume_info = self.progress_tracker.get_resume_point()
```

### 7. 错误事件处理

#### 7.1 网络错误事件
```python
try:
    await self.scraper.navigate_to(station_url)
except TimeoutError:
    # 重试逻辑
    if attempt < max_retries - 1:
        await asyncio.sleep(retry_delay)
        continue
```

#### 7.2 数据错误事件
```python
try:
    data = parse_data(raw_data)
except ValueError:
    # 数据验证和修复
    logger.warning(f"数据解析失败，跳过该行")
    continue
```

#### 7.3 系统错误事件
```python
try:
    save_to_file(data)
except IOError:
    # 文件操作错误处理
    logger.error(f"文件保存失败: {e}")
    return ""
```

### 8. 中断检查事件

#### 8.1 中断状态检查
```python
# 检查中断状态
if self.interrupted:
    logger.warning("⚠️ 检测到中断信号，停止重试")
    return []

# 在循环中检查中断
if self.interrupted:
    logger.warning("⚠️ 检测到中断信号，停止爬取")
    return ""
```

#### 8.2 中断处理事件
```python
# 中断时生成正式文件事件
def _create_final_file_on_interrupt(self):
    try:
        from pathlib import Path
        # 查找最新的临时文件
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
    except Exception as e:
        logger.error(f"❌ 中断时生成正式文件失败: {e}")
```

### 9. 事件处理流程图

```
┌─────────────────┐
│   系统信号事件  │
│  - SIGINT       │
│  - SIGTERM      │
└─────────┬───────┘
          │
          ▼
┌─────────────────┐
│   异步事件      │
│  - 浏览器操作   │
│  - 页面导航     │
│  - 数据提取     │
└─────────┬───────┘
          │
          ▼
┌─────────────────┐
│   页面事件      │
│  - DOM查询      │
│  - 元素交互     │
│  - JS执行       │
└─────────┬───────┘
          │
          ▼
┌─────────────────┐
│   数据事件      │
│  - 数据验证     │
│  - 数据标准化   │
│  - 数据保存     │
└─────────┬───────┘
          │
          ▼
┌─────────────────┐
│   文件事件      │
│  - 文件保存     │
│  - 文件操作     │
│  - 文件清理     │
└─────────┬───────┘
          │
          ▼
┌─────────────────┐
│   进度事件      │
│  - 进度更新     │
│  - 进度保存     │
│  - 断点续传     │
└─────────┬───────┘
          │
          ▼
┌─────────────────┐
│   错误事件      │
│  - 网络错误     │
│  - 数据错误     │
│  - 系统错误     │
└─────────────────┘
```

### 10. 事件处理最佳实践

#### 10.1 事件监听
- 使用信号处理器监听系统信号
- 使用异步上下文管理器处理资源生命周期
- 使用回调函数处理异步操作结果

#### 10.2 事件响应
- 及时响应中断信号，避免数据丢失
- 优雅处理错误事件，保证程序稳定性
- 实时更新进度事件，提供用户反馈

#### 10.3 事件清理
- 在程序退出时清理所有事件处理器
- 释放占用的系统资源
- 保存必要的状态信息

---

*本流程说明文档详细描述了列车时刻表爬虫的完整执行流程，包括初始化、爬取、保存、中断处理等各个环节，以及各种事件处理机制。*
