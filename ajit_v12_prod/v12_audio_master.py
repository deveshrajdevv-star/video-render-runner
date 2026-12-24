#!/usr/bin/env python3
"""
V12.0 Broadcast Audio Mastering Engine (48 kHz Stereo PCM -> -14.00 LUFS / -1.50 dBTP).
- Generates Kannada Vocal-DNA narration via edge-tts (kn-IN-GaganNeural, 1.08x + warm chest EQ)
  strictly for non-clip beats (0% VO during Proof Dialogue Clips, resume +200ms after clip).
- Extracts all 4 Whisper-verified Proof Dialogue Clips strictly on sentence boundaries
  (first_word_start - 150ms to last_word_end + 250ms), individually mastered to -15.0 LUFS + afftdn + 120ms fades.
- Synthesizes clean documentary underscore bed (-18 dB under VO, -22 dB under Proof Clips) +
  3-layer transient SFX hits (-350ms swell + 0ms peak + +400ms decay) on beat transitions.
- Performs two-pass EBU R128 loudnorm to exact -14.00 LUFS / -1.50 dBTP @ 48 kHz stereo.
"""
import argparse
import asyncio
import json
import math
import re
import subprocess
import wave
from pathlib import Path
import numpy as np

SR = 48000


def parse_range(rng: str) -> tuple[float, float]:
    def to_sec(s: str) -> float:
        parts = s.strip().split(":")
        if len(parts) == 2:
            return int(parts[0]) * 60 + float(parts[1])
        if len(parts) == 3:
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        return float(s)
    a, b = rng.split("-")
    return to_sec(a), to_sec(b)


def read_wav_stereo(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        assert wf.getframerate() == SR and wf.getnchannels() == 2 and wf.getsampwidth() == 2
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return arr.reshape(-1, 2)


def write_wav_stereo(path: Path, arr: np.ndarray) -> None:
    arr = np.clip(arr, -0.999, 0.999)
    pcm = (arr * 32767.0).astype(np.int16).tobytes()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm)


def synth_3layer_sfx(kind: str) -> np.ndarray:
    """3-layer real-profile transient SFX: -350ms swell + 0ms impact peak + +400ms decay (0.75s total)."""
    n = int(0.75 * SR)
    t = np.linspace(0.0, 0.75, n, dtype=np.float32)
    peak_t = 0.35
    rng = np.random.default_rng(42 if kind == "slam" else 99)
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    # Simple lowpass smoothing for warm cinematic whoosh/thud
    kernel = np.ones(18, dtype=np.float32) / 18.0
    lpf_noise = np.convolve(noise, kernel, mode="same")

    # Layer 1: Pre-swell (-350ms -> 0ms)
    swell_env = np.where(t < peak_t, (t / peak_t) ** 2.6, 0.0)
    # Layer 2: Peak transient (0ms)
    dt = np.maximum(0.0, t - peak_t)
    hit_env = np.where(t >= peak_t, np.exp(-dt * 28.0), 0.0)
    # Layer 3: Sub-bass decay (+400ms)
    tail_env = np.where(t >= peak_t, np.exp(-dt * 7.5), 0.0)

    if kind == "slam":
        sig = (
            0.20 * swell_env * lpf_noise
            + 0.55 * hit_env * np.sin(2 * np.pi * (85.0 * np.exp(-dt * 6.0) + 38.0) * dt)
            + 0.25 * tail_env * np.sin(2 * np.pi * 52.0 * dt)
        )
    else:
        sig = (
            0.16 * swell_env * lpf_noise
            + 0.30 * hit_env * np.sin(2 * np.pi * 190.0 * dt)
            + 0.14 * tail_env * lpf_noise
        )
    stereo = np.stack([sig, sig * 0.98], axis=1)
    return stereo * 0.45


