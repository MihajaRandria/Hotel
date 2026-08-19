# Dockerfile pour Hotel App - Gestion Hôtelière
FROM python:3.11-slim

# Variables d'environnement pour Python
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8051 \
    HOST=0.0.0.0

WORKDIR /app

# Installer les dépendances
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copier le code de l'application
COPY . .

# Créer les répertoires nécessaires
RUN mkdir -p logs exports

# Exposer le port
EXPOSE 8051

# Commande de démarrage avec Gunicorn
CMD ["gunicorn", "app:server", "-b", "0.0.0.0:8051", "-w", "4", "--timeout", "120"]
