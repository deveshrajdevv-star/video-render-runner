import argparse
import json
import os
import subprocess
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

W, H, FPS = 1920, 1080, 60

def make_clip_overlay(label, sub, subtitle, font_path, badge_note="ORIGINAL ARCHIVAL AUDIO · UNCUT RECORD"):
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    f22 = ImageFont.truetype(font_path, 22, layout_engine=ImageFont.Layout.RAQM)
    f32 = ImageFont.truetype(font_path, 32, layout_engine=ImageFont.Layout.RAQM)
    f38 = ImageFont.truetype(font_path, 38, layout_engine=ImageFont.Layout.RAQM)
    # Top-left archive tag
    d.rectangle([64, 54, 660, 104], fill=(10, 12, 18, 218))
    d.rectangle([64, 54, 72, 104], fill=(225, 29, 72, 255))
    d.text((88, 64), label, font=f22, fill=(248, 250, 252, 255))
    # Lower-third above subtitle
    d.rounded_rectangle([68, 825, 1120, 940], radius=10, fill=(9, 12, 18, 226))
    d.rectangle([68, 825, 78, 940], fill=(245, 158, 11, 255))
    d.text((102, 842), sub, font=f32, fill=(255, 255, 255, 255))
    d.text((102, 892), badge_note, font=f22, fill=(251, 191, 36, 255))
    # Subtitle pill
    if subtitle:
        bb = d.textbbox((0, 0), subtitle, font=f38)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        pw, ph = min(1620, tw + 72), th + 30
        x0, y0 = (W - pw) // 2, H - ph - 44
        d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=12, fill=(8, 10, 15, 220), outline=(255, 255, 255, 40), width=1)
        d.rectangle([x0 + 10, y0, x0 + pw - 10, y0 + 3], fill=(225, 29, 72, 255))
        d.text((x0 + (pw - tw) // 2 - bb[0], y0 + (ph - th) // 2 - bb[1]), subtitle, font=f38, fill=(255, 255, 255, 255))
    arr = np.array(ov)
    return cv2.cvtColor(arr, cv2.COLOR_RGBA2BGRA)

def blend_bgra(dst_bgr, ov_bgra):
    a = ov_bgra[:, :, 3:4].astype(np.float32) / 255.0
    return (ov_bgra[:, :, :3].astype(np.float32) * a + dst_bgr.astype(np.float32) * (1.0 - a)).astype(np.uint8)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--chunk", type=int, required=True)
    ap.add_argument("--total-chunks", type=int, default=20)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    with open(os.path.join(args.root, "beats_v6.json")) as f:
        cfg = json.load(f)
    beats = cfg["beats"]
    total_frames = int(cfg["total_frames"])

    f0 = (total_frames * args.chunk) // args.total_chunks
    f1 = (total_frames * (args.chunk + 1)) // args.total_chunks
    print(f"[Chunk {args.chunk:02d}] Rendering exact frames {f0}..{f1-1} ({f1-f0} frames @ 1080p60)...", flush=True)

    # Open streaming libx264 pipe (ZERO disk frame bloat!)
    ff = subprocess.Popen([
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-r", str(FPS), args.out
    ], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    font_path = os.path.join(args.root, "www", "assets", "AnekKannada.ttf")
    clip_caps = {}
    clip_ovs = {}

    def get_clip_frame(b, f):
        cid = b["seg_id"]
        if cid not in clip_caps:
            cpath = os.path.join(args.root, b["clip_file"])
            cap = cv2.VideoCapture(cpath)
            clip_caps[cid] = (cap, cap.get(cv2.CAP_PROP_FPS) or 30.0)
            clip_ovs[cid] = make_clip_overlay(b["label"], b["sub"], b["subtitle"], font_path, b.get("badge_note", "ORIGINAL ARCHIVAL AUDIO · UNCUT RECORD"))
        cap, cfps = clip_caps[cid]
        rel_sec = b.get("clip_offset_sec", 0.0) + (f - b["start_frame"]) / FPS
        target_cf = int(rel_sec * cfps)
        cap.set(cv2.CAP_PROP_POS_FRAMES, target_cf)
        ok, frame = cap.read()
        if not ok or frame is None:
            frame = np.zeros((H, W, 3), dtype=np.uint8)
        else:
            # Cover-scale to 1920x1080
            fh, fw = frame.shape[:2]
            sc = max(W / fw, H / fh)
            nw, nh = int(round(fw * sc)), int(round(fh * sc))
            frame = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
            x0, y0 = (nw - W) // 2, (nh - H) // 2
            frame = frame[y0:y0 + H, x0:x0 + W]
        return blend_bgra(frame, clip_ovs[cid])

    html_url = "file://" + os.path.abspath(os.path.join(args.root, "www", "doc_engine_v6.html"))
    t0 = time.time()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--allow-file-access-from-files"]
        )
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        page.goto(html_url, wait_until="networkidle")
        page.evaluate("() => document.fonts.ready")
        page.evaluate("(b) => window.loadBeats(b)", beats)

        b_idx = 0
        for f in range(f0, f1):
            while b_idx + 1 < len(beats) and f >= beats[b_idx]["end_frame"]:
                b_idx += 1
            b = beats[b_idx]
            if b["kind"] == "clip":
                img_bgr = get_clip_frame(b, f)
            else:
                page.evaluate("(fr) => window.seekFrame(fr)", f)
                jpg_bytes = page.screenshot(type="jpeg", quality=92)
                img_bgr = cv2.imdecode(np.frombuffer(jpg_bytes, np.uint8), cv2.IMREAD_COLOR)
            ff.stdin.write(img_bgr.tobytes())
            if (f - f0) % 300 == 0 and f > f0:
                dt = time.time() - t0
                print(f"[Chunk {args.chunk:02d}] {f-f0}/{f1-f0} frames ({(f-f0)/max(dt,0.1):.1f} fps)", flush=True)
        browser.close()

    for cap, _ in clip_caps.values():
        cap.release()
    ff.stdin.close()
    ff.wait()
    print(f"[Chunk {args.chunk:02d}] DONE in {time.time()-t0:.1f}s -> {args.out}", flush=True)

if __name__ == "__main__":
    main()
