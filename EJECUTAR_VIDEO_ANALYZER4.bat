@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title Video Analyzer v6.8 Intrant

echo.
echo ==============================================
echo   VIDEO ANALYZER v6.8 Intrant
echo   http://localhost:8501
echo ==============================================
echo.

cd /d "%~dp0"
set "ROOT=%~dp0"
set "VENV_DIR=%ROOT%venv_new"
set "PYEXE=%VENV_DIR%\Scripts\python.exe"
set "STREAMLIT_PORT=8501"

REM ---------------------------------------------------------------------------
REM 1) Localizar / crear entorno virtual propio (nunca usar python suelto del PATH)
REM ---------------------------------------------------------------------------
if not exist "%PYEXE%" (
    echo [SETUP] No existe venv_new. Creando entorno local...
    call :FIND_BASE_PYTHON
    if not defined BASEPY (
        echo ERROR: No se encontro Python del sistema para crear venv_new.
        echo Instala Python 3.10+ desde https://www.python.org y marca "Add to PATH".
        pause
        exit /b 1
    )
    echo [SETUP] Base Python: !BASEPY!
    "!BASEPY!" -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo ERROR: Fallo al crear venv_new.
        pause
        exit /b 1
    )
)

if not exist "%PYEXE%" (
    echo ERROR: No se encontro "%PYEXE%"
    pause
    exit /b 1
)

echo [OK] Python del proyecto: %PYEXE%

REM ---------------------------------------------------------------------------
REM 2) Asegurar dependencias minimas (streamlit) sin depender de Hermes/PATH
REM ---------------------------------------------------------------------------
"%PYEXE%" -c "import streamlit" >nul 2>&1
if errorlevel 1 (
    echo [SETUP] Streamlit no esta instalado en venv_new. Instalando dependencias...
    "%PYEXE%" -m pip install --upgrade pip
    if exist "%ROOT%requirements.txt" (
        "%PYEXE%" -m pip install -r "%ROOT%requirements.txt"
    ) else (
        "%PYEXE%" -m pip install streamlit python-dotenv requests
    )
    "%PYEXE%" -c "import streamlit" >nul 2>&1
    if errorlevel 1 (
        echo ERROR: No se pudo instalar streamlit en venv_new.
        pause
        exit /b 1
    )
    echo [OK] Dependencias instaladas.
) else (
    for /f "delims=" %%V in ('"%PYEXE%" -c "import streamlit; print(streamlit.__version__)"') do set "STVER=%%V"
    echo [OK] Streamlit !STVER!
)

REM ---------------------------------------------------------------------------
REM 3) Blindaje de integridad
REM ---------------------------------------------------------------------------
if exist "%ROOT%proteger_integridad.py" (
    echo.
    "%PYEXE%" "%ROOT%proteger_integridad.py"
) else (
    echo [AVISO] proteger_integridad.py no encontrado. Continuando...
)

REM ---------------------------------------------------------------------------
REM 4) Validar appMonitoreo.py
REM ---------------------------------------------------------------------------
if not exist "%ROOT%appMonitoreo.py" (
    echo ERROR: Falta appMonitoreo.py
    pause
    exit /b 1
)

for %%A in ("%ROOT%appMonitoreo.py") do set "APPSZ=%%~zA"
if not defined APPSZ set "APPSZ=0"
if !APPSZ! LSS 50000 (
    echo [AVISO] appMonitoreo.py parece vacio/corrupto ^(!APPSZ! bytes^).
    if exist "%ROOT%backups\appMonitoreo_v55_backup.py" (
        echo Intentando restaurar desde backups\appMonitoreo_v55_backup.py ...
        copy /Y "%ROOT%backups\appMonitoreo_v55_backup.py" "%ROOT%appMonitoreo.py" >nul
        for %%A in ("%ROOT%appMonitoreo.py") do set "APPSZ=%%~zA"
    )
)
if !APPSZ! LSS 50000 (
    echo ERROR: No se pudo restaurar appMonitoreo.py. Restaura manualmente desde backups\.
    pause
    exit /b 1
)

echo [OK] App lista ^(!APPSZ! bytes^).
echo.

REM ---------------------------------------------------------------------------
REM 5) Si ya corre en 8501, solo abrir navegador
REM ---------------------------------------------------------------------------
netstat -ano | findstr ":%STREAMLIT_PORT%" | findstr "LISTENING" >nul
if %ERRORLEVEL%==0 (
    echo Streamlit ya esta corriendo en el puerto %STREAMLIT_PORT%.
    echo Abriendo http://localhost:%STREAMLIT_PORT% ...
    start "" "http://localhost:%STREAMLIT_PORT%/?v=68"
    pause
    exit /b 0
)

REM ---------------------------------------------------------------------------
REM 6) Arranque con el Python del venv (ruta absoluta)
REM ---------------------------------------------------------------------------
echo Arrancando Streamlit en http://localhost:%STREAMLIT_PORT%
echo.
"%PYEXE%" -m streamlit run "%ROOT%appMonitoreo.py" --server.port %STREAMLIT_PORT% --browser.gatherUsageStats false
set "RC=%ERRORLEVEL%"

echo.
if not "%RC%"=="0" (
    echo ERROR: Streamlit termino con codigo %RC%.
) else (
    echo Aplicacion cerrada.
)
pause
exit /b %RC%

REM ===========================================================================
REM Helpers
REM ===========================================================================
:FIND_BASE_PYTHON
set "BASEPY="

REM Preferir el launcher oficial "py" (evita Hermes y otros venv del PATH)
where py >nul 2>&1
if not errorlevel 1 (
    for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
        set "CAND=%%P"
        echo !CAND! | findstr /I "\\hermes\\" >nul
        if errorlevel 1 (
            set "BASEPY=!CAND!"
            goto :eof
        )
    )
)

REM Buscar python.exe en PATH, saltando Hermes
for /f "delims=" %%P in ('where python 2^>nul') do (
    set "CAND=%%P"
    echo !CAND! | findstr /I "\\hermes\\" >nul
    if errorlevel 1 (
        echo !CAND! | findstr /I "WindowsApps" >nul
        if errorlevel 1 (
            set "BASEPY=!CAND!"
            goto :eof
        )
    )
)

REM Rutas tipicas de instalacion
for %%P in (
    "%LocalAppData%\Programs\Python\Python312\python.exe"
    "%LocalAppData%\Programs\Python\Python311\python.exe"
    "%LocalAppData%\Programs\Python\Python310\python.exe"
    "%ProgramFiles%\Python312\python.exe"
    "%ProgramFiles%\Python311\python.exe"
    "%ProgramFiles%\Python310\python.exe"
) do (
    if exist %%~P (
        set "BASEPY=%%~P"
        goto :eof
    )
)
goto :eof
