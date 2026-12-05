@echo off
setlocal EnableExtensions

REM Preuve des premiers coups de 4mation sur tous les coeurs du PC.
REM Reprend automatiquement la ou il s'est arrete (script\solver\proofs\openings_state.json).
REM Usage : scripts\run_prove_openings.bat [minutes par sous-probleme] [ouvertures]
REM   ex.   scripts\run_prove_openings.bat 120
REM         scripts\run_prove_openings.bat 240 "2,2 1,3"
cd /d "%~dp0.."

if exist "%USERPROFILE%\.cargo\bin" set "PATH=%USERPROFILE%\.cargo\bin;%PATH%"

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

set "MINUTES=%~1"
if "%MINUTES%"=="" set "MINUTES=120"
set /a WORKERS=%NUMBER_OF_PROCESSORS%/2-1
if %WORKERS% LSS 1 set WORKERS=1

echo Compilation du moteur (release)...
pushd script\solver_rust
cargo build --release --bin 4mation-engine
if errorlevel 1 (
    echo Echec de la compilation Rust.
    popd
    exit /b 1
)
popd

echo.
echo ========================================
echo  4mation - preuve des premiers coups
echo ========================================
echo Moteurs en parallele : %WORKERS%
echo Budget par sous-probleme : %MINUTES% min
echo Fermez cette fenetre pour arreter (le travail fait est garde).
echo.

if "%~2"=="" (
    "%PY%" scripts\prove_openings.py --workers %WORKERS% --time-min %MINUTES% --tt-mb 1024
) else (
    "%PY%" scripts\prove_openings.py --openings "%~2" --workers %WORKERS% --time-min %MINUTES% --tt-mb 1024
)

endlocal
