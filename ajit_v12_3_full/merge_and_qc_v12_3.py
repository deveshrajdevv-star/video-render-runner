import argparse, glob, json, os, subprocess, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunks-dir", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out-dir", default="out_master")
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    chunks = sorted(glob.glob(os.path.join(args.chunks_dir, "**", "chunk_*.mp4"), recursive=True))
    if len(chunks) < 20:
        sys.exit(f"Expected 20 chunks, found {len(chunks)}: {chunks}")

    concat_txt = os.path.join(args.out_dir, "concat_list.txt")
    with open(concat_txt, "w") as f:
        for c in chunks:
            f.write(f"file '{os.path.abspath(c)}'\n")

    vid_only = os.path.join(args.out_dir, "video_merged.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt,
        "-c", "copy", vid_only
    ], check=True)

    final_mp4 = os.path.join(args.out_dir, "AJIT_HANAMAKKANAVAR_V12_3_FULL_16MIN_1080p60.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-i", vid_only, "-i", args.audio,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart",
        final_mp4
    ], check=True)

    # Gate 4 Decoded-MP4 QC: ffprobe + decode integrity + 16-frame contact sheet across ALL 6 Acts
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", final_mp4
    ]).decode())
    dur = float(probe["format"]["duration"])
    vstream = next(s for s in probe["streams"] if s["codec_type"] == "video")
    astream = next(s for s in probe["streams"] if s["codec_type"] == "audio")

    # Zero decode errors check
    dec = subprocess.run(["ffmpeg", "-v", "error", "-i", final_mp4, "-f", "null", "-"], capture_output=True, text=True)
    decode_errs = dec.stderr.strip()

    # 16-frame decoded contact sheet evenly spaced from 0:05 to dur-5
    thumbs = []
    for i in range(16):
        ts = 5.0 + (dur - 10.0) * (i / 15.0)
        th = os.path.join(args.out_dir, f"qc_{i:02d}.jpg")
        subprocess.run([
            "ffmpeg", "-y", "-ss", f"{ts:.2f}", "-i", final_mp4, "-vframes", "1",
            "-vf", f"scale=640:360,drawtext=text='t={int(ts//60):02d}\\:{int(ts%60):02d}':x=10:y=10:fontsize=22:fontcolor=yellow:box=1:boxcolor=black@0.75",
            "-q:v", "3", th
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        thumbs.append(th)

    sheet = os.path.join(args.out_dir, "AJIT_V12_3_FULL_16FRAME_QC_SHEET.jpg")
    cmd = ["ffmpeg", "-y"]
    for t in thumbs: cmd += ["-i", t]
    cmd += [
        "-filter_complex",
        "[0:v][1:v][2:v][3:v]hstack=inputs=4[r0];"
        "[4:v][5:v][6:v][7:v]hstack=inputs=4[r1];"
        "[8:v][9:v][10:v][11:v]hstack=inputs=4[r2];"
        "[12:v][13:v][14:v][15:v]hstack=inputs=4[r3];"
        "[r0][r1][r2][r3]vstack=inputs=4[out]",
        "-map", "[out]", "-q:v", "3", sheet
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    report = {
        "final_mp4": os.path.basename(final_mp4),
        "size_mb": round(os.path.getsize(final_mp4) / (1024 * 1024), 2),
        "duration_s": round(dur, 2),
        "duration_min": round(dur / 60.0, 2),
        "width": vstream["width"],
        "height": vstream["height"],
        "r_frame_rate": vstream["r_frame_rate"],
        "color_space": vstream.get("color_space", ""),
        "audio_sample_rate": astream["sample_rate"],
        "audio_channels": astream["channels"],
        "decode_exit_code": dec.returncode,
        "decode_errors": decode_errs,
        "chunks_merged": len(chunks),
        "qc_pass": (dec.returncode == 0 and not decode_errs and vstream["width"] == 1920 and vstream["height"] == 1080)
    }
    rep_path = os.path.join(args.out_dir, "v12_3_full_qc_report.json")
    with open(rep_path, "w") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))
    if not report["qc_pass"]:
        sys.exit("GATE 4 QC FAILED!")

if __name__ == "__main__":
    main()
