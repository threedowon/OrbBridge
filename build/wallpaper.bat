@echo off
setlocal
cd /d "%~dp0.."
python -m PyInstaller --noconfirm --clean --onefile --windowed --name VoiceOrbWallpaper --distpath dist --workpath build\wallpaper --specpath build tools\wallpaper.py
if errorlevel 1 exit /b 1
echo Built: %CD%\dist\VoiceOrbWallpaper.exe
