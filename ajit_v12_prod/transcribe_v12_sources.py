#!/usr/bin/env python3
"""
V12.0 Law #2: Transcribe-Source-First Pipeline for Ajit Hanamakkanavar Documentary.
Runs faster-whisper (word_timestamps=True, language='kn') on EVERY original Drive clip
in Ajit_Doc_Media/clips_ready/debates/ BEFORE any cutting or narrator lead-in writing.
Outputs structured sentence-boundary candidates (first_word_start - 0.150s to last_word_end + 0.250s),
ffprobe stream metadata, and measured EBU R128 integrated loudness (LUFS).
"""
import json
import os
import re
import subprocess
from pathlib import Path
from faster_whisper import WhisperModel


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


def measure_lufs(path: Path) -> float | None:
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


def main():
    clips_dir = Path("drive_clips")
    out_path = Path("v12_whisper_transcripts.json")
    mp4s = sorted(clips_dir.glob("*.mp4"))
    print(f"Found {len(mp4s)} Drive clips to transcribe.")

    model = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=4)
    results = []

    for mp4 in mp4s:
        print(f"=== Transcribing {mp4.name} ===")
        meta = probe_clip(mp4)
        lufs = measure_lufs(mp4)
        wav_path = Path("/tmp") / f"{mp4.stem}.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mp4),
             "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav_path)],
            check=True,
        )

        # Transcribe in Kannada (preserving exact spoken words + word timestamps)
        segments_kn, info_kn = model.transcribe(
            str(wav_path),
            language="kn",
            word_timestamps=True,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 350},
        )
        segs_list = []
        for seg in segments_kn:
            words = [
                {
                    "word": w.word.strip(),
                    "start": round(w.start, 3),
                    "end": round(w.end, 3),
                    "prob": round(w.probability, 3),
                }
                for w in (seg.words or [])
            ]
            first_start = words[0]["start"] if words else round(seg.start, 3)
            last_end = words[-1]["end"] if words else round(seg.end, 3)
            pad_start = round(max(0.0, first_start - 0.150), 3)
            pad_end = round(min(meta["duration_s"], last_end + 0.250), 3)
            segs_list.append({
                "id": seg.id,
                "text_kn": seg.text.strip(),
                "start": round(seg.start, 3),
                "end": round(seg.end, 3),
                "first_word_start": first_start,
                "last_word_end": last_end,
                "v12_slice_start": pad_start,
                "v12_slice_end": pad_end,
                "v12_slice_dur": round(pad_end - pad_start, 3),
                "words": words,
            })

        # Also get English translation for easy cross-check
        segments_en, _ = model.transcribe(
            str(wav_path),
            task="translate",
            language="kn",
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 350},
        )
        en_list = [
            {"start": round(s.start, 2), "end": round(s.end, 2), "text_en": s.text.strip()}
            for s in segments_en
        ]

        results.append({
            "filename": mp4.name,
            "meta": meta,
            "measured_lufs": lufs,
            "detected_lang_prob": round(info_kn.language_probability, 3),
            "segments_kn": segs_list,
            "translation_en": en_list,
        })
        wav_path.unlink(missing_ok=True)
        print(f"  -> {len(segs_list)} KN segments, LUFS={lufs}")

    out_path.write_text(json.dumps({"clips": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
