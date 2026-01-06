#!/bin/bash
# Protocol Verification GUI Launcher for Linux/Mac
# Uses shared virtual environment in ~/.local/share/ProtocolVerificationGUI

echo "========================================"
echo "Protocol Verification GUI"
echo "Fazenda DF - Consulta de Protocolos"
echo "========================================"
echo ""

# Get script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
echo "Diretório do projeto: $SCRIPT_DIR"
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python3 não encontrado!"
    echo "Por favor, instale Python 3.8 ou superior."
    read -p "Pressione Enter para sair..."
    exit 1
fi

echo "Python encontrado: $(python3 --version)"
echo ""

# Define shared venv path in .local
VENV_PATH="$HOME/.local/share/ProtocolVerificationGUI/venv"
echo "Ambiente virtual compartilhado: $VENV_PATH"
echo ""

# Check if shared virtual environment exists
if [ ! -d "$VENV_PATH" ]; then
    echo "========================================"
    echo "Primeira execução detectada"
    echo "========================================"
    echo ""
    echo "Criando ambiente virtual compartilhado..."
    echo "(Este ambiente será reutilizado por todas as versões)"
    echo ""
    
    # Create .local directory
    mkdir -p "$HOME/.local/share/ProtocolVerificationGUI"
    
    python3 -m venv "$VENV_PATH"
    if [ $? -ne 0 ]; then
        echo ""
        echo "ERROR: Falha ao criar ambiente virtual"
        echo ""
        read -p "Pressione Enter para sair..."
        exit 1
    fi
    echo "Ambiente virtual criado!"
    echo ""
    
    echo "Ativando ambiente virtual..."
    source "$VENV_PATH/bin/activate"
    if [ $? -ne 0 ]; then
        echo "ERROR: Falha ao ativar ambiente virtual"
        read -p "Pressione Enter para sair..."
        exit 1
    fi
    
    echo ""
    echo "Instalando dependências..."
    echo "(Isso pode levar alguns minutos na primeira vez)"
    echo ""
    python -m pip install --upgrade pip > /dev/null 2>&1
    pip install -r "$SCRIPT_DIR/requirements.txt"
    if [ $? -ne 0 ]; then
        echo ""
        echo "ERROR: Falha ao instalar dependências"
        echo ""
        echo "Tente executar manualmente:"
        echo "  source \"$VENV_PATH/bin/activate\""
        echo "  pip install -r requirements.txt"
        echo ""
        read -p "Pressione Enter para sair..."
        exit 1
    fi
    echo ""
    echo "Dependências instaladas com sucesso!"
    echo ""
else
    echo "Ambiente virtual compartilhado encontrado!"
    echo "Ativando..."
    source "$VENV_PATH/bin/activate"
    if [ $? -ne 0 ]; then
        echo "ERROR: Falha ao ativar ambiente virtual"
        read -p "Pressione Enter para sair..."
        exit 1
    fi
    echo ""
fi

echo "========================================"
echo "Iniciando aplicação..."
echo "========================================"
echo ""
echo "Aguarde a janela da aplicação abrir..."
echo ""

# Change to script directory and run the GUI application
cd "$SCRIPT_DIR"
python gui_app.py
EXIT_CODE=$?

# Deactivate virtual environment
deactivate

echo ""
echo "========================================"
if [ $EXIT_CODE -eq 0 ]; then
    echo "Aplicação encerrada normalmente"
else
    echo "Aplicação encerrada com código de erro: $EXIT_CODE"
fi
echo "========================================"
echo ""
echo "NOTA: O ambiente virtual está em:"
echo "$VENV_PATH"
echo ""
read -p "Pressione Enter para sair..."
