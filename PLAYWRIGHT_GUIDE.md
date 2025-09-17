# 🎭 Playwright 完整使用指南

> **📚 通用教程**: 本文档详细介绍Playwright的使用方法，适用于网页自动化、测试、爬虫等多种场景。

## 📋 概述

Playwright 是由 Microsoft 开发的开源自动化测试工具，支持 Chromium、Firefox、WebKit 等主流浏览器。在网页自动化、测试、爬虫等场景中，Playwright 具有以下核心优势：

### ✨ 核心优势
- **🚀 自动等待**: 智能等待元素加载，无需手动sleep
- **🌐 跨浏览器支持**: 支持Chromium、Firefox、WebKit
- **🎯 强大选择器**: CSS、XPath、文本、ID等多种选择方式
- **🛡️ 反爬虫友好**: 模拟真实用户行为，难以被检测
- **📡 网络拦截**: 可拦截和修改网络请求
- **📸 截图录屏**: 支持页面截图和视频录制
- **⚡ 高性能**: 异步操作，支持并发处理

## 一、安装 Playwright

Playwright 支持多种编程语言，以下是主流语言的安装方式：

### 1. JavaScript/TypeScript

```bash
# 初始化项目（可选）
npm init -y

# 安装 Playwright
npm install playwright

# 安装浏览器（首次使用需下载浏览器二进制文件）
npx playwright install
```

### 2. Python

```bash
# 安装 Playwright
pip install playwright

# 安装浏览器（首次使用需下载浏览器二进制文件）
playwright install

# 或者安装特定浏览器
playwright install chromium
playwright install firefox
playwright install webkit
```

### 3. Java

在 `pom.xml` 中添加依赖：

```xml
<dependency>
  <groupId>com.microsoft.playwright</groupId>
  <artifactId>playwright</artifactId>
  <version>1.40.0</version> <!-- 替换为最新版本 -->
</dependency>
```

### 4. C#

```bash
# 使用 NuGet 安装
dotnet add package Microsoft.Playwright
```
## 二、快速入门示例

以下是不同语言的基础示例，实现"打开浏览器、访问页面、截图、关闭浏览器"的流程：

### 1. JavaScript/TypeScript

```javascript
const { chromium } = require('playwright');

(async () => {
  // 启动浏览器（headless: false 表示显示浏览器窗口）
  const browser = await chromium.launch({ headless: false });
  
  // 创建新页面
  const page = await browser.newPage();
  
  // 导航到目标页面
  await page.goto('https://example.com');
  
  // 截图并保存
  await page.screenshot({ path: 'example.png' });
  
  // 关闭浏览器
  await browser.close();
})();
```

### 2. Python

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    # 启动浏览器（headless=False 显示窗口）
    browser = p.chromium.launch(headless=False)
    
    # 创建新页面
    page = browser.new_page()
    
    # 导航到页面
    page.goto("https://example.com")
    
    # 截图
    page.screenshot(path="example.png")
    
    # 关闭浏览器
    browser.close()
```

### 3. Java

```java
import com.microsoft.playwright.*;

public class Example {
    public static void main(String[] args) {
        try (Playwright playwright = Playwright.create()) {
            Browser browser = playwright.chromium().launch(
                new BrowserType.LaunchOptions().setHeadless(false)
            );
            
            Page page = browser.newPage();
            page.navigate("https://example.com");
            page.screenshot(new Page.ScreenshotOptions().setPath(Paths.get("example.png")));
            
            browser.close();
        }
    }
}
```

### 4. C#

```csharp
using Microsoft.Playwright;

class Program
{
    static async Task Main(string[] args)
    {
        using var playwright = await Playwright.CreateAsync();
        await using var browser = await playwright.Chromium.LaunchAsync(
            new BrowserTypeLaunchOptions { Headless = false }
        );
        
        var page = await browser.NewPageAsync();
        await page.GotoAsync("https://example.com");
        await page.ScreenshotAsync(new PageScreenshotOptions { Path = "example.png" });
        
        await browser.CloseAsync();
    }
}
```

## 三、核心功能使用

### 1. 元素选择与交互

Playwright 支持多种选择器（CSS、XPath、文本、ID 等），并提供丰富的交互方法。

**示例（Python）：**

```python
# 点击元素（通过文本选择）
page.click("text=登录")

