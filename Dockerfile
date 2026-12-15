FROM node:22-bookworm-slim AS campaign-svg
WORKDIR /art
COPY static/display.js static/display.js
COPY campaigns/ campaigns/
COPY tools/render_campaigns.js tools/christmas_art.js tools/
RUN node tools/render_campaigns.js /art/svg

FROM debian:bookworm-slim AS christmas-models
RUN apt-get update && apt-get install -y --no-install-recommends blender python3 ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /art
COPY tools/download_holiday.py tools/render_winter_world.py /art/
RUN python3 /art/download_holiday.py /art/holiday
RUN blender -b -t 4 --python-exit-code 1 --python /art/render_winter_world.py -- /art/holiday /art/winter-world.png

FROM python:3.12-slim AS campaign-render
RUN apt-get update && apt-get install -y --no-install-recommends libcairo2 fonts-dejavu-core fonts-urw-base35 potrace && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir cairosvg==2.8.2 Pillow==11.3.0
COPY --from=campaign-svg /art/svg /art/svg
COPY tools/pack_campaigns.py tools/christmas_game.py /art/
COPY --from=christmas-models /art/winter-world.png /art/winter-world.png
ENV CHRISTMAS_WORLD=/art/winter-world.png
RUN python /art/pack_campaigns.py /art/svg /art/media

FROM debian:bookworm-slim AS player-build
RUN apt-get update && apt-get install -y --no-install-recommends mono-mcs libmono-system-windows-forms4.0-cil libmono-system-web-extensions4.0-cil && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY windows/Player.cs windows/Updater.cs windows/Media.cs windows/Performance.cs ./
RUN mcs -target:winexe -optimize+ -platform:anycpu -out:MegaIP.Player.exe -r:System.dll -r:System.Core.dll -r:System.Drawing.dll -r:System.Windows.Forms.dll -r:System.Web.Extensions.dll Player.cs Updater.cs Media.cs Performance.cs

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && groupadd -r painel && useradd -r -g painel painel && mkdir /data && chown painel:painel /data
COPY app.py ixc.py backups.py player_updates.py campaigns.py campaign_media.py diagnostics.py ./
COPY --from=campaign-render /art/media /opt/megaip/campaign-media
ENV CAMPAIGN_MEDIA_DIR=/opt/megaip/campaign-media
COPY campaigns/ campaigns/
COPY --from=player-build /build/MegaIP.Player.exe /opt/megaip/MegaIP.Player.exe
ENV PLAYER_BINARY=/opt/megaip/MegaIP.Player.exe
COPY static/ static/
USER painel
EXPOSE 8080
CMD ["python","app.py"]
