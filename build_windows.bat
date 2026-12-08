@echo off
REM Build A6BookletMaker.exe on Windows. Needs Python 3 from python.org (tick "Add to PATH").
cd /d "%~dp0"
python -m venv .venv-build || goto :error
call .venv-build\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller || goto :error
pyinstaller --noconfirm --clean --onefile --windowed --name A6BookletMaker gui.py || goto :error
echo.
echo Done! Your app is at: dist\A6BookletMaker.exe
pause
exit /b 0
:error
echo Build failed.
pause
exit /b 1
