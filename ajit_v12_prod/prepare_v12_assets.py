#!/usr/bin/env python3
"""
Prepares lightweight, verified V12.0 visual assets for BOTH Gate 2 Dry-Run and Gate 3 GitHub Actions:
1. Real Esri World Imagery satellite mosaic for Karnataka (z=7, 4x3 tiles -> 1024x768).
2. Devan Studio Host PNGs + u2net_human_seg full-hair foreground alpha mattes.
3. Sample frames from Drive clips for Gate 2 dry-run (Gate 3 uses live 60fps video frames directly).
"""
import io
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path
from PIL import Image

UA = "Mozilla/5.0 (compatible; Google-Agent; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent)"
HOST_SRC = Path.home() / ".local/share/devan_studio_host_9_emotions"
NEEDED_HOSTS = [
    "02_frustration.png",
    "03_stop_warning.png",
    "04_surprise.png",
    "05_confident.png",
    "06_neutral.png",
    "07_tense_concern.png",
    "09_thinking.png",
]


def fetch_esri_karnataka(out_path: Path) -> None:
    if out_path.exists() and out_path.stat().st_size > 40_000:
        print(f"[SKIP] Esri satellite map already exists: {out_path}")
        return
    # Karnataka bounding area at z=7: x in [89..92], y in [57..59]
    z = 7
    xs = [89, 90, 91, 92]
    ys = [57, 58, 59]
    mosaic = Image.new("RGB", (256 * len(xs), 256 * len(ys)))
    for ix, x in enumerate(xs):
        for iy, y in enumerate(ys):
            url = f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=15) as resp:
                tile = Image.open(io.BytesIO(resp.read())).convert("RGB")
            mosaic.paste(tile, (ix * 256, iy * 256))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mosaic.save(out_path, quality=92)
    print(f"[OK] Saved real Esri World Imagery Karnataka mosaic: {out_path} ({mosaic.size})")


def build_host_mattes(assets_dir: Path) -> None:
    bg_dir = assets_dir / "host_bg"
    fg_dir = assets_dir / "host_fg"
    bg_dir.mkdir(parents=True, exist_ok=True)
    fg_dir.mkdir(parents=True, exist_ok=True)

    from rembg import new_session, remove
    session = new_session("u2net_human_seg")

    for name in NEEDED_HOSTS:
        src = HOST_SRC / name
        dst_bg = bg_dir / name
        dst_fg = fg_dir / name
        if not dst_bg.exists():
            # Save JPEG-compressed or clean PNG copy at 1376x768
            shutil.copy2(src, dst_bg)
        if dst_fg.exists() and dst_fg.stat().st_size > 50_000:
            print(f"[SKIP] Matte exists: {dst_fg.name}")
            continue
        print(f"[REMBG] Generating u2net_human_seg full-hair matte for {name}...")
        inp = src.read_bytes()
        out_bytes = remove(inp, session=session)
        dst_fg.write_bytes(out_bytes)
        print(f"  -> {dst_fg.name} ({dst_fg.stat().st_size // 1024} KB)")


def extract_sample_clip_frames(clips_dir: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    samples = [
        ("clip01_pradeep_unedited.mp4", 14.5, "sample_clip01.jpg"),
        ("clip04_pratap_savarkar.mp4", 9.0, "sample_clip04.jpg"),
        ("clip05_kabzaa_clash.mp4", 6.0, "sample_clip05.jpg"),
        ("clip09_urdu_sdpi.mp4", 6.5, "sample_clip09.jpg"),
        ("clip11_abdul_razak.mp4", 4.0, "sample_clip11.jpg"),
    ]
    for fname, ts, out_name in samples:
        src = clips_dir / fname
        dst = out_dir / out_name
        if not src.exists():
            continue
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-ss", str(ts), "-i", str(src), "-frames:v", "1", "-q:v", "2", str(dst)],
            check=True,
        )
        print(f"[OK] Extracted {dst.name}")


def main():
    root = Path(__file__).parent
    assets = root / "assets"
    fetch_esri_karnataka(assets / "esri_karnataka_sat.jpg")
    build_host_mattes(assets)
    extract_sample_clip_frames(Path("/working_dir/c_b95cb51a027105b2/drive_clips"), assets / "dryrun_frames")


if __name__ == "__main__":
    main()
