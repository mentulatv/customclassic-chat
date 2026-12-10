@echo off
rem Builds dist\CustomClassicRelay.exe: the guild relay alone (relay_app.py), one file to download and run.
rem The same text recognition as CustomClassic Chat (rapidocr), without the app's other features.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call "%~dp0setup.bat"
.venv\Scripts\python.exe -m pip install -q pyinstaller || (pause & exit /b 1)
rem OpenCV without its window toolkit: the text recognition only needs its image functions
.venv\Scripts\python.exe -m pip uninstall -q -y opencv-python opencv-python-headless >nul 2>nul
.venv\Scripts\python.exe -m pip install -q opencv-python-headless || (pause & exit /b 1)
if not exist build mkdir build
.venv\Scripts\python.exe -c "import customclassic_chat, pathlib; customclassic_chat.save_icon(pathlib.Path('build/customclassic_chat.ico'))" || (pause & exit /b 1)
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --onefile --name CustomClassicRelay ^
  --icon build\customclassic_chat.ico ^
  --collect-all rapidocr --collect-all windows_capture --collect-binaries onnxruntime ^
  --exclude-module matplotlib --exclude-module pandas --exclude-module scipy --exclude-module setuptools ^
  --hidden-import pystray._win32 relay_app.py || (pause & exit /b 1)
echo.
echo Built dist\CustomClassicRelay.exe
