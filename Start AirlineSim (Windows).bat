@echo off
rem AirlineSim starter for Windows (build 56, to-do 155). Double-click it. It starts the game and opens it in your browser.
rem Keep this window open while you play; close it (or press Ctrl+C in it) to stop the game. Save your game first.
rem pushd also works from a network folder (a path starting with \\): it lends the folder a drive letter until popd.
pushd "%~dp0" || goto nofolder
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (
  where python >nul 2>nul && python -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul && set PY=python
)
if not defined PY goto nopython
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>nul || goto oldpython
%PY% run.py %*
echo.
echo AirlineSim has stopped. You can close this window.
popd
pause
goto :eof
:oldpython
echo Your Python is older than 3.8. Install a newer one from https://www.python.org/downloads/ and try again.
popd
pause
goto :eof
:nopython
echo AirlineSim needs Python 3, which is not installed on this computer (or not found).
echo.
echo 1. Go to https://www.python.org/downloads/ and press the yellow Download Python button.
echo 2. Run the installer. On its first screen tick "Add python.exe to PATH", then press Install Now.
echo 3. Double-click "Start AirlineSim (Windows).bat" again.
echo.
echo Opening the download page for you now.
start "" https://www.python.org/downloads/
popd
pause
goto :eof
:nofolder
echo Windows could not open the folder this starter is in:
echo %~dp0
echo Copy the AirlineSimPy folder to this computer (for example to Documents) and double-click the starter there.
pause
