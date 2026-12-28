@echo off
cd /d "%~dp0"
rem Short path: Windows breaks installs in deeply nested folders.
set "ENV=%USERPROFILE%\.ai_medical_assistant"
if exist "%ENV%\ready.txt" goto run
echo First start: installing. This takes a few minutes and needs internet...
python -m venv "%ENV%" || goto fail
"%ENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto fail
echo ok> "%ENV%\ready.txt"
:run
echo Keep this window open while using the app. Close it to stop.
"%ENV%\Scripts\python.exe" -m streamlit run app.py
pause
exit /b
:fail
echo Setup failed. Please send a photo of this window.
pause

