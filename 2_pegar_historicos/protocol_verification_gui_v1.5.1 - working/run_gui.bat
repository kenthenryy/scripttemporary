@echo off
REM Protocol Verification GUI Launcher for Windows
REM Uses shared virtual environment in %APPDATA%\ProtocolVerificationGUI

title Protocol Verification GUI - Launcher

echo ========================================
echo Protocol Verification GUI
echo Fazenda DF - Consulta de Protocolos
echo ========================================
echo.

REM Change to script directory
cd /d "%~dp0"
echo Diretorio do projeto: %CD%
echo.

REM Check if Python is installed
echo Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo ========================================
    echo ERROR: Python nao encontrado!
    echo ========================================
    echo.
    echo Por favor, instale Python 3.8 ou superior.
    echo Download: https://www.python.org/downloads/
    echo.
    echo IMPORTANTE: Durante a instalacao, marque a opcao
    echo "Add Python to PATH"
    echo.
    pause
    exit /b 1
)

python --version
echo Python encontrado com sucesso!
echo.

REM Define shared venv path in AppData
set VENV_PATH=%APPDATA%\ProtocolVerificationGUI\venv
echo Ambiente virtual compartilhado: %VENV_PATH%
echo.

REM Check if shared virtual environment exists
if not exist "%VENV_PATH%\" (
    echo ========================================
    echo Primeira execucao detectada
    echo ========================================
    echo.
    echo Criando ambiente virtual compartilhado...
    echo (Este ambiente sera reutilizado por todas as versoes)
    echo.
    
    REM Create AppData directory
    if not exist "%APPDATA%\ProtocolVerificationGUI\" (
        mkdir "%APPDATA%\ProtocolVerificationGUI"
    )
    
    python -m venv "%VENV_PATH%"
    if errorlevel 1 (
        echo.
        echo ERROR: Falha ao criar ambiente virtual
        echo.
        pause
        exit /b 1
    )
    echo Ambiente virtual criado!
    echo.
    
    echo Ativando ambiente virtual...
    call "%VENV_PATH%\Scripts\activate.bat"
    if errorlevel 1 (
        echo ERROR: Falha ao ativar ambiente virtual
        pause
        exit /b 1
    )
    
    echo.
    echo Instalando dependencias...
    echo (Isso pode levar alguns minutos na primeira vez)
    echo.
    python -m pip install --upgrade pip --quiet
    pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo ERROR: Falha ao instalar dependencias
        echo.
        echo Tente executar manualmente:
        echo   "%VENV_PATH%\Scripts\activate.bat"
        echo   pip install -r requirements.txt
        echo.
        pause
        exit /b 1
    )
    echo.
    echo Dependencias instaladas com sucesso!
    echo.
) else (
    echo Ambiente virtual compartilhado encontrado!
    echo Ativando...
    call "%VENV_PATH%\Scripts\activate.bat"
    if errorlevel 1 (
        echo ERROR: Falha ao ativar ambiente virtual
        pause
        exit /b 1
    )
    echo.
)

echo ========================================
echo Iniciando aplicacao...
echo ========================================
echo.
echo Aguarde a janela da aplicacao abrir...
echo.

REM Run the GUI application
python gui_app.py
set EXIT_CODE=%errorlevel%

REM Deactivate virtual environment
call deactivate 2>nul

echo.
echo ========================================
if %EXIT_CODE% equ 0 (
    echo Aplicacao encerrada normalmente
) else (
    echo Aplicacao encerrada com codigo de erro: %EXIT_CODE%
)
echo ========================================
echo.
echo NOTA: O ambiente virtual esta em:
echo %VENV_PATH%
echo.
pause
