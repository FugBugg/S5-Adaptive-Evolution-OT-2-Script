@echo off
setlocal
cd /d "%~dp0"
set "APP=%CD%\dist\Group 6 Dec9\Group6.exe"
if not exist "%APP%" (
 echo Build Group 6 first using Build_Group_6.bat.
 pause
 exit /b 1
)
set "GROUP6_SMOKE="
if /i "%~1"=="smoke" set "GROUP6_SMOKE=1"
if exist "%TEMP%\Group6_startup.log" del "%TEMP%\Group6_startup.log"
powershell -NoProfile -Command "$p=Start-Process -FilePath $env:APP -WorkingDirectory (Split-Path $env:APP) -PassThru -Wait; Write-Output ('Exit code: '+$p.ExitCode); if(Test-Path ($env:TEMP+'\Group6_startup.log')) { Get-Content ($env:TEMP+'\Group6_startup.log') } else { Write-Output 'No managed startup log: crash may precede App constructor.' }" > "%CD%\Group6_startup_report.txt" 2>&1
 type "%CD%\Group6_startup_report.txt"
 echo Report saved as Group6_startup_report.txt
 pause
