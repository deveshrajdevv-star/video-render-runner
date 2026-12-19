#!/usr/bin/env python3
"""Deterministic frame-exact 1080p60 chunk renderer & local QC still generator."""
import os, sys, json, time, base64, argparse, subprocess
import cv2
from playwright.sync_api import sync_playwright

def find_chromium():
    for p in [os.environ.get("CHROME_PATH"), "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"]:
        if p and os.path.exists(p):
            return p
    return None

class VideoFrameCache:
    """Fast OpenCV frame reader for synced archival clips & behind-Devan B-roll loops."""
    def __init__(self, cuts_dir):
        self.cuts_dir = cuts_dir
        self.caps = {}
        self.meta = {}

    def get_frame_uri(self, filename, local_sec, loop=False):
        if filename not in self.caps:
            path = os.path.join(self.cuts_dir, filename)
            cap = cv2.VideoCapture(path)
            fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
            n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
            self.caps[filename] = cap
            self.meta[filename] = (fps, n_frames)
        cap = self.caps[filename]
        fps, n_frames = self.meta[filename]
        idx = int(local_sec * fps)
        if loop:
            idx = idx % max(1, n_frames - 1)
        else:
            idx = max(0, min(n_frames - 1, idx))
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok or frame is None:
            return None
        ok2, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 82])
        if not ok2:
            return None
        return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")

    def close(self):
        for c in self.caps.values():
            c.release()

def get_active_video_info(beats, t):
    b = beats[-1]
    for item in beats:
        if item["start"] <= t <= item["end"]:
            b = item
            break
    if b["type"] == "archival_intercut":
        offset = b.get("clip_start_offset", 0.0) + max(0.0, t - b["start"])
        return b["video"], offset, False
    if b["type"] == "broll_full":
        return b["video"], t, True
    if b["type"] == "devan_3layer":
        if "vid_l" in b:
            return b["vid_l"]["video"], t, True
        if "vid_r" in b:
            return b["vid_r"]["video"], t, True
    return None, 0.0, False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets-dir", required=True, help="Directory containing host/, photos/, cuts/")
    ap.add_argument("--beats", required=True, help="Path to beats_config.json")
    ap.add_argument("--template", required=True, help="Path to doc_engine.html")
    ap.add_argument("--from-sec", type=float, default=0.0)
    ap.add_argument("--to-sec", type=float, default=None)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--out", default="chunk.mp4")
    ap.add_argument("--stills", default=None, help="Comma-separated timestamps for QC PNG stills")
    ap.add_argument("--stills-dir", default="qc_stills")
    args = ap.parse_args()

    assets_dir = os.path.abspath(args.assets_dir)
    with open(args.beats) as f:
        cfg = json.load(f)
    beats = cfg["beats"]
    total_dur = cfg["total_duration"]
    t_start = args.from_sec
    t_end = min(total_dur, args.to_sec) if args.to_sec is not None else total_dur

    # Materialize live HTML with embedded beats & absolute asset path
    with open(args.template) as f:
        html = f.read()
    html = html.replace("__ASSETS__", assets_dir)
    html = html.replace("__BEATS_JSON__", json.dumps(beats, ensure_ascii=False))
    html = html.replace("__TOTAL_DUR__", str(total_dur))
    live_html = os.path.join(os.path.dirname(os.path.abspath(args.out)), f"_live_{os.getpid()}.html")
    os.makedirs(os.path.dirname(live_html) or ".", exist_ok=True)
    with open(live_html, "w") as f:
        f.write(html)

    vcache = VideoFrameCache(os.path.join(assets_dir, "cuts"))
    chrome = find_chromium()

    with sync_playwright() as p:
        launch_kw = {"headless": True, "args": ["--no-sandbox", "--disable-dev-shm-usage", "--allow-file-access-from-files"]}
        if chrome:
            launch_kw["executable_path"] = chrome
        browser = p.chromium.launch(**launch_kw)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto("file://" + live_html, wait_until="load")
        page.wait_for_function("window.__ready === true", timeout=30000)

        if args.stills:
            os.makedirs(args.stills_dir, exist_ok=True)
            for ts_s in args.stills.split(","):
                t = float(ts_s.strip())
                vf, voff, vloop = get_active_video_info(beats, t)
                uri = vcache.get_frame_uri(vf, voff, vloop) if vf else None
                page.evaluate("([tt, u]) => window.seek(tt, u)", [t, uri])
                out_png = os.path.join(args.stills_dir, f"qc_{int(t):04d}s.png")
                page.screenshot(path=out_png, type="png")
                print(f"QC still saved: {out_png}", flush=True)
        else:
            n_frames = max(1, int(round((t_end - t_start) * args.fps)))
            os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
            cmd = [
                "ffmpeg", "-y", "-v", "error",
                "-f", "image2pipe", "-framerate", str(args.fps), "-vcodec", "mjpeg", "-i", "-",
                "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
                "-pix_fmt", "yuv420p", "-profile:v", "high",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                "-movflags", "+faststart", args.out
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            t0 = time.time()
            for i in range(n_frames):
                t = t_start + (i / args.fps)
                vf, voff, vloop = get_active_video_info(beats, t)
                uri = vcache.get_frame_uri(vf, voff, vloop) if vf else None
                page.evaluate("([tt, u]) => window.seek(tt, u)", [t, uri])
                jpg = page.screenshot(type="jpeg", quality=92)
                proc.stdin.write(jpg)
                if i % 60 == 0 or i == n_frames - 1:
                    el = time.time() - t0
                    print(f"Frame {i+1}/{n_frames} (t={t:.2f}s) | {el:.1f}s elapsed", flush=True)
            proc.stdin.close()
            rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"ffmpeg failed with rc={rc}")
            print(f"CHUNK COMPLETE: {args.out} ({n_frames} frames @ {args.fps}fps)", flush=True)

        browser.close()
    vcache.close()
    try:
        os.remove(live_html)
    except OSError:
        pass

if __name__ == "__main__":
    main()
