@echo off
rem Enable repository-managed Git hooks for this checkout (Windows cmd helper).
setlocal EnableExtensions
for %%I in ("%~dp0..") do set "ROOT=%%~fI"
cd /d "%ROOT%"
git config core.hooksPath .githooks
if errorlevel 1 exit /b %ERRORLEVEL%
echo installed git hooks: core.hooksPath=.githooks
exit /b 0
