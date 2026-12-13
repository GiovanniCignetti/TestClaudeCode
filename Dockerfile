FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV DB_PATH=/data/veille.sqlite3
VOLUME /data
EXPOSE 8000
# Site : uvicorn. Digest quotidien (cron de l'hôte) :
#   docker exec <conteneur> python -m veille_ao --abonnes --envoyer --db /data/veille.sqlite3
CMD ["uvicorn", "veille_ao.web:app", "--host", "0.0.0.0", "--port", "8000"]