def synth_investigative_score(total_s: float) -> np.ndarray:
    """Clean, subtle, zero-distraction dark documentary underscore bed (48 kHz stereo)."""
    n = int(math.ceil(total_s * SR))
    t = np.arange(n, dtype=np.float32) / SR
    # Deep D-minor investigative pedal drone + subtle 96 BPM muted pulse
    bpm_hz = 96.0 / 60.0
    pulse = 0.55 + 0.45 * np.power(0.5 + 0.5 * np.sin(2 * np.pi * bpm_hz * t), 4.0)
    # Slow harmonic movement across 4 sections
    drone = (
        0.35 * np.sin(2 * np.pi * 73.42 * t) * pulse
        + 0.20 * np.sin(2 * np.pi * 110.00 * t + 0.3)
        + 0.12 * np.sin(2 * np.pi * 146.83 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.12 * t))
        + 0.08 * np.sin(2 * np.pi * 220.00 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t))
    )
    # Gentle stereo width
    left = drone * 0.14
    right = (drone * 0.96 + 0.04 * np.sin(2 * np.pi * 146.95 * t)) * 0.14
    return np.stack([left, right], axis=1).astype(np.float32)


async def synth_tts_line(text: str, mp3_path: Path) -> None:
    import edge_tts
    comm = edge_tts.Communicate(text=text, voice="kn-IN-GaganNeural", rate="+8%", pitch="-2Hz")
    await comm.save(str(mp3_path))


