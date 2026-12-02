#!/usr/bin/env bash
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements.txt
echo "Abra http://127.0.0.1:5000 no navegador (Ctrl+C para parar)"
python3 app.py
