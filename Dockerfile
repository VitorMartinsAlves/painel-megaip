FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && groupadd -r painel && useradd -r -g painel painel && mkdir /data && chown painel:painel /data
COPY app.py ixc.py backups.py ./
COPY static/ static/
USER painel
EXPOSE 8080
CMD ["python","app.py"]
