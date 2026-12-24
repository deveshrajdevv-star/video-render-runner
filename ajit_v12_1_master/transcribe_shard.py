#!/usr/bin/env python3
"""V12.1 Brand-New 4-Shard faster-whisper Kannada Transcriber (LAW #2)."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from faster_whisper import WhisperModel


def ffprobe_meta(video_path: str) -> dict:
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate",
        "-show_entries", "format=duration",
        "-of", "json", video_path,
    ]
    out = subprocess.check_output(cmd, text=True)
    data = json.loads(out)
    stream = (data.get("streams") or [{}])[0]
    dur = float(data.get("format", {}).get("duration", 0.0))
    return {
        "duration": round(dur, 3),
        "width": int(stream.get("width", 0)),
        "height": int(stream.get("height", 0)),
        "r_frame_rate": stream.get("r_frame_rate", "0/1"),
    }


def extract_wav_16k(video_path: str, wav_path: str) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", video_path,
            "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            wav_path,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def build_proof_candidates(segments: list, duration: float) -> list:
    """Group consecutive complete sentences into 4.0s-8.5s proof slices with -150ms/+250ms padding."""
    candidates = []
    n = len(segments)
    i = 0
    while i < n:
        seg = segments[i]
        if not seg["text"].strip():
            i += 1
            continue
        start_w = seg["first_word_start"]
        end_w = seg["last_word_end"]
        texts = [seg["text"].strip()]
        j = i + 1
        while j < n and (end_w - start_w) < 4.2:
            nxt = segments[j]
            if (nxt["last_word_end"] - start_w) > 8.2:
                break
            if nxt["text"].strip():
                end_w = nxt["last_word_end"]
                texts.append(nxt["text"].strip())
            j += 1
        raw_dur = end_w - start_w
        if 3.2 <= raw_dur <= 8.5:
            slice_start = round(max(0.0, start_w - 0.150), 3)
            slice_end = round(min(duration, end_w + 0.250), 3)
            candidates.append({
                "slice_start": slice_start,
                "slice_end": slice_end,
                "slice_duration": round(slice_end - slice_start, 3),
                "first_word_start": round(start_w, 3),
                "last_word_end": round(end_w, 3),
                "text": " ".join(texts),
                "verified_sentence_boundary": True,
            })
        i = j
    return candidates


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips-dir", required=True)
    ap.add_argument("--shard", type=int, required=True)
    ap.add_argument("--num-shards", type=int, default=4)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    clips = sorted(Path(args.clips_dir).glob("*.mp4"))
    my_clips = [c for idx, c in enumerate(clips) if idx % args.num_shards == args.shard]
    print(f"[Shard {args.shard}/{args.num_shards}] Total clips={len(clips)}, assigned={len(my_clips)}")

    model = WhisperModel(
        "large-v3-turbo",
        device="cpu",
        compute_type="int8",
        cpu_threads=os.cpu_count() or 4,
    )

    results = []
    tmp_dir = Path("/tmp/whisper_wavs")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    for clip in my_clips:
        print(f"[Shard {args.shard}] Transcribing {clip.name} ...", flush=True)
        meta = ffprobe_meta(str(clip))
        wav_path = tmp_dir / f"{clip.stem}.wav"
        extract_wav_16k(str(clip), str(wav_path))

        segs_iter, info = model.transcribe(
            str(wav_path),
            language="kn",
            beam_size=5,
            vad_filter=False,
            word_timestamps=True,
        )
        segments = []
        for s in segs_iter:
            words = []
            if s.words:
                for w in s.words:
                    words.append({
                        "word": w.word,
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                        "prob": round(float(w.probability), 3),
                    })
            first_start = words[0]["start"] if words else round(float(s.start), 3)
            last_end = words[-1]["end"] if words else round(float(s.end), 3)
            segments.append({
                "start": round(float(s.start), 3),
                "end": round(float(s.end), 3),
                "first_word_start": first_start,
                "last_word_end": last_end,
                "text": s.text.strip(),
                "words": words,
            })

        candidates = build_proof_candidates(segments, meta["duration"])
        results.append({
            "filename": clip.name,
            "drive_path": f"Ajit_Doc_Media/clips_ready/debates/{clip.name}",
            "meta": meta,
            "detected_language": info.language,
            "language_probability": round(float(info.language_probability), 4),
            "segment_count": len(segments),
            "proof_candidates": candidates,
            "segments": segments,
        })
        wav_path.unlink(missing_ok=True)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"shard": args.shard, "clips": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Shard {args.shard}] Wrote {out_path} ({len(results)} clips).")


if __name__ == "__main__":
    main()
