@echo off
chcp 65001 >nul
setlocal
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

REM ============================================================
REM  炼金大师 —— 在 Windows 上打包成单文件 exe
REM  用法：双击本文件
REM ============================================================

echo.
echo ============================================================
echo   炼金大师 - Windows 打包
echo ============================================================
echo.

echo [1/5] 检查 Python ...
python --version >nul 2>&1
if errorlevel 1 (
    echo     [错误] 未找到 python 命令。
    echo     请先安装 Python 3.10+ ：https://www.python.org/downloads/
    echo     安装时务必勾选 "Add python.exe to PATH"。
    pause
    exit /b 1
)
for /f "delims=" %%v in ('python --version') do echo     %%v

echo.
echo [2/5] 检查 tkinter ...
python -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo     [错误] 当前 Python 缺少 tkinter。
    echo     请重新安装 Python，并勾选 "tcl/tk and IDLE"。
    pause
    exit /b 1
)
python -c "import tkinter;print('    Tk',tkinter.TkVersion)"

echo.
echo [3/5] 跑算法自测 ...
python test_core.py >nul 2>&1
if errorlevel 1 (
    echo     [警告] 自测未通过，仍继续打包。可执行 python test_core.py 查看详情。
) else (
    echo     自测通过。
)

echo.
echo [4/5] 检查 PyInstaller ...
python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo     未安装，正在安装 ...
    python -m pip install --upgrade pip
    python -m pip install pyinstaller
    if errorlevel 1 (
        echo     [错误] pyinstaller 安装失败，请检查网络。
        pause
        exit /b 1
    )
)

echo.
echo [5/5] 开始打包（约需 1-2 分钟）...
python -m PyInstaller --noconfirm --clean ^
    --onefile ^
    --windowed ^
    --name "炼金大师" ^
    --collect-submodules tkinter ^
    app.py
if errorlevel 1 (
    echo     [错误] 打包失败。
    pause
    exit /b 1
)

if not exist "dist\炼金大师.exe" (
    echo     [错误] 未生成 exe。
    pause
    exit /b 1
)

if not exist "dist\recipes" mkdir "dist\recipes"
if exist "recipes\*.txt" copy /y "recipes\*.txt" "dist\recipes\" >nul

echo.
echo ============================================================
echo  完成！
echo.
echo  可执行文件： dist\炼金大师.exe
echo  配方目录：   dist\recipes\
echo.
echo  把 dist 文件夹整个拷走即可使用。
echo  单独拷 exe 也能跑，首次启动会自动生成示例配方。
echo ============================================================
echo.
pause
