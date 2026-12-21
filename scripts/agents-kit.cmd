@echo off
rem Repo-local developer launcher for Windows (uses this checkout's package).
setlocal EnableExtensions
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
if defined PYTHONPATH (
  set "PYTHONPATH=%ROOT%;%PYTHONPATH%"
) else (
  set "PYTHONPATH=%ROOT%"
)
where py >nul 2>nul
if %ERRORLEVEL%==0 goto :use_py
goto :use_python

:use_py
py -3 -m agents_kit %*
exit /b %ERRORLEVEL%

:use_python
python -m agents_kit %*
exit /b %ERRORLEVEL%
