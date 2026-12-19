@echo off
rem Saves the API key for Ultron's online brain on this PC (never type it in a chat).
cd /d "%~dp0"
uv run python configs\set_key.py
pause
