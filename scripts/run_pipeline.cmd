@echo off
setlocal
set "PYTHON_EXE=%~1"
if "%PYTHON_EXE%"=="" set "PYTHON_EXE=python"
"%PYTHON_EXE%" "%~dp0..\src\build_database.py"
exit /b %errorlevel%
