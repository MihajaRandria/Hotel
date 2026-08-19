#!/bin/bash
# Script de lancement de l'application Hotel App - Gestion Hôtelière
# Usage : ./start.sh [--prod]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=================================================="
echo "  Hotel App - Application de Gestion Hôtelière"
echo "=================================================="
echo ""

# Vérifier Python
if ! command -v python3 &> /dev/null; then
    echo "Erreur : Python 3 n'est pas installé."
    exit 1
fi

# Installer les dépendances si nécessaire
if [ ! -d "venv" ]; then
    echo "Création de l'environnement virtuel..."
    python3 -m venv venv
fi

source venv/bin/activate
echo "Installation des dépendances..."
pip install -q -r requirements.txt

# Créer les répertoires nécessaires
mkdir -p exports logs

# Lancement
if [ "$1" == "--prod" ]; then
    echo "Lancement en mode PRODUCTION (Gunicorn)..."
    echo "Accès : http://0.0.0.0:8051"
    gunicorn app:server -b 0.0.0.0:8051 -w 4 --timeout 120
else
    echo "Lancement en mode DÉVELOPPEMENT..."
    echo "Accès : http://127.0.0.1:8051"
    python3 app.py
fi
