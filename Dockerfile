FROM node:22-bookworm-slim AS frontend-build
WORKDIR /web/frontend
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM debian:trixie-slim AS native-build
RUN apt-get update && apt-get install -y --no-install-recommends g++-mingw-w64-i686-posix && rm -rf /var/lib/apt/lists/*
WORKDIR /native
COPY windows/VideoRenderer.cpp windows/WallLayout.h ./
RUN i686-w64-mingw32-g++ -std=c++17 -O2 -static -s -municode -mwindows -o MegaIP.VideoRenderer.exe VideoRenderer.cpp -ld3d11 -ldxgi -ldcomp -lmfplat -lmfuuid -lole32 -loleaut32 -lshlwapi -luuid -lgdi32

FROM debian:bookworm-slim AS player-build
RUN apt-get update && apt-get install -y --no-install-recommends mono-devel && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY windows/Player.cs windows/Updater.cs windows/Commercials.cs windows/Performance.cs windows/Fleet.cs ./
COPY --from=native-build /native/MegaIP.VideoRenderer.exe ./
RUN test -f /usr/lib/mono/4.5-api/mscorlib.dll && mcs -sdk:4.5 -warnaserror:8001 -resource:MegaIP.VideoRenderer.exe,MegaIP.VideoRenderer.exe -target:winexe -optimize+ -platform:anycpu -out:MegaIP.Player.exe -r:System.dll -r:System.Core.dll -r:System.Drawing.dll -r:System.Windows.Forms.dll -r:System.Web.Extensions.dll Player.cs Updater.cs Commercials.cs Performance.cs Fleet.cs

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir -r requirements.txt && groupadd -r painel && useradd -r -g painel painel && mkdir /data && chown painel:painel /data
COPY app.py access.py ixc.py backups.py player_updates.py commercials.py diagnostics.py fleet.py ./
COPY --from=player-build /build/MegaIP.Player.exe /opt/megaip/MegaIP.Player.exe
COPY --from=native-build /native/MegaIP.VideoRenderer.exe /opt/megaip/MegaIP.VideoRenderer.exe
ENV PLAYER_BINARY=/opt/megaip/MegaIP.Player.exe
COPY static/ static/
COPY --from=frontend-build /web/static/console/ static/console/
USER painel
EXPOSE 8080
CMD ["python","app.py"]
