@echo off
echo 🚄 列车时刻表爬虫启动器
echo =====================================
echo ✨ 支持断点续传、实时保存、优雅中断
echo.
echo 💡 使用方法:
echo   start.bat          - 显示菜单选择模式
echo   start.bat 1        - 直接启动默认模式
echo   start.bat 2        - 直接启动演示模式
echo   start.bat 4        - 直接启动断点续传
echo.

REM 激活conda环境
call conda activate train-timetable

REM 检查环境是否激活成功
if errorlevel 1 (
    echo ❌ 环境激活失败，请检查conda是否正确安装
    echo 💡 提示: 请先运行 conda create -n train-timetable python=3.9 -y
    pause
    exit /b 1
)

echo ✅ 环境已激活: train-timetable
echo.

REM 检查配置文件是否存在
if not exist "config\unified_config.json" (
    echo ⚠️ 配置文件不存在，正在初始化...
    python simple_init.py
    if errorlevel 1 (
        echo ❌ 配置文件初始化失败
        pause
        exit /b 1
    )
    echo ✅ 配置文件初始化完成
    echo.
)

REM 检查是否有命令行参数
if "%1"=="" (
    REM 显示菜单
    echo 请选择运行模式:
    echo 1. 默认模式 (爬取所有启用的省份和车站)
    echo 2. 演示模式 (推荐首次使用)
    echo 3. 指定车站爬虫
    echo 4. 断点续传 (从中断点继续)
    echo 5. 查看帮助
    echo 6. 退出
    echo.
    
    set /p choice="请输入选择 (1-6): "
) else (
    REM 使用命令行参数
    set choice=%1
    echo 🚀 使用命令行参数: %1
)

if "%choice%"=="1" (
    echo 🚀 启动默认模式 (爬取所有启用的省份和车站)...
    echo 💡 提示: 可以随时按 Ctrl+C 中断程序
    echo.
    python main.py
    if errorlevel 1 (
        echo ❌ 程序运行出错，请检查日志文件
    ) else (
        echo ✅ 程序运行完成
    )
) else if "%choice%"=="2" (
    echo 🎯 启动演示模式 (获取少量数据，适合测试)...
    python main.py --demo
    if errorlevel 1 (
        echo ❌ 程序运行出错，请检查日志文件
    ) else (
        echo ✅ 程序运行完成
    )
) else if "%choice%"=="3" (
    set /p station="请输入车站名称: "
    if "%station%"=="" (
        echo ❌ 车站名称不能为空
        pause
        exit /b 1
    )
    echo 🎯 启动指定车站爬虫: %station%
    python main.py --station "%station%"
    if errorlevel 1 (
        echo ❌ 程序运行出错，请检查日志文件
    ) else (
        echo ✅ 程序运行完成
    )
) else if "%choice%"=="4" (
    echo 🔄 启动断点续传模式...
    echo 💡 提示: 程序将自动从中断点继续爬取
    echo.
    python main.py --resume
    if errorlevel 1 (
        echo ❌ 程序运行出错，请检查日志文件
    ) else (
        echo ✅ 程序运行完成
    )
) else if "%choice%"=="5" (
    python main.py --help
) else if "%choice%"=="6" (
    echo 👋 再见！
    exit /b 0
) else (
    echo ❌ 无效选择，请输入 1-6
)

echo.
echo =====================================
echo 📊 运行状态检查:
echo.

REM 检查输出目录
if exist "output\" (
    echo ✅ 输出目录存在
    for /f %%i in ('dir /b "output\*.xlsx" 2^>nul ^| find /c /v ""') do set excel_count=%%i
    if %excel_count% gtr 0 (
        echo 📁 发现 %excel_count% 个Excel文件
    ) else (
        echo 📁 输出目录为空
    )
) else (
    echo ⚠️ 输出目录不存在
)

REM 检查进度文件
if exist "progress.json" (
    echo ✅ 发现进度文件 (支持断点续传)
) else (
    echo ℹ️ 无进度文件 (将从头开始)
)

REM 检查日志目录
if exist "logs\" (
    echo ✅ 日志目录存在
) else (
    echo ⚠️ 日志目录不存在
)

echo.
echo 💡 使用提示:
echo - 可以随时按 Ctrl+C 中断程序
echo - 中断后重新运行会自动从中断点继续
echo - 数据会实时保存，不会丢失
echo - 查看 logs/ 目录了解详细运行日志
echo.

REM 询问是否查看输出文件
if %excel_count% gtr 0 (
    echo.
    set /p view_files="是否查看输出文件? (y/n): "
    if /i "%view_files%"=="y" (
        echo 📁 正在打开输出目录...
        start explorer "output"
    )
)

echo.
echo 按任意键退出...
pause >nul
