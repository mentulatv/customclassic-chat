@echo off
rem Builds dist\CustomClassicRelay-setup.exe: the guild relay alone (relay_app.py), installed into a folder of
rem its own (one file run from Downloads could load other programs' older Visual C++ files and crash).
rem The same text recognition as CustomClassic Chat (rapidocr), without the app's other features.
rem Needs Inno Setup 6 (winget install JRSoftware.InnoSetup).
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call "%~dp0setup.bat"
.venv\Scripts\python.exe -m pip install -q pyinstaller || (pause & exit /b 1)
rem OpenCV without its window toolkit: the text recognition only needs its image functions
.venv\Scripts\python.exe -m pip uninstall -q -y opencv-python opencv-python-headless >nul 2>nul
.venv\Scripts\python.exe -m pip install -q opencv-python-headless || (pause & exit /b 1)
if exist dist\CustomClassicRelay rmdir /s /q dist\CustomClassicRelay
if not exist build mkdir build
.venv\Scripts\python.exe -c "import customclassic_chat, pathlib; customclassic_chat.save_icon(pathlib.Path('build/customclassic_chat.ico'))" || (pause & exit /b 1)
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --windowed --onedir --name CustomClassicRelay ^
  --icon build\customclassic_chat.ico --add-data "ocr;ocr" ^
  --collect-all rapidocr --collect-all windows_capture --collect-binaries onnxruntime ^
  --exclude-module matplotlib --exclude-module pandas --exclude-module scipy --exclude-module setuptools ^
  --hidden-import pystray._win32 relay_app.py || (pause & exit /b 1)
del /q "dist\CustomClassicRelay\_internal\cv2\opencv_videoio_ffmpeg*.dll" 2>nul
rem the portable copy: one folder with everything in it (unzipped, it runs from its own folder)
powershell -NoProfile -Command "Compress-Archive -Force -Path dist\CustomClassicRelay -DestinationPath dist\CustomClassicRelay-win64.zip"
set ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe
if not exist "%ISCC%" set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if not exist "%ISCC%" (echo Inno Setup 6 isn't installed & pause & exit /b 1)
.venv\Scripts\python.exe installer\wizard_images.py build\installer || (pause & exit /b 1)
for /f %%v in ('.venv\Scripts\python.exe -c "import updates; print(updates.VERSION)"') do set VERSION=%%v
"%ISCC%" /Q /DAppVersion=%VERSION% installer\CustomClassicRelay.iss || (pause & exit /b 1)
echo.
echo Built dist\CustomClassicRelay-setup.exe and dist\CustomClassicRelay-win64.zip
