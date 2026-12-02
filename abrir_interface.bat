@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw interface.py) || (python interface.py & pause)
