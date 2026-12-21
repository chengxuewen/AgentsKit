@echo off
rem Build a deterministic self-contained pyz + SHA256SUMS.
setlocal EnableExtensions
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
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
echo agents-kit build-release: no Python interpreter found ^(set AGENTS_KIT_PYTHON^) 1>&2
exit /b 2

:check_python
%PY_CMD% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul
if errorlevel 1 (
  echo agents-kit build-release: Python 3.8+ is required ^(set AGENTS_KIT_PYTHON^) 1>&2
  exit /b 2
)
%PY_CMD% "%ROOT%\scripts\build_release.py" %*
exit /b %ERRORLEVEL%
