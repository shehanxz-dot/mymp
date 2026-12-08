@echo off
REM ============================================================================
REM  MPCheckUK weekly update: refresh data (also regenerates robots.txt and
REM  sitemap.xml via fetch_data.py), run unit tests, deploy, log the result.
REM
REM  Adding this to Windows Task Scheduler (once a week):
REM   1. Press Win+R, type taskschd.msc, press Enter.
REM   2. Action > Create Basic Task...  Name: "MPCheckUK weekly update".
REM   3. Trigger: Weekly, pick a day/time (e.g. Monday 06:00).
REM   4. Action: Start a program.
REM        Program/script:  C:\Users\Gully\Downloads\mp-transparency-tracker\update_weekly.bat
REM        Start in:        C:\Users\Gully\Downloads\mp-transparency-tracker
REM   5. Finish. (Optional: Properties > "Run whether user is logged on or not"
REM      and "Wake the computer to run this task".)
REM
REM  Results are appended to update.log in this folder. The deploy step only
REM  runs if the data fetch AND all unit tests succeed; on any failure the live
REM  site is left untouched. Remove the "wrangler deploy" block below if you
REM  prefer to deploy manually.
REM ============================================================================

setlocal
cd /d "%~dp0"

set "PYTHON=C:\Users\Gully\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"
set "LOG=%~dp0update.log"

call :stamp
echo [%STAMP%] ===== Weekly update started ===== >> "%LOG%"

"%PYTHON%" fetch_data.py >> "%LOG%" 2>&1
if errorlevel 1 (
  set "STEP=data fetch"
  goto :fail
)
call :stamp
echo [%STAMP%] fetch_data.py OK (data, robots.txt, sitemap.xml refreshed) >> "%LOG%"

"%PYTHON%" scripts\fetch_activity.py >> "%LOG%" 2>&1
if errorlevel 1 (
  set "STEP=activity fetch"
  goto :fail
)
call :stamp
echo [%STAMP%] fetch_activity.py OK (650 MP activity records refreshed) >> "%LOG%"

"%PYTHON%" -m unittest discover -s tests >> "%LOG%" 2>&1
if errorlevel 1 (
  set "STEP=unit tests"
  goto :fail
)
call :stamp
echo [%STAMP%] unit tests OK >> "%LOG%"

call npx.cmd wrangler deploy >> "%LOG%" 2>&1
if errorlevel 1 (
  set "STEP=deploy"
  goto :fail
)

call :stamp
echo [%STAMP%] RESULT: SUCCESS - data refreshed, tests passed, deployed to mpcheck.uk. >> "%LOG%"
echo. >> "%LOG%"
echo Update SUCCESS. See update.log.
exit /b 0

:fail
call :stamp
echo [%STAMP%] RESULT: FAILED at %STEP% - update halted; live site untouched. >> "%LOG%"
echo. >> "%LOG%"
echo Update FAILED at %STEP%. See update.log.
exit /b 1

:stamp
for /f "usebackq delims=" %%T in (`powershell -NoProfile -Command "Get-Date -Format 'yyyy-MM-dd HH:mm:ss'"`) do set "STAMP=%%T"
exit /b 0
