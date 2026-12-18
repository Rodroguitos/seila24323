#!/bin/bash
# Script de inicialização do JARVIS Mark-LVIII

cd "$(dirname "$0")"

echo "🤖 Iniciando JARVIS Mark-LVIII..."
echo ""

# Ativa o ambiente virtual
source .venv/bin/activate

# Verifica se a chave API está configurada
if ! grep -q "gemini_api_key" config/api_keys.json 2>/dev/null; then
    echo "⚠️  Atenção: Configure sua chave Gemini API em config/api_keys.json"
    echo ""
fi

# Inicia o JARVIS
python main.py

deactivate
