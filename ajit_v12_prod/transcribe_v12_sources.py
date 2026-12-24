#!/usr/bin/env python3
"""
V12.0 Law #2: Transcribe-Source-First Pipeline (Sharded for 4-Runner Parallel GitHub Actions).
- Single Kannada word-timestamp pass using large-v3-turbo (fallback: medium) with vad_filter=False, beam_size=5.
- Pre-cleans noisy TV studio audio with light bandpass + afftdn before ASR.
- Reads 16kHz mono PCM WAV via stdlib wave -> numpy float32 (PyAV-free).
- Slices strictly on complete sentence boundaries: first_word_start - 150ms to last_word_end + 250ms.
- Measures EBU R128 integrated loudness (LUFS) per clip.
"""
import argparse
import json
import re
import subprocess
import wave
from pathlib import Path
from typing import Optional

DRIVE_CLIPS = [
    ("clip01_pradeep_unedited.mp4", "1BDcq4aLsGiqM2nglM32mUhL5xbWMlfCx"),
    ("clip02_pradeep_rss_2025.mp4", "1p-vnI3xrN7e6EI0LSDMMDKcnsKvS5QY0"),
    ("clip03_pratap_ganesh.mp4", "1foBrRBf7FVnn2UufKjn-CxN2xLtvvSHR"),
    ("clip04_pratap_savarkar.mp4", "19sRZf08kYilQVFb82-_2hFCCU1NOdM8V"),
    ("clip05_kabzaa_clash.mp4", "1xgxUep6oy7JNRiYeQStCRJ664SvmZSXW"),
    ("clip06_kabzaa_fear.mp4", "1hSMBVuIElZ2SGETsF_5HX6zz9865Bi2w"),
    ("clip07_dharma_sankata.mp4", "1Y1IqUD30e9GbKBE3oMCraw6rtk_8LojD"),
    ("clip08_sharia_shafi.mp4", "1TPbBnBnp93x1YxskxHXLwVQokjsm4h4k"),
    ("clip09_urdu_sdpi.mp4", "1IF5n15Fm2jz5A2tNM0CSiVT7wzZfOte-"),
    ("clip10_urdu_kannada.mp4", "16RH89VH2Mn4Pf4oBpY8w8CUgULSRzQJr"),
    ("clip11_abdul_razak.mp4", "1O2yeG5fjAqaQRP-Np7k2G0uj_EoHnaU-"),
]


