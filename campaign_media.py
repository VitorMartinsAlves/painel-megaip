"""Immutable media catalog built from the same campaign definitions as the UI."""
import hashlib
import io
import os
import re
import struct
from pathlib import Path
from flask import abort, send_file

MAX_PACK = 32 * 1024 * 1024

def inspect_pack(path):
    size = path.stat().st_size
    if not 12 < size <= MAX_PACK:
        raise ValueError("Invalid campaign pack size")
    with path.open("rb") as f:
        if f.read(4) != b"MIP3":
            raise ValueError("Invalid campaign pack")
        loop, count = struct.unpack("<II", f.read(8))
        if not 4 <= loop <= 120 or not 1 <= count <= 8:
            raise ValueError("Invalid campaign timing")
        starts = []
        for _ in range(count):
            start, = struct.unpack("<I", f.read(4))
            if start >= loop or (starts and start <= starts[-1]) or (not starts and start != 0):
                raise ValueError("Invalid campaign shot")
            starts.append(start)
            for _ in range(13):
                length, = struct.unpack("<I", f.read(4))
                if not 2 <= length <= 4 * 1024 * 1024 or f.tell() + length > size:
                    raise ValueError("Invalid tile length")
                if f.read(2) != b"\xff\xd8":
                    raise ValueError("Invalid JPEG")
                f.seek(length - 2, 1)
        if f.tell() != size:
            raise ValueError("Trailing campaign bytes")
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "size": size, "loop_seconds": loop, "starts": starts}

def register_media(app):
    root = os.environ.get("CAMPAIGN_MEDIA_DIR")
    catalog, paths, offsets = {}, {}, {}
    if root:
        for path in sorted(Path(root).glob("*.mip")):
            if not re.fullmatch(r"[a-z0-9-]{1,40}", path.stem):
                continue
            try:
                info = inspect_pack(path)
            except (ValueError, OSError, struct.error):
                app.logger.error("Invalid campaign media: %s", path.name)
                continue
            catalog[path.stem] = info
            paths[info["sha256"]] = path
            # Index the validated pack without duplicating JPEG files on disk.
            ranges=[]
            with path.open("rb") as f:
                f.seek(12)
                for _ in info["starts"]:
                    f.read(4)
                    tiles=[]
                    for _ in range(13):
                        length,=struct.unpack("<I",f.read(4))
                        tiles.append((f.tell(),length))
                        f.seek(length,1)
                    ranges.append(tiles)
            offsets[info["sha256"]]=ranges
    @app.get("/api/campaign/media/<digest>")
    def media(digest):
        if digest not in paths:
            abort(404)
        return send_file(paths[digest], mimetype="application/octet-stream", conditional=True, max_age=31536000)
    @app.get("/api/campaign/media-preview/<digest>/<int:phase>")
    def campaign_media_preview(digest,phase):
        if digest not in paths:
            abort(404)
        path=paths[digest]
        if not 0 <= phase < len(catalog[path.stem]["starts"]):
            abort(404)
        image=path.parent / f"{path.stem}-{phase}.jpg"
        if not image.is_file():
            abort(404)
        return send_file(image,mimetype="image/jpeg",conditional=True,max_age=31536000)
    @app.get("/api/campaign/media-tile/<digest>/<int:phase>/<int:panel>")
    def campaign_media_tile(digest,phase,panel):
        if digest not in paths or not 1<=panel<=13 or not 0<=phase<len(offsets[digest]):
            abort(404)
        offset,length=offsets[digest][phase][panel-1]
        with paths[digest].open("rb") as f:
            f.seek(offset)
            data=f.read(length)
        if len(data)!=length:
            abort(404)
        return send_file(io.BytesIO(data),mimetype="image/jpeg",max_age=31536000)
    return catalog
