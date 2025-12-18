@echo off
chcp 65001

:: 设置环境名称
set ENV_NAME=easy-bill

:: 激活环境
call conda activate %ENV_NAME%

:: 确认环境激活状态
echo current python env:
call conda info --envs
echo current python path:
where python

:: 设置项目路径
::cd /d D:\project\xx

rem 读取当前目录的 .env 文件（格式：HOST=127.0.0.1, PORT=18527）
if exist ".env" (
  for /f "usebackq tokens=1,2 delims==" %%A in (".env") do (
    if /i "%%A"=="HOST" set HOST=%%B
    if /i "%%A"=="PORT" set PORT=%%B
  )
)

rem 默认值（如果 .env 未设置）
if not defined HOST set HOST=127.0.0.1
if not defined PORT set PORT=18527

:: 运行项目
echo 正在启动😎 Easy-Bill 😎项目...

rem 在新窗口中最小化启动Django
start "Django Server" /min python manage.py runserver %HOST%:%PORT%

rem 等待x秒让服务器启动
timeout /t 0.2 /nobreak >nul

rem 打开浏览器
start "" "http://%HOST%:%PORT%"

exit

:: 如果程序异常退出，暂停显示错误信息
if errorlevel 1 (
    echo 程序异常退出！
    pause
)