def load_wav_float32(wav_path: Path):
    import numpy as np
    with wave.open(str(wav_path), "rb") as wf:
        assert wf.getnchannels() == 1 and wf.getsampwidth() == 2
        frames = wf.readframes(wf.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


def probe_clip(path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration:stream=width,height,r_frame_rate,codec_type,sample_rate,channels",
        "-of", "json", str(path),
    ]
    data = json.loads(subprocess.check_output(cmd).decode())
    dur = float(data["format"]["duration"])
    v = next((s for s in data["streams"] if s.get("codec_type") == "video"), {})
    a = next((s for s in data["streams"] if s.get("codec_type") == "audio"), {})
    return {
        "duration_s": round(dur, 3),
        "width": v.get("width"),
        "height": v.get("height"),
        "fps": v.get("r_frame_rate"),
        "audio_sr": a.get("sample_rate"),
        "audio_ch": a.get("channels"),
    }


def measure_lufs(path: Path) -> Optional[float]:
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
        "-af", "loudnorm=I=-15:TP=-1.5:LRA=11:print_format=json",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
    m = re.search(r'"input_i"\s*:\s*"([^"]+)"', res.stderr)
    if m:
        try:
            return round(float(m.group(1)), 2)
        except ValueError:
            return None
    return None


def download_shard_clips(clips_dir: Path, shard_items: list[tuple[str, str]]) -> None:
    clips_dir.mkdir(parents=True, exist_ok=True)
    for fname, fid in shard_items:
        dst = clips_dir / fname
        if dst.exists() and dst.stat().st_size > 100_000:
            print(f"[SKIP] {fname} already present ({dst.stat().st_size} bytes)")
            continue
        print(f"[GDOWN] Fetching {fname} ({fid})...")
        subprocess.run(["gdown", fid, "-O", str(dst), "-q"], check=True)
        if not dst.exists() or dst.stat().st_size < 100_000:
            raise RuntimeError(f"Failed to download valid clip: {fname}")


def load_whisper_model(model_size: str):
    from faster_whisper import WhisperModel
    for cand in [model_size, "large-v3-turbo", "turbo", "medium"]:
        try:
            print(f"[ASR] Loading faster-whisper model: {cand}")
            return WhisperModel(cand, device="cpu", compute_type="int8", cpu_threads=4), cand
        except Exception as e:
            print(f"[ASR] Model {cand} unavailable ({e}), trying fallback...")
    raise RuntimeError("No faster-whisper model could be loaded")


def run_shard(shard: int, num_shards: int, clips_dir: Path, out_file: Path, model_size: str) -> None:
    shard_items = [item for idx, item in enumerate(DRIVE_CLIPS) if idx % num_shards == shard]
    print(f"=== Shard {shard}/{num_shards}: {[x[0] for x in shard_items]} ===")
    download_shard_clips(clips_dir, shard_items)

    model, used_model = load_whisper_model(model_size)
    results = []

    for fname, fid in shard_items:
        mp4 = clips_dir / fname
        print(f"--- Transcribing {fname} with {used_model} (vad_filter=False, beam_size=5) ---")
        meta = probe_clip(mp4)
        lufs = measure_lufs(mp4)
        wav_path = Path("/tmp") / f"{mp4.stem}_s{shard}.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4),
                "-af", "highpass=f=80,lowpass=f=7500,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5:LRA=11",
                "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_path),
            ],
            check=True,
        )
        audio = load_wav_float32(wav_path)

        segments_kn, info_kn = model.transcribe(
            audio,
            language="kn",
            word_timestamps=True,
            vad_filter=False,
            beam_size=5,
            condition_on_previous_text=False,
            no_speech_threshold=0.75,
        )
        segs_list = []
        for seg in segments_kn:
            text = seg.text.strip()
            if not text:
                continue
            words = [
                {
                    "word": w.word.strip(),
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                    "prob": round(w.probability, 3),
                }
                for w in (seg.words or [])
                if w.word.strip()
            ]
            first_start = words[0]["start"] if words else round(seg.start, 3)
            last_end = words[-1]["end"] if words else round(seg.end, 3)
            pad_start = round(max(0.0, first_start - 0.150), 3)
            pad_end = round(min(meta["duration_s"], last_end + 0.250), 3)
            segs_list.append({
                "id": seg.id,
                "text_kn": text,
                "start": round(seg.start, 3),
                "end": round(seg.end, 3),
                "first_word_start": first_start,
                "last_word_end": last_end,
                "v12_slice_start": pad_start,
                "v12_slice_end": pad_end,
                "v12_slice_dur": round(pad_end - pad_start, 3),
                "words": words,
            })

        wav_path.unlink(missing_ok=True)
        results.append({
            "filename": fname,
            "drive_file_id": fid,
            "asr_model": used_model,
            "meta": meta,
            "measured_lufs": lufs,
            "detected_lang_prob": round(info_kn.language_probability, 3),
            "segments_kn": segs_list,
        })
        print(f"  -> {len(segs_list)} KN segments, dur={meta['duration_s']}s, LUFS={lufs}")

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps({"shard": shard, "model": used_model, "clips": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved shard JSON: {out_file} ({out_file.stat().st_size} bytes)")


def run_merge(shards_dir: Path, out_file: Path) -> None:
    all_clips = []
    models = set()
    for p in sorted(shards_dir.glob("shard_*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        if data.get("model"):
            models.add(data["model"])
        all_clips.extend(data.get("clips", []))
    all_clips.sort(key=lambda c: c["filename"])
    merged = {
        "schema": "v12_whisper_transcripts_v2_turbo",
        "language": "kn",
        "asr_models": sorted(models),
        "sentence_padding_ms": {"pre": 150, "post": 250},
        "total_clips": len(all_clips),
        "clips": all_clips,
    }
    out_file.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Merged {len(all_clips)} clips into {out_file} ({out_file.stat().st_size} bytes)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--num-shards", type=int, default=4)
    ap.add_argument("--clips-dir", type=Path, default=Path("drive_clips"))
    ap.add_argument("--out", type=Path, default=Path("v12_whisper_transcripts.json"))
    ap.add_argument("--model", type=str, default="large-v3-turbo")
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--shards-dir", type=Path, default=Path("shards"))
    args = ap.parse_args()

    if args.merge:
        run_merge(args.shards_dir, args.out)
    else:
        run_shard(args.shard, args.num_shards, args.clips_dir, args.out, args.model)


if __name__ == "__main__":
    main()
