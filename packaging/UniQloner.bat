@echo off
setlocal
cd /d "%~dp0"
if exist ".env" (
  for /f "usebackq tokens=1,* delims==" %%A in (`findstr /v /b "#" ".env"`) do (
    if not "%%A"=="" set "%%A=%%B"
  )
)
UniQloner.exe %*
endlocal
