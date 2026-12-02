@echo off
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
echo Abra http://127.0.0.1:5000 no navegador (Ctrl+C para parar)
start "" http://127.0.0.1:5000
python app.py
pause
