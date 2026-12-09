@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "OUT=%CD%\dist\Group 6 Dec9"
set "TAG=%RANDOM%-%RANDOM%"
set "STAGING=%CD%\dist\Group 6 Dec9.build-%TAG%"
set "BACKUP=%CD%\dist\Group 6 Dec9.previous-%TAG%"
set "STAGE=Prerequisites"
for %%F in (engine-tests.log restore.log publish-console.log build.log build.binlog engine-smoke.log build-diagnostics.txt) do if exist "%%F" del /q "%%F"
echo Group 6 - 9 December Edition - native WinUI build
 echo No PyInstaller or module hooks. Existing experiment library is untouched.
where dotnet >nul 2>nul || (echo Install the .NET 8 SDK and WinUI development tools first.& goto :failed)
where py >nul 2>nul || (echo Install Python 3 with the Windows Python launcher.& goto :failed)
py -3 --version || goto :failed
(dotnet --info & py -3 --version) > "build-environment.log" 2>&1
set "STAGE=Python regression tests"
echo [1/4] Testing Python source engine...
py -3 -m unittest discover -s "Group6\Engine" -p "test_*.py" -v > "engine-tests.log" 2>&1
if errorlevel 1 (type "engine-tests.log" & goto :failed)
type "engine-tests.log"
set "STAGE=NuGet restore"
echo [2/4] Restoring WinUI packages...
if exist "Group6\bin" rmdir /s /q "Group6\bin"
if exist "Group6\obj" rmdir /s /q "Group6\obj"
dotnet restore "Group6\Group6.csproj" -r win-x64 -p:Platform=x64 > "restore.log" 2>&1
if errorlevel 1 (type "restore.log" & goto :failed)
set "STAGE=WinUI compilation and publishing"
echo [3/4] Publishing WinUI 3 application to a new staging folder...
dotnet publish "Group6\Group6.csproj" --no-restore -c Release -r win-x64 -p:Platform=x64 --self-contained true -p:PublishTrimmed=false -p:PublishSingleFile=false -p:PublishReadyToRun=false -o "%STAGING%" -flp:logfile=build.log;verbosity=normal -bl:build.binlog > "publish-console.log" 2>&1
if errorlevel 1 (type "publish-console.log" & goto :failed)
type "publish-console.log"
set "STAGE=Published engine verification"
echo [4/4] Checking published Python engine and protocol export...
py -3 Verify_Published.py "%STAGING%" > "engine-smoke.log" 2>&1
if errorlevel 1 (type "engine-smoke.log" & goto :failed)
type "engine-smoke.log"
set "STAGE=Installing verified output"
if exist "%OUT%" (
 echo Keeping existing build at "%BACKUP%"
 move "%OUT%" "%BACKUP%" >nul
 if errorlevel 1 (echo Close Group 6 before rebuilding.& goto :failed)
)
move "%STAGING%" "%OUT%" >nul
if errorlevel 1 (
 if exist "%BACKUP%" if not exist "%OUT%" move "%BACKUP%" "%OUT%" >nul
 goto :failed
)
echo Build and source-engine smoke check complete.
echo Run Launch_Group_6.bat. Keep the entire published folder together.
pause
exit /b 0
:failed
echo.
echo Build failed during: %STAGE%
where py >nul 2>nul && py -3 Collect_Build_Diagnostics.py "%STAGE%"
echo Send build-diagnostics.txt and publish-console.log or the log for the failed stage.
echo Do not use a partial staging build. The existing published build is retained where possible.
pause
exit /b 1
