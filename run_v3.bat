@echo off
title ELE548 v3 benchmark
cd /d "%~dp0"

where ollama >nul 2>nul
if errorlevel 1 (
  echo Ollama was not found. Install it from https://ollama.com/download, open it, then run this again.
  pause
  exit /b 1
)

echo === Installing Python packages ===
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo pip failed - is Python 3.10+ installed and on PATH?
  pause
  exit /b 1
)

echo.
echo === Time estimate (about 2 minutes) ===
python v3\llm_bench.py --estimate %*
echo.
echo Press any key to start the full v3 run, or close this window to cancel.
echo Leave the laptop alone while it runs. Ctrl+C stops it and keeps what finished.
pause >nul

python v3\llm_bench.py %*
echo.
echo === Done. Results are in v3\results\ ===
pause