# 填写表单（通过 CSS 选择器）
page.fill("#username", "test_user")
page.fill("#password", "123456")

# 提交表单
page.click("button[type='submit']")

# 更多交互示例
page.hover("a.menu-item")  # 悬停
page.dblclick("button.double-click")  # 双击
page.select_option("select#country", "China")  # 选择下拉选项
page.check("input[type='checkbox']")  # 勾选复选框
page.uncheck("input[type='checkbox']")  # 取消勾选
```

### 2. 自动等待机制

Playwright 会自动等待元素可交互（无需手动添加 `sleep`），确保操作稳定性。

**示例（JavaScript）：**

```javascript
// 自动等待按钮可点击后再点击
await page.click('button.submit');

// 等待页面导航完成
await page.waitForNavigation();

// 等待元素出现
await page.waitForSelector('.loading-complete');

// 等待特定条件
await page.waitForFunction(() => document.querySelector('.data-loaded'));

// 等待网络请求完成
await page.waitForResponse(response => response.url().includes('/api/data'));
```

### 3. 多页面与上下文

可以创建多个浏览器上下文（隔离的会话）和页面，模拟多用户操作。

**示例（Python）：**

```python
# 创建两个隔离的上下文（类似隐私窗口）
context1 = browser.new_context()
context2 = browser.new_context()

# 每个上下文创建页面
page1 = context1.new_page()
page2 = context2.new_page()

# 在不同页面中操作
page1.goto("https://example.com")
page2.goto("https://google.com")

# 上下文可以设置不同的用户代理、Cookie等
context3 = browser.new_context(
    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    viewport={"width": 1920, "height": 1080}
)
```

### 4. 网络拦截与模拟

可拦截请求、修改响应、模拟网络状态（如离线）。

**示例（JavaScript）：**

```javascript
// 拦截所有图片请求并阻止
await page.route('**/*.png', route => route.abort());

// 拦截并修改请求
await page.route('**/api/**', route => {
    const request = route.request();
    if (request.url().includes('/api/data')) {
        route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({data: 'mock data'})
        });
    } else {
        route.continue();
    }
});

// 模拟离线状态
await page.context().setOffline(true);

// 模拟慢网络
await page.context().setOffline(false);
await page.route('**/*', route => {
    setTimeout(() => route.continue(), 2000); // 延迟2秒
});
```

### 5. 截图与录屏

支持页面截图、元素截图、全屏截图，以及整个会话的视频录制。

**示例（Python）：**

```python
# 页面全屏截图
page.screenshot(path="full_page.png")

# 元素截图
page.locator(".header").screenshot(path="header.png")

# 指定区域截图
page.screenshot(path="region.png", clip={"x": 0, "y": 0, "width": 800, "height": 600})

# 录制视频（需在启动上下文时配置）
context = browser.new_context(record_video_dir="videos/")
page = context.new_page()
page.goto("https://example.com")
context.close()  # 视频会自动保存

# 生成PDF
page.pdf(path="page.pdf", format="A4")
```

## 四、测试框架集成

Playwright 可与主流测试框架结合，实现自动化测试。

### 1. Python + pytest

# 安装 pytest 集成包

pip install pytest-playwright
**测试用例示例：**# test_example.py
def test_example(page):
page.goto("https://example.com")
assert page.title() == "Example Domain"
运行测试：pytest test_example.py --headed # --headed 显示浏览器窗口

### 2. JavaScript + Jest

# 安装 Jest 集成包

npm install @playwright/test
**测试用例示例：**// example.test.js
const { test, expect } = require('@playwright/test');

test('页面标题正确', async ({ page }) => {
await page.goto('https://example.com');
expect(await page.title()).toBe('Example Domain');
});
运行测试：npx playwright test --headed

## 五、常用配置

可通过配置文件自定义浏览器、超时时间、测试报告等。

**Python（pytest.ini）：**[pytest]
addopts = --browser chromium --browser firefox --headed
**JavaScript（playwright.config.js）：**module.exports = {
projects: [
{ name: 'chromium', use: { browserName: 'chromium' } },
{ name: 'firefox', use: { browserName: 'firefox' } },
],
use: {
headless: false, // 显示浏览器
actionTimeout: 5000, // 操作超时时间
},
};

## 六、高级功能与技巧

### 1. 数据提取与处理

```python
# 提取文本内容
title = page.text_content("h1")
all_links = page.evaluate("() => Array.from(document.querySelectorAll('a')).map(a => a.href)")

