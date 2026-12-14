@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Dang kiem tra thu vien (lan dau co the mat vai phut)...
python -m pip install -q -r requirements.txt
echo Dang mo dashboard tai http://localhost:8501 ...
python -m streamlit run app.py
pause
