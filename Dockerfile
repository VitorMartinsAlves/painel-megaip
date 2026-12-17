FROM debian:bookworm-slim AS player-build
RUN apt-get update && apt-get install -y --no-install-recommends mono-mcs libmono-system-windows-forms4.0-cil libmono-system-web-extensions4.0-cil && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY windows/Player.cs windows/Updater.cs windows/Commercials.cs windows/Performance.cs ./
RUN mcs -target:winexe -optimize+ -platform:anycpu -out:MegaIP.Player.exe -r:System.dll -r:System.Core.dll -r:System.Drawing.dll -r:System.Windows.Forms.dll -r:System.Web.Extensions.dll Player.cs Updater.cs Commercials.cs Performance.cs

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir -r requirements.txt && groupadd -r painel && useradd -r -g painel painel && mkdir /data && chown painel:painel /data
COPY app.py ixc.py backups.py player_updates.py commercials.py diagnostics.py ./
COPY --from=player-build /build/MegaIP.Player.exe /opt/megaip/MegaIP.Player.exe
ENV PLAYER_BINARY=/opt/megaip/MegaIP.Player.exe
COPY static/ static/
USER painel
EXPOSE 8080
CMD ["python","app.py"]
