FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY agent agent
COPY serveur_mcp serveur_mcp
COPY evaluation evaluation
COPY analyse analyse
COPY depot_cible depot_cible
COPY scenarios scenarios
COPY memoire memoire
COPY tests tests
COPY pytest.ini .

CMD ["python", "-m", "agent", "--help"]
