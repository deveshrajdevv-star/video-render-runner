#!/usr/bin/env python3
"""V13.0 Gate 3 Merge + Gate 4 Decoded-MP4 Broadcast QC."""
import argparse
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunks-dir", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    chunks_dir = Path(args.chunks_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    chunks = sorted(chunks_dir.rglob("chunk_*.mp4"), key=lambda p: int(p.stem.split("_")[-1]))
    assert len(chunks) >= 1, f"No chunks found in {chunks_dir}"
    expected = [f"chunk_{i:02d}.mp4" for i in range(len(chunks))]
    actual = [c.name for c in chunks]
    assert actual == expected, f"Chunk order mismatch! actual={actual} expected={expected}"
    print(f"Concatenating {len(chunks)} native 1080p60 chunks: {actual[0]} .. {actual[-1]}")

    concat_txt = out_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{c.resolve()}'" for c in chunks) + "\n", encoding="utf-8")

    master_mp4 = out_dir / "AJIT_HANAMAKKANAVAR_V13_0_ACT1_1080p60.mp4"
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", args.audio,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        str(master_mp4),
    ], check=True)

    # 1. ffprobe verification
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(master_mp4)
    ], text=True))
    v_st = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a_st = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    v_dur = float(v_st.get("duration", probe["format"]["duration"]))
    a_dur = float(a_st.get("duration", probe["format"]["duration"]))
    av_offset = round(abs(v_dur - a_dur), 3)

    # 2. EBU R128 loudness check
    eb = subprocess.run([
        "ffmpeg", "-i", str(master_mp4), "-af", "ebur128=peak=true", "-f", "null", "-"
    ], capture_output=True, text=True)
    lufs, tp = None, None
    for line in eb.stderr.splitlines():
        s = line.strip()
        if s.startswith("I:") and "LUFS" in s:
            lufs = float(s.split()[1])
        elif s.startswith("Peak:") and "dBFS" in s:
            tp = float(s.split()[1])

    # 3. Black frame & decode error check
    bd = subprocess.run([
        "ffmpeg", "-v", "info", "-i", str(master_mp4), "-vf", "blackdetect=d=0.5:pix_th=0.10", "-f", "null", "-"
    ], capture_output=True, text=True)
    black_events = [ln for ln in bd.stderr.splitlines() if "black_start:" in ln]

    dec = subprocess.run([
        "ffmpeg", "-v", "error", "-i", str(master_mp4), "-f", "null", "-"
    ], capture_output=True, text=True)
    decode_errors = [ln for ln in dec.stderr.splitlines() if ln.strip()]

    # 4. OpenCV Frame-Diff Static Hold Detection
    cap = cv2.VideoCapture(str(master_mp4))
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    step = max(1, int(round(fps * 0.25)))
    prev_small = None
    cur_static = 0.0
    max_static = 0.0
    static_violations = 0
    for fidx in range(0, total_frames, step):
        cap.set(cv2.CAP_PROP_POS_FRAMES, fidx)
        ok, frm = cap.read()
        if not ok:
            break
        sm = cv2.resize(cv2.cvtColor(frm, cv2.COLOR_BGR2GRAY), (160, 90))
        if prev_small is not None:
            diff = float(np.mean(cv2.absdiff(sm, prev_small)))
            if diff < 0.08:
                cur_static += 0.25
                if cur_static > max_static:
                    max_static = cur_static
            else:
                if cur_static > 1.5:
                    static_violations += 1
                cur_static = 0.0
        prev_small = sm
    if cur_static > 1.5:
        static_violations += 1

    # 5. Generate 16-frame decoded MP4 Contact Sheet (4x4 grid)
    tw, th = 480, 270
    sheet = Image.new("RGB", (tw * 4 + 20, th * 4 + 20), (10, 13, 18))
    draw = ImageDraw.Draw(sheet)
    for i in range(16):
        fidx = int((i + 0.5) * total_frames / 16)
        cap.set(cv2.CAP_PROP_POS_FRAMES, fidx)
        ok, frm = cap.read()
        if not ok:
            continue
        rgb = cv2.cvtColor(frm, cv2.COLOR_BGR2RGB)
        im = Image.fromarray(rgb).resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, 4)
        x, y = 4 + c * (tw + 4), 4 + r * (th + 4)
        sheet.paste(im, (x, y))
        t_sec = fidx / fps
        draw.rectangle([x + 6, y + 6, x + 92, y + 28], fill=(10, 13, 18))
        draw.text((x + 12, y + 10), f"{int(t_sec//60):02d}:{int(t_sec%60):02d}", fill=(245, 166, 35))
    cap.release()
    sheet_path = out_dir / "AJIT_V13_0_ACT1_16FRAME_CONTACT_SHEET.png"
    sheet.save(sheet_path, "PNG")

    qc = {
        "schema": "v13_0_gate4_qc_report",
        "file": master_mp4.name,
        "size_mb": round(master_mp4.stat().st_size / (1024 * 1024), 2),
        "width": int(v_st["width"]),
        "height": int(v_st["height"]),
        "sar": v_st.get("sample_aspect_ratio", "1:1"),
        "dar": v_st.get("display_aspect_ratio", "16:9"),
        "r_frame_rate": v_st["r_frame_rate"],
        "avg_frame_rate": v_st["avg_frame_rate"],
        "pix_fmt": v_st["pix_fmt"],
        "color_space": v_st.get("color_space"),
        "video_duration_s": round(v_dur, 3),
        "audio_duration_s": round(a_dur, 3),
        "av_offset_s": av_offset,
        "audio_sample_rate": int(a_st["sample_rate"]),
        "integrated_lufs": lufs,
        "true_peak_dbfs": tp,
        "black_frames_over_0_5s": len(black_events),
        "decode_errors": len(decode_errors),
        "max_static_hold_s": round(max_static, 2),
        "static_holds_over_1_5s": static_violations,
        "contact_sheet": sheet_path.name,
    }
    qc_path = out_dir / "v13_0_act1_qc_report.json"
    qc_path.write_text(json.dumps(qc, indent=2), encoding="utf-8")
    print("GATE 4 QC REPORT:\n", json.dumps(qc, indent=2))


if __name__ == "__main__":
    main()
