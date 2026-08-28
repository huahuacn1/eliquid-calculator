#!/bin/bash
# 炼金大师 —— macOS 启动脚本
#
# 系统自带的 /usr/bin/python3 用的是 Tk 8.5.9(2010年)，在新版 macOS 上
# 画不出 ttk 控件（窗口会是空白的）。本脚本自动挑选一个 Tk >= 8.6 的 Python。

cd "$(dirname "$0")" || exit 1

CANDIDATES=(
    /opt/homebrew/bin/python3.13
    /opt/homebrew/bin/python3.12
    /opt/homebrew/bin/python3.11
    /opt/homebrew/bin/python3
    /usr/local/bin/python3.13
    /usr/local/bin/python3.12
    /usr/local/bin/python3.11
    /usr/local/bin/python3
    /usr/bin/python3
)

for py in "${CANDIDATES[@]}"; do
    [ -x "$py" ] || continue
    ver=$("$py" -c 'import tkinter; print(tkinter.TkVersion)' 2>/dev/null) || continue
    ok=$("$py" -c "import tkinter; print(1 if tkinter.TkVersion >= 8.6 else 0)" 2>/dev/null)
    if [ "$ok" = "1" ]; then
        echo "使用 $py (Tk $ver)"
        exec "$py" app.py
    fi
done

echo "未找到带 Tk 8.6+ 的 Python。"
echo "请安装： brew install python-tk"
exit 1
