@echo off
rem Local verification helper: governance check, doc links and full unittest suite.
setlocal EnableExtensions
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
cd /d "%ROOT%"
if defined AGENTS_KIT_PYTHON (
  set PY_CMD="%AGENTS_KIT_PYTHON%"
  goto :check_python
)
where py >nul 2>nul
if %ERRORLEVEL%==0 (
  set "PY_CMD=py -3"
  goto :check_python
)
where python >nul 2>nul
if %ERRORLEVEL%==0 (
  set "PY_CMD=python"
  goto :check_python
)
echo agents-kit verify: no Python interpreter found ^(set AGENTS_KIT_PYTHON^) 1>&2
exit /b 2

:check_python
%PY_CMD% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
if errorlevel 1 (
  echo agents-kit verify: Python 3.8+ is required ^(set AGENTS_KIT_PYTHON^) 1>&2
  exit /b 2
)
if defined PYTHONPATH (
  set "PYTHONPATH=%ROOT%;%PYTHONPATH%"
) else (
  set "PYTHONPATH=%ROOT%"
)
%PY_CMD% -m agents_kit --repo "%ROOT%" check --json
if errorlevel 1 exit /b %ERRORLEVEL%
%PY_CMD% "%ROOT%\scripts\check-doc-links.py"
if errorlevel 1 exit /b %ERRORLEVEL%
%PY_CMD% -m unittest discover -s tests
exit /b %ERRORLEVEL%
