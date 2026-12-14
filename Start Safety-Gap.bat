@echo off
rem Double-click to open Safety-Gap (Windows). The first start sets up Python and takes a minute or two.
setlocal
cd /d "%~dp0"
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
if exist ".venv\Scripts\python.exe" goto :check
echo First start: setting up Python and Safety-Gap. This takes a minute or two.
where uv >nul 2>nul
if errorlevel 1 (
  echo Installing uv, a small tool that sets up Python...
  powershell -ExecutionPolicy ByPass -NoProfile -Command "irm https://astral.sh/uv/install.ps1 | iex"
)
where uv >nul 2>nul
if errorlevel 1 goto :fail
uv venv --python 3.12 .venv
if errorlevel 1 goto :fail
:check
".venv\Scripts\python.exe" -c "import safetygap.app" >nul 2>nul
if not errorlevel 1 goto :run
where uv >nul 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -q -e .
) else (
  uv pip install --python ".venv\Scripts\python.exe" -e .
)
".venv\Scripts\python.exe" -c "import safetygap.app" >nul 2>nul
if errorlevel 1 goto :fail
:run
".venv\Scripts\python.exe" -m safetygap app
if errorlevel 1 pause
goto :eof
:fail
echo.
echo Setup did not finish. See docs\GETTING_STARTED.md, or ask for help with the messages above.
pause