# 提取表格数据
table_data = page.evaluate("""
    () => {
        const rows = Array.from(document.querySelectorAll('table tr'));
        return rows.map(row => {
            const cells = Array.from(row.querySelectorAll('td, th'));
            return cells.map(cell => cell.textContent.trim());
        });
    }
""")

# 等待并提取动态内容
await page.wait_for_selector('.dynamic-content')
content = await page.text_content('.dynamic-content')
```

### 2. 反爬虫策略

```python
# 设置随机用户代理
import random

user_agents = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
]

context = browser.new_context(
    user_agent=random.choice(user_agents),
    viewport={"width": 1920, "height": 1080},
    extra_http_headers={
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"
    }
)

# 随机延迟
import asyncio
import random

async def random_delay():
    delay = random.uniform(1, 3)
    await asyncio.sleep(delay)
```

### 3. 错误处理与重试

```python
import asyncio
from playwright.async_api import TimeoutError

async def robust_click(page, selector, max_retries=3):
    for attempt in range(max_retries):
        try:
            await page.click(selector, timeout=10000)
            return True
        except TimeoutError:
            if attempt < max_retries - 1:
                await asyncio.sleep(2 ** attempt)  # 指数退避
                continue
            else:
                print(f"Failed to click {selector} after {max_retries} attempts")
                return False
```

### 4. 并发处理

```python
import asyncio

async def scrape_multiple_pages(urls):
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        
        async def scrape_url(url):
            page = await browser.new_page()
            await page.goto(url)
            title = await page.title()
            await page.close()
            return {"url": url, "title": title}
        
        # 并发处理多个URL
        tasks = [scrape_url(url) for url in urls]
        results = await asyncio.gather(*tasks)
        
        await browser.close()
        return results
```

### 5. 性能优化

```python
# 禁用图片和CSS加载以提高速度
context = browser.new_context(
    java_script_enabled=True,
    images_enabled=False,  # 禁用图片
    css_enabled=False      # 禁用CSS
)

# 设置资源拦截
async def handle_route(route):
    if route.request.resource_type in ["image", "stylesheet", "font"]:
        await route.abort()
    else:
        await route.continue_()

await page.route("**/*", handle_route)
```

## 七、常见问题与解决方案

### 1. 元素定位问题

```python
# 使用多种选择器策略
selectors = [
    "button[type='submit']",
    "input[value='提交']",
    "text=提交",
    ".submit-btn"
]

for selector in selectors:
    try:
        await page.click(selector, timeout=5000)
        break
    except:
        continue
```

### 2. 动态内容等待

```python
# 等待特定文本出现
await page.wait_for_function("() => document.querySelector('.status').textContent === '完成'")

# 等待元素数量变化
await page.wait_for_function("() => document.querySelectorAll('.item').length > 5")
```

### 3. 处理弹窗和对话框

```python
# 处理JavaScript弹窗
page.on("dialog", lambda dialog: dialog.accept())

# 处理新窗口
async with page.expect_popup() as popup_info:
    await page.click("a[target='_blank']")
popup = await popup_info.value
```

## 八、学习资源

### 官方资源
- [官方文档](https://playwright.dev/)：包含详细的 API 说明和示例
- [GitHub 仓库](https://github.com/microsoft/playwright)：获取源码和更新日志
- [官方示例库](https://github.com/microsoft/playwright/tree/main/examples)：提供各种场景的代码示例

### 社区资源
- [Playwright 中文文档](https://playwright.bootcss.com/)：中文翻译版本
- [Playwright 测试最佳实践](https://playwright.dev/docs/best-practices)
- [Playwright 调试技巧](https://playwright.dev/docs/debug)

### 实用工具
- [Playwright Inspector](https://playwright.dev/docs/inspector)：可视化调试工具
- [Playwright Codegen](https://playwright.dev/docs/codegen)：自动生成测试代码
- [Playwright Trace Viewer](https://playwright.dev/docs/trace-viewer)：查看执行轨迹

---

**总结**: Playwright 凭借其强大的自动化能力、跨浏览器支持和丰富的功能，已成为现代网页自动化、测试和爬虫开发的首选工具。通过掌握上述内容，您可以快速上手并应用到各种实际场景中。
