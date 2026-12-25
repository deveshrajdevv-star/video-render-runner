import argparse, json, math, os, subprocess, sys, time
from playwright.sync_api import sync_playwright

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, required=True)
    ap.add_argument("--num-shards", type=int, default=20)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--out-dir", default="out_chunks")
    args = ap.parse_args()

    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(args.out_dir, exist_ok=True)

    # 1. Extract 15fps frames from the 8 bundled logo-free proof clips
    frames_dir = os.path.join(pkg_dir, "clip_frames")
    os.makedirs(frames_dir, exist_ok=True)
    proof_dir = os.path.join(pkg_dir, "proof_clips")
    counts = {}
    for fn in sorted(os.listdir(proof_dir)):
        if not fn.endswith(".mp4"):
            continue
        cid = fn[:-4]
        cdir = os.path.join(frames_dir, cid)
        os.makedirs(cdir, exist_ok=True)
        subprocess.run([
            "ffmpeg", "-y", "-i", os.path.join(proof_dir, fn),
            "-vf", "fps=15,scale=1280:720", "-q:v", "3",
            os.path.join(cdir, "f_%04d.jpg")
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        counts[cid] = len([x for x in os.listdir(cdir) if x.endswith(".jpg")])

    # Patch CLIP_FRAME_COUNTS into beats_v12_3.js for 15fps exact counts
    beats_js = os.path.join(pkg_dir, "beats_v12_3.js")
    with open(beats_js) as f:
        raw = f.read()
    total_dur = float(raw.split("window.TOTAL_DUR = ")[1].split(";")[0])
    beats_part = raw.split("window.BEATS = ")[1]
    with open(beats_js, "w") as f:
        f.write(f"window.TOTAL_DUR = {total_dur};\n")
        f.write("window.CLIP_FRAME_COUNTS = " + json.dumps(counts) + ";\n")
        f.write("window.BEATS = " + beats_part)

    total_frames = int(math.ceil(total_dur * args.fps))
    per_shard = int(math.ceil(total_frames / args.num_shards))
    f_start = args.shard * per_shard
    f_end = min(total_frames, (args.shard + 1) * per_shard)
    if f_start >= total_frames:
        print(f"Shard {args.shard} empty, skipping.")
        return

    out_mp4 = os.path.join(args.out_dir, f"chunk_{args.shard:02d}.mp4")
    print(f"[SHARD {args.shard:02d}/{args.num_shards}] Frames {f_start}..{f_end-1} ({f_end - f_start} frames @ {args.fps}fps) -> {out_mp4}", flush=True)

    ff_cmd = [
        "ffmpeg", "-y",
        "-f", "image2pipe", "-vcodec", "mjpeg", "-framerate", str(args.fps), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", str(args.fps),
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-movflags", "+faststart",
        out_mp4
    ]
    ff = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    t0 = time.time()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            args=["--disable-web-security", "--allow-file-access-from-files", "--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl"]
        )
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(f"file://{pkg_dir}/ajit_v12_3_full_16x9.html", wait_until="load")
        page.wait_for_function("window.ENGINE_READY === true", timeout=30000)
        page.wait_for_timeout(500)

        n = f_end - f_start
        for i, fi in enumerate(range(f_start, f_end)):
            t_sec = fi / float(args.fps)
            page.evaluate(f"window.seek({t_sec:.5f})")
            jpg = page.screenshot(type="jpeg", quality=88)
            ff.stdin.write(jpg)
            if (i + 1) % 300 == 0 or (i + 1) == n:
                el = time.time() - t0
                fps_eff = (i + 1) / max(0.1, el)
                print(f"  [SHARD {args.shard:02d}] {i+1}/{n} ({100*(i+1)/n:.1f}%) | {fps_eff:.2f} fps | elapsed {el/60:.1f}m", flush=True)

        browser.close()

    ff.stdin.close()
    rc = ff.wait()
    if rc != 0:
        sys.exit(f"ffmpeg failed with exit code {rc}")
    sz_mb = os.path.getsize(out_mp4) / (1024 * 1024)
    print(f"[SHARD {args.shard:02d}] DONE: {out_mp4} ({sz_mb:.2f} MB) in {(time.time()-t0)/60:.1f}m", flush=True)

if __name__ == "__main__":
    main()
