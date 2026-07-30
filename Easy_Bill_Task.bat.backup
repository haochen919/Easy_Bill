@echo off
:: Use UTF-8 code page
chcp 65001 >nul

echo [Step 1] Initializing...
cd /d "%~dp0"
echo Current directory: %cd%

:: Define Conda path
set "CONDA_ACTIVATE=D:\MyApp\Miniconda3\Scripts\activate.bat"
set "ENV_NAME=easy-bill"

echo [Step 2] Checking Conda script...
if not exist "%CONDA_ACTIVATE%" (
    echo Error: Conda activate script not found at: "%CONDA_ACTIVATE%"
    pause
    exit /b 1
)

echo [Step 3] Activating environment "%ENV_NAME%"...
:: Try to activate the environment directly
call "%CONDA_ACTIVATE%" %ENV_NAME%
if errorlevel 1 (
    echo Error: Failed to activate environment.
    pause
    exit /b 1
)

echo [Step 4] Checking environment...
call conda info --envs
where python
if errorlevel 1 (
    echo Error: 'python' command not found.
    pause
    exit /b 1
)

echo [Step 5] Loading configuration...
set HOST=127.0.0.1
set PORT=8900

if exist ".env" (
    echo Found .env file, reading...
    for /f "usebackq tokens=1,2 delims==" %%A in (".env") do (
        if /i "%%A"=="HOST" set HOST=%%B
        if /i "%%A"=="PORT" set PORT=%%B
    )
)
echo Config: HOST=%HOST%, PORT=%PORT%

echo [Step 6] Scheduling browser launch...
timeout /t 20 /nobreak >nul
start "" rundll32.exe url.dll,FileProtocolHandler "http://%HOST%:%PORT%"

echo [Step 7] Starting Django server...
echo Minimizing current console window...
powershell -NoProfile -WindowStyle Hidden -Command "$sig='[DllImport(\"user32.dll\")] public static extern bool ShowWindow(System.IntPtr hWnd, int nCmdShow); [DllImport(\"kernel32.dll\")] public static extern System.IntPtr GetConsoleWindow();'; Add-Type -MemberDefinition $sig -Name NativeMethods -Namespace Win32; $hwnd = [Win32.NativeMethods]::GetConsoleWindow(); [Win32.NativeMethods]::ShowWindow($hwnd, 6)"
python manage.py runserver %HOST%:%PORT%

echo [Done] Server stopped.
exit
