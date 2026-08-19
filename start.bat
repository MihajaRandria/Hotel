@echo off
chcp 65001 >nul 2>&1

REM ── Forcer le répertoire de travail = dossier du script ──────────────
cd /d "%~dp0"

echo ==================================================
echo   Hotel App - Application de Gestion Hoteliere
echo ==================================================
echo.

REM ── Détection Python (py launcher en priorité) ──────────────────────
set PYTHON_CMD=
where py >nul 2>&1 && set PYTHON_CMD=py -3
if "%PYTHON_CMD%"=="" (
    where python >nul 2>&1 && set PYTHON_CMD=python
)
if "%PYTHON_CMD%"=="" (
    echo Erreur : Python introuvable. Installez Python 3.9+ depuis https://python.org
    pause & exit /b 1
)

REM ── Environnement virtuel ────────────────────────────────────────────
if not exist "venv\Scripts\activate.bat" (
    echo Creation de l'environnement virtuel...
    %PYTHON_CMD% -m venv venv
    if %ERRORLEVEL% neq 0 (
        echo Erreur : Impossible de creer l'environnement virtuel.
        pause & exit /b 1
    )
)

call venv\Scripts\activate.bat

REM ── Dépendances ──────────────────────────────────────────────────────
echo Verification des dependances...
pip install -q -r requirements.txt
if %ERRORLEVEL% neq 0 (
    echo Erreur lors de l'installation des dependances.
    pause & exit /b 1
)

REM ── Répertoires requis ───────────────────────────────────────────────
if not exist "exports\" mkdir exports
if not exist "logs\"   mkdir logs

REM ── Lancement ────────────────────────────────────────────────────────
echo.
echo Demarrage... Acces : http://127.0.0.1:8051
echo Identifiants : admin/admin
echo.
python app.py

pause