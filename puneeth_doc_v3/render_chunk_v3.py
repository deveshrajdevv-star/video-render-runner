#!/usr/bin/env python3
"""V3 Zero-Loop Frame-Exact 1080p60 Chunk Renderer & Local QC Still Generator."""
import os, sys, json, time, base64, argparse, subprocess
import cv2
from playwright.sync_api import sync_playwright

def find_chromium():
    for p in [os.environ.get("CHROME_PATH"), "/usr/bin/chromium", "/usr/bin/chromium-browser", "/usr/bin/google-chrome"]:
        if p and os.path.exists(p):
            return p
    return None

class VideoFrameCache:
    """Zero-loop OpenCV frame reader with LRU cap limit so memory stays tiny across 245+ unique clips."""
    def __init__(self, search_dirs, max_open=8):
        self.search_dirs = search_dirs
        self.max_open = max_open
        self.caps = {}
        self.order = []
        self.meta = {}

    def _resolve(self, filename):
        for d in self.search_dirs:
            p = os.path.join(d, filename)
            if os.path.exists(p):
                return p
        raise FileNotFoundError(f"Video not found: {filename} in {self.search_dirs}")

    def get_frame_uri(self, filename, local_sec):
        if filename not in self.caps:
            if len(self.order) >= self.max_open:
                old = self.order.pop(0)
                self.caps[old].release()
                del self.caps[old]
            path = self._resolve(filename)
            cap = cv2.VideoCapture(path)
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
            self.caps[filename] = cap
            self.meta[filename] = (fps, n_frames)
            self.order.append(filename)
        cap = self.caps[filename]
        fps, n_frames = self.meta[filename]
        # STRICT ZERO-LOOP: clamp cleanly to [0, n_frames - 1]
        idx = max(0, min(n_frames - 1, int(local_sec * fps)))
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok or frame is None:
            return None
        ok2, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 84])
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
    local_t = max(0.0, t - b["start"])
    if b["type"] == "archival_intercut":
        return b["video"], b.get("clip_start_offset", 0.0) + local_t
    if b["type"] == "broll_full":
        return b["video"], local_t
    if b["type"] == "devan_3layer" and "mon_video" in b:
        return b["mon_video"], local_t
    return None, 0.0

def load_data_uri(path, mime):
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode("ascii")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets-dir", required=True)
    ap.add_argument("--beats", required=True)
    ap.add_argument("--template", required=True)
    ap.add_argument("--from-sec", type=float, default=0.0)
    ap.add_argument("--to-sec", type=float, default=None)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--out", default="chunk.mp4")
    ap.add_argument("--stills", default=None)
    ap.add_argument("--stills-dir", default="qc_stills_v3")
    args = ap.parse_args()

    assets_dir = os.path.abspath(args.assets_dir)
    with open(args.beats, encoding="utf-8") as f:
        cfg = json.load(f)
    beats = cfg["beats"]
    tot_dur = float(cfg["total_duration"])
    to_sec = tot_dur if args.to_sec is None else min(tot_dur, args.to_sec)

    # Determine which static assets are needed in [from_sec, to_sec] (or stills)
    needed_emos = set()
    needed_scenes = set()
    if args.stills:
        ts_list = [float(x) for x in args.stills.split(",")]
        for ts in ts_list:
            for b in beats:
                if b["start"] <= ts <= b["end"]:
                    if b["type"] == "devan_3layer": needed_emos.add(b["emotion"])
                    if b["type"] == "cinema_scene": needed_scenes.add(b["img"])
    else:
        for b in beats:
            if b["end"] >= args.from_sec - 0.5 and b["start"] <= to_sec + 0.5:
                if b["type"] == "devan_3layer": needed_emos.add(b["emotion"])
                if b["type"] == "cinema_scene": needed_scenes.add(b["img"])

    assets = {}
    host_dir = os.path.join(assets_dir, "host_v3")
    sc_dir   = os.path.join(assets_dir, "v3_scenes")
    for emo in sorted(needed_emos):
        assets["bg_" + emo] = load_data_uri(os.path.join(host_dir, f"{emo}_bg.jpg"), "image/jpeg")
        assets["fg_" + emo] = load_data_uri(os.path.join(host_dir, f"{emo}_fg.png"), "image/png")
    for sc in sorted(needed_scenes):
        assets["sc_" + sc]  = load_data_uri(os.path.join(sc_dir, sc), "image/jpeg")

    vcache = VideoFrameCache([
        os.path.join(assets_dir, "cuts"),
        os.path.join(assets_dir, "v3_slices"),
    ])

    chrome = find_chromium()
    with sync_playwright() as p:
        launch_kw = {"headless": True, "args": ["--no-sandbox", "--disable-gpu-sandbox", "--disable-dev-shm-usage"]}
        if chrome:
            launch_kw["executable_path"] = chrome
        browser = p.chromium.launch(**launch_kw)
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.goto("file://" + os.path.abspath(args.template), wait_until="load")
        page.evaluate("([b, a]) => window.initDoc(b, a)", [beats, assets])

        if args.stills:
            os.makedirs(args.stills_dir, exist_ok=True)
            for idx, ts in enumerate(ts_list):
                vf, lt = get_active_video_info(beats, ts)
                furi = vcache.get_frame_uri(vf, lt) if vf else None
                page.evaluate("([t, u]) => window.renderAt(t, u)", [ts, furi])
                out_p = os.path.join(args.stills_dir, f"qc_v3_{idx:02d}_t{ts:.1f}.png")
                page.screenshot(path=out_p)
                print(f"Saved QC still: {out_p}")
        else:
            start_f = int(round(args.from_sec * args.fps))
            end_f   = int(round(to_sec * args.fps))
            total_f = max(1, end_f - start_f)
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "image2pipe", "-vcodec", "mjpeg", "-r", str(args.fps), "-i", "-",
                "-c:v", "libx264", "-preset", "fast", "-crf", str(args.crf), "-pix_fmt", "yuv420p",
                args.out
            ]
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            t0 = time.time()
            for i in range(total_f):
                t = (start_f + i) / args.fps
                vf, lt = get_active_video_info(beats, t)
                furi = vcache.get_frame_uri(vf, lt) if vf else None
                page.evaluate("([t, u]) => window.renderAt(t, u)", [t, furi])
                jpg = page.screenshot(type="jpeg", quality=92)
                proc.stdin.write(jpg)
                if (i + 1) % 300 == 0 or i + 1 == total_f:
                    el = time.time() - t0
                    print(f"  Rendered {i+1}/{total_f} frames ({(i+1)/el:.1f} fps)", flush=True)
            proc.stdin.close()
            ret = proc.wait()
            if ret != 0:
                sys.exit(ret)
        browser.close()
    vcache.close()

if __name__ == "__main__":
    main()
