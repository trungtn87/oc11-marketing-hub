@echo off
setlocal
cd /d "%~dp0"
py -3 -m venv .venv || goto :failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :failed
echo Cai dat hoan tat. Mo Chay-OC11.cmd de bat dau.
pause
exit /b 0
:failed
echo Cai dat chua hoan tat. Kiem tra Python 3 va ket noi mang.
pause
exit /b 1