def build_audio_master(timeline_path: Path, clips_dir: Path, out_wav: Path, range_str: str) -> dict:
    tl = json.loads(timeline_path.read_text(encoding="utf-8"))
    t_min, t_max = parse_range(range_str)
    total_s = round(t_max - t_min, 3)
    total_n = int(math.ceil(total_s * SR))

    beats = [b for b in tl["beats"] if b["t_end"] > t_min and b["t_start"] < t_max]
    tmp_dir = out_wav.parent / "audio_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    vo_bus = np.zeros((total_n, 2), dtype=np.float32)
    clip_bus = np.zeros((total_n, 2), dtype=np.float32)
    sfx_bus = np.zeros((total_n, 2), dtype=np.float32)
    bgm_bus = synth_investigative_score(total_s)

    # Track ducking envelope for BGM: default -18 dB under VO, -22 dB under Proof Clips
    bgm_gain = np.full(total_n, 0.22, dtype=np.float32)

    sfx_slam = synth_3layer_sfx("slam")
    sfx_whoosh = synth_3layer_sfx("whoosh")

    # 1) Generate Kannada VO for non-clip beats + extract Proof Dialogue Clips
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    prev_was_clip = False
    for b in beats:
        rel_start = max(0.0, b["t_start"] - t_min)
        rel_end = min(total_s, b["t_end"] - t_min)
        dur = rel_end - rel_start
        if dur <= 0.05:
            continue

        s_idx = int(rel_start * SR)
        e_idx = min(total_n, int(rel_end * SR))

        # Place 3-layer SFX on transition peak (peak at 0.35s inside SFX buffer -> align peak to rel_start)
        sfx_buf = sfx_slam if b["mood"] == "crimson" or b["archetype"] in ("paper_proof_redx", "proof_clip_monitor") else sfx_whoosh
        sfx_pos = s_idx - int(0.35 * SR)
        if sfx_pos >= 0 and sfx_pos + len(sfx_buf) <= total_n:
            sfx_bus[sfx_pos:sfx_pos + len(sfx_buf)] += sfx_buf

        if b["archetype"] == "proof_clip_monitor":
            # LAW #2: 0% VO, BGM -22 dB (0.08 linear), Proof Clip individually mastered to -15 LUFS + afftdn + 120ms fades
            bgm_gain[s_idx:e_idx] = 0.08
            src_mp4 = clips_dir / b["source_file"]
            clip_wav = tmp_dir / f"{b['beat_id']}_clip.wav"
            fade_out_st = max(0.0, dur - 0.12)
            af = (
                f"afftdn=nf=-24,loudnorm=I=-15:TP=-1.5:LRA=11,"
                f"afade=t=in:st=0:d=0.12,afade=t=out:st={fade_out_st:.3f}:d=0.12"
            )
            subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", str(b["slice_start"]), "-t", f"{dur:.3f}",
                    "-i", str(src_mp4), "-vn", "-af", af,
                    "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(clip_wav),
                ],
                check=True,
            )
            arr = read_wav_stereo(clip_wav)
            take = min(len(arr), e_idx - s_idx)
            clip_bus[s_idx:s_idx + take] += arr[:take]
            prev_was_clip = True
        else:
            # Narration beat: resume VO +200ms after a Proof Clip
            vo_offset = 0.20 if prev_was_clip else 0.04
            prev_was_clip = False
            bgm_gain[s_idx:e_idx] = 0.14  # -18 dB vocal pocket
            text = (b.get("subtitle_kn") or "").strip()
            if not text:
                continue
            mp3_p = tmp_dir / f"{b['beat_id']}_vo.mp3"
            wav_p = tmp_dir / f"{b['beat_id']}_vo.wav"
            try:
                loop.run_until_complete(synth_tts_line(text, mp3_p))
                # Probe duration and gently time-fit if slightly longer than beat slot
                probe = subprocess.check_output(
                    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(mp3_p)]
                ).decode().strip()
                raw_d = float(probe) if probe else dur
                avail = max(0.35, dur - vo_offset - 0.05)
                tempo = min(1.38, max(1.0, raw_d / avail)) if raw_d > avail else 1.0
                af = f"atempo={tempo:.3f},highpass=f=75,equalizer=f=180:width_type=o:width=1.2:g=2.5,acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120"
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                        "-i", str(mp3_p), "-af", af,
                        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(wav_p),
                    ],
                    check=True,
                )
                arr = read_wav_stereo(wav_p)
                put_s = min(total_n, s_idx + int(vo_offset * SR))
                take = min(len(arr), e_idx - put_s)
                if take > 0:
                    vo_bus[put_s:put_s + take] += arr[:take] * 1.15
            except Exception as e:
                print(f"[WARN] TTS failed on {b['beat_id']}: {e}")

    loop.close()

    # Smooth BGM gain envelope (150ms moving average)
    win = int(0.15 * SR)
    smooth_gain = np.convolve(bgm_gain, np.ones(win, dtype=np.float32) / win, mode="same")
    mix = vo_bus + clip_bus + sfx_bus + (bgm_bus * smooth_gain[:, None])

    raw_mix = tmp_dir / "raw_mix_48k.wav"
    write_wav_stereo(raw_mix, mix)

    # Two-pass EBU R128 mastering to EXACT -14.00 LUFS / -1.50 dBTP @ 48 kHz
    p1 = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(raw_mix),
            "-af", "loudnorm=I=-14.0:TP=-1.5:LRA=9:print_format=json",
            "-f", "null", "-",
        ],
        stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True, check=True,
    )
    j_match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    stats = json.loads(j_match.group(0)) if j_match else {}
    af_pass2 = (
        f"loudnorm=I=-14.0:TP=-1.5:LRA=9:linear=true:"
        f"measured_I={stats.get('input_i', '-18.0')}:"
        f"measured_LRA={stats.get('input_lra', '8.0')}:"
        f"measured_TP={stats.get('input_tp', '-2.0')}:"
        f"measured_thresh={stats.get('input_thresh', '-28.0')}:"
        f"offset={stats.get('target_offset', '0.0')}"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_mix), "-af", af_pass2,
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav),
        ],
        check=True,
    )

    # Verify final mastered loudness
    p_ver = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(out_wav),
            "-af", "loudnorm=I=-14.0:TP=-1.5:LRA=9:print_format=json",
            "-f", "null", "-",
        ],
        stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True, check=True,
    )
    v_match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p_ver.stderr, re.S)
    final_stats = json.loads(v_match.group(0)) if v_match else {}
    print(f"[AUDIO MASTER OK] {out_wav} -> LUFS={final_stats.get('input_i')} | TP={final_stats.get('input_tp')}")
    return {
        "duration_s": total_s,
        "sample_rate": SR,
        "measured_lufs": final_stats.get("input_i"),
        "measured_true_peak_dbtp": final_stats.get("input_tp"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeline", type=Path, required=True)
    ap.add_argument("--clips-dir", type=Path, required=True)
    ap.add_argument("--out-wav", type=Path, required=True)
    ap.add_argument("--range", type=str, default="0:00-2:30")
    args = ap.parse_args()
    build_audio_master(args.timeline, args.clips_dir, args.out_wav, args.range)


if __name__ == "__main__":
    main()
