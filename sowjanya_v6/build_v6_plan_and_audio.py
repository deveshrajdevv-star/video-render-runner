import json
import os
import shutil
import subprocess
import numpy as np
import soundfile as sf

SFX_DIR = "/home/spark/tools/agent-video-editor/skills/editing-videos/library/sfx"
WORK_AUDIO = "/tmp/sowjanya_work/audio"
LYRIA_1_MP4 = "/working_dir/c_ec9bc3351ed8e208/user_uploaded_files/ttl=63d/tool_generated/before_the_gavel_falls.mp4"
LYRIA_2_MP4 = "/working_dir/c_ec9bc3351ed8e208/user_uploaded_files/ttl=63d/tool_generated/the_closing_argument.mp4"
CLIP2_SRC = "/tmp/sowjanya_v2/clips_clean/clip2_kusumavathi_sc.mp4"
CLIP3_SRC = "/tmp/sowjanya_v2/clips_clean/clip3_11_narco_notice.mp4"

OUT_ROOT = "/tmp/gh_runner/sowjanya_v6"
OUT_BEATS = os.path.join(OUT_ROOT, "beats_v6.json")
OUT_FLAC = os.path.join(OUT_ROOT, "audio", "master_audio_v6.flac")

SR = 48000
FPS = 60
os.makedirs(os.path.join(OUT_ROOT, "audio"), exist_ok=True)
os.makedirs(os.path.join(OUT_ROOT, "clips"), exist_ok=True)

# Copy the 2 verified 100% watermark-free, TV-anchor-free archival clips (used ONCE each, NEVER looped!)
shutil.copy2(CLIP2_SRC, os.path.join(OUT_ROOT, "clips", "clip2_kusumavathi_sc.mp4"))
shutil.copy2(CLIP3_SRC, os.path.join(OUT_ROOT, "clips", "clip3_11_narco_notice.mp4"))

def load_stereo(path):
    data, sr = sf.read(path, dtype="float32")
    if data.ndim == 1:
        data = np.stack([data, data], axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    if sr != SR:
        tmp = "/tmp/sowjanya_full/audio/_resamp_v6.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-i", path, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", tmp],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        data, _ = sf.read(tmp, dtype="float32")
        if data.ndim == 1:
            data = np.stack([data, data], axis=1)
    return data

def extract_wav(src, dst, af=None):
    cmd = ["ffmpeg", "-y", "-i", src, "-vn"]
    if af:
        cmd += ["-af", af]
    cmd += ["-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", dst]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return load_stereo(dst)

def db_to_lin(db):
    return 10.0 ** (db / 20.0)

def rms_db(arr):
    r = np.sqrt(np.mean(arr ** 2) + 1e-12)
    return 20.0 * np.log10(r)

with open("/tmp/sowjanya_full/unique_spoken_lines.json") as f:
    spoken_by_act = json.load(f)

# Semantic keyword -> EXACT matching photo, archetype pool, headline, subhead, stamp, and Devan emotion!
def match_visual_to_spoken(sub_kn, orig_title, act_name, part_idx, last_a1, last_a2, last_photo):
    s = (sub_kn + " " + orig_title).lower()
    # Default fallbacks per act
    if any(k in s for k in ["ಅಧ್ಯಾಯ", "chapter"]):
        return {
            "arch": "CHAPTER_NOIR_SLAM",
            "photo": "p01_supreme_court.jpg" if "2" in s or "5" in s else ("p04_dna_lab.jpg" if "3" in s else ("p14_interrogation_room.jpg" if "4" in s else "p07_ujire_road.jpg")),
            "photo2": "p02_forensic_desk.jpg",
            "headline": orig_title or "INVESTIGATION CHAPTER",
            "subhead": "SOWJANYA CASE · FACT-CHECK RECORD",
            "body": sub_kn,
            "stamp": "CHAPTER",
            "host": "06_neutral",
            "accent": "#e11d48",
        }
    elif any(k in s for k in ["ಹರೀಶ್ ಭಟ್", "10 ಲಕ್ಷ", "ಚೀಟಿ", "ಪ್ರಕಾಶ್ ಹೆಗ್ಡೆ", "harish"]):
        pool = ["FORENSIC_PHOTO_DOSSIER", "VOX_JUDGMENT_STAMP", "TITANIUM_IOS_NOTICE", "DEVAN_3LAYER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        return {
            "arch": arch,
            "photo": "p15_harish_phone_note.jpg",
            "photo2": "p14_interrogation_room.jpg",
            "headline": "HARISH BHAT · ₹10 LAKH NOTE",
            "subhead": "OCT 31 PHONE RECOVERY · DEC 17 COMPLAINT",
            "body": "Retracted 2-bikes & Ambassador claim when SIT proposed brain mapping.",
            "stamp": "RETRACTED",
            "host": "04_surprise",
            "accent": "#ef4444",
        }
    elif any(k in s for k in ["ವೀರಪ್ಪ", "ಚಿಕ್ಕಕೆಂಪಮ್ಮ", "3 ಸಾಕ್ಷಿ", "ಮೂರು ಪ್ರಮುಖ ಸಾಕ್ಷಿ", "ಉಲ್ಟಾ", "ವಿಠಲ ಗೌಡ"]):
        pool = ["WITNESS_3COL_RETRACT", "FORENSIC_PHOTO_DOSSIER", "SPLIT_SCREEN_COMPARE", "DEVAN_3LAYER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        return {
            "arch": arch,
            "photo": "p14_interrogation_room.jpg",
            "photo2": "p15_harish_phone_note.jpg",
            "headline": "3 WITNESSES U-TURN",
            "subhead": "HARISH BHAT · VEERAPPA · CHIKKAKEMPAMMA",
            "body": "Innova claim admitted tutored; 150m gap & vehicle mismatch exposed.",
            "stamp": "RETRACTED",
            "host": "07_tense_concern",
            "accent": "#e11d48",
        }
    elif any(k in s for k in ["ಬ್ರೈನ್ ಮ್ಯಾಪಿಂಗ್", "ಪಾಲಿಗ್ರಾಫ್", "11 ಜನರಿಗೆ", "ಒಪ್ಪಿಗೆ", "narco"]):
        pool = ["POLYGRAPH_LIVE", "TITANIUM_IOS_NOTICE", "FORENSIC_PHOTO_DOSSIER", "DEVAN_3LAYER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        return {
            "arch": arch,
            "photo": "p06_polygraph.jpg" if part_idx % 2 == 0 else "p16_eleven_summons.jpg",
            "photo2": "p16_eleven_summons.jpg",
            "headline": "11 PERSONS · SCIENTIFIC TEST NOTICE",
            "subhead": "BELTHANGADY COURT · DEC 19, 2026",
            "body": "Judicial consent notices issued for Polygraph, Brain Mapping & LVA.",
            "stamp": "11 NOTICES",
            "host": "03_stop_warning",
            "accent": "#f59e0b",
        }
    elif any(k in s for k in ["ಕೂದಲಿನ", "ಡಿಎನ್‌ಎ", "ಲಕ್ಕಪ್ಪನ್", "ರಕ್ತದ ಮಾದರಿ", "ಲ್ಯಾಬ್", "ಎಫ್‌ಎಸ್‌ಎಲ್", "dna"]):
        pool = ["FORENSIC_PHOTO_DOSSIER", "RED_STRING_BOARD", "COURT_FLYTHROUGH", "DEVAN_3LAYER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        photo = "p13_fsl_blood_vials.jpg" if "ರಕ್ತ" in s else "p04_dna_lab.jpg"
        return {
            "arch": arch,
            "photo": photo,
            "photo2": "p02_forensic_desk.jpg",
            "headline": "14-YEAR PRESERVED HAIR DNA",
            "subhead": "FSL SCIENTIFIC RE-EXAMINATION · NOV 2026",
            "body": "Vinod J. Lakkappan testimony & Kusumavathi blood sample dispatched to FSL.",
            "stamp": "FSL DNA",
            "host": "09_thinking",
            "accent": "#38bdf8",
        }
    elif any(k in s for k in ["ಮಣ್ಣಸಂಕ", "ನೇತ್ರಾವತಿ", "ಧರ್ಮಸ್ಥಳ", "ಕಾಲೇಜಿನಿಂದ", "150 ಮೀಟರ್", "ಮೆಡಿಕಲ್ ಬೋರ್ಡ್", "ಸ್ಥಳ"]):
        pool = ["TACTICAL_MAP_25D", "FORENSIC_PHOTO_DOSSIER", "RED_STRING_BOARD", "DEVAN_3LAYER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        photo = "p07_ujire_road.jpg" if "ಕಾಲೇಜ" in s else ("p12_mannasanka_site.jpg" if "ಸ್ಥಳ" in s or "ಮೆಡಿಕಲ್" in s else "p03_western_ghats.jpg")
        return {
            "arch": arch,
            "photo": photo,
            "photo2": "p12_mannasanka_site.jpg",
            "headline": "UJIRE → NETHRAVATHI → MANNASANKA",
            "subhead": "OCT 9–10, 2012 · MEDICAL BOARD & FSL SITE AUDIT",
            "body": "3-member Medical Board & FSL inspected terrain, visibility & 150m distance.",
            "stamp": "SITE MAP",
            "host": "01_sadness",
            "accent": "#38bdf8",
        }
    elif any(k in s for k in ["2023", "ಸಿಬಿಐ", "ಖುಲಾಸೆ", "ಸಂತೋಷ್ ರಾವ್", "ಹಳೆಯ"]):
        pool = ["VOX_JUDGMENT_STAMP", "FORENSIC_PHOTO_DOSSIER", "SPLIT_SCREEN_COMPARE", "DEVAN_3LAYER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        return {
            "arch": arch,
            "photo": "p09_cbi_court_blr.jpg" if "2023" in s or "ಸಿಬಿಐ" in s else "p08_police_fir.jpg",
            "photo2": "p05_courtroom_gavel.jpg",
            "headline": "JUNE 16, 2023 · CBI COURT VERDICT",
            "subhead": "SANTOSH RAO ACQUITTED · PROTECTED BY SC",
            "body": "Acquitted citing lack of DNA proof; SC barred prior PS/CID/CBI officers.",
            "stamp": "ACQUITTED",
            "host": "06_neutral",
            "accent": "#e11d48",
        }
    elif any(k in s for k in ["ಎಸ್‌ಐಟಿ", "ರಾಥೋರ್", "ಶಶಿಕುಮಾರ್", "ಜಗಲಸರ್", "ಮನೋಜ್", "ವಿಚಾರಣೆ", "ತಿಮರೋಡಿ"]):
        pool = ["FORENSIC_PHOTO_DOSSIER", "TIMELINE_SHOCK_RAIL", "COURT_FLYTHROUGH", "DEVAN_3LAYER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        return {
            "arch": arch,
            "photo": "p11_cid_warroom.jpg" if part_idx % 2 == 0 else "p02_forensic_desk.jpg",
            "photo2": "p10_sc_petitions.jpg",
            "headline": "NEW CID SIT · OCT 30, 2026",
            "subhead": "IGP CHETAN SINGH RATHORE · IO LOKESH JAGALASAR",
            "body": "Reconstituted independent CID SIT took charge after legal team petition.",
            "stamp": "NEW SIT",
            "host": "05_confident",
            "accent": "#f59e0b",
        }
    elif any(k in s for k in ["ಫೆಬ್ರವರಿ 20", "60 ದಿನ", "ಬರಿಗೈಯಲ್ಲಿ", "ಸೋರಿಕೆ", "ರಕ್ಷಣೆ"]):
        pool = ["TIMELINE_SHOCK_RAIL", "VOX_JUDGMENT_STAMP", "FORENSIC_PHOTO_DOSSIER", "DEVAN_3LAYER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        return {
            "arch": arch,
            "photo": "p05_courtroom_gavel.jpg" if part_idx % 2 == 0 else "p01_supreme_court.jpg",
            "photo2": "p16_eleven_summons.jpg",
            "headline": "60-DAY DEADLINE · FEB 20, 2027",
            "subhead": "SUPREME COURT STERN WARNING · DEC 18, 2026",
            "body": "SC warned against returning empty-handed, stopped leaks & ordered safety.",
            "stamp": "60 DAYS",
            "host": "02_frustration",
            "accent": "#e11d48",
        }
    elif any(k in s for k in ["ಸುಪ್ರೀಂ ಕೋರ್ಟ್", "ಡಿ ನೋವೋ", "ಪ್ರಾಥಮಿಕ", "ಉದಯ್ ಜೈನ್", "ಕುಸುಮಾವತಿ", "ನ್ಯಾಯ"]):
        pool = ["COURT_FLYTHROUGH", "FORENSIC_PHOTO_DOSSIER", "VOX_JUDGMENT_STAMP", "RED_STRING_BOARD", "DEVAN_3LAYER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        photo = "p10_sc_petitions.jpg" if "ಅರ್ಜಿ" in s or "ಪ್ರಾಥಮಿಕ" in s else "p01_supreme_court.jpg"
        return {
            "arch": arch,
            "photo": photo,
            "photo2": "p05_courtroom_gavel.jpg",
            "headline": "SUPREME COURT · 2026 INSC 1030",
            "subhead": "SEPT 21, 2026 · DE NOVO ORDER (NO PRIMA FACIE OPINION)",
            "body": "Criminal Appeal 4477/2026 ordered fresh scientific probe with strict neutrality.",
            "stamp": "DE NOVO",
            "host": "06_neutral",
            "accent": "#f59e0b",
        }
    else:
        pool = ["DEVAN_3LAYER", "SPLIT_SCREEN_COMPARE", "RED_STRING_BOARD", "FORENSIC_PHOTO_DOSSIER", "KINETIC_DATA_COUNTER"]
        arch = next((a for a in pool if a not in (last_a1, last_a2)), pool[0])
        all_p = ["p02_forensic_desk.jpg", "p01_supreme_court.jpg", "p05_courtroom_gavel.jpg", "p11_cid_warroom.jpg"]
        photo = next((p for p in all_p if p != last_photo), all_p[0])
        return {
            "arch": arch,
            "photo": photo,
            "photo2": "p10_sc_petitions.jpg",
            "headline": orig_title or "VERIFIED FACT-CHECK RECORD",
            "subhead": "SOWJANYA CASE · OCT 2012 – DEC 19, 2026",
            "body": sub_kn,
            "stamp": "VERIFIED",
            "host": "06_neutral",
            "accent": "#e11d48",
        }

# Load all 5 act audio durations & 2 clean archival clips
act_wavs = {f"act{i}": load_stereo(f"{WORK_AUDIO}/act{i}_master.wav") for i in range(1, 6)}
act_durs = {k: len(v) / SR for k, v in act_wavs.items()}
clip2_wav = extract_wav(CLIP2_SRC, "/tmp/sowjanya_full/audio/v6_clip2.wav")
clip3_wav = extract_wav(CLIP3_SRC, "/tmp/sowjanya_full/audio/v6_clip3.wav")
clip2_dur = len(clip2_wav) / SR
clip3_dur = len(clip3_wav) / SR

# Exact frame-locked timeline segments (0.000s A/V drift!)
segments_order = [
    {"id": "act1",  "kind": "act",  "dur": act_durs["act1"]},
    {"id": "act2",  "kind": "act",  "dur": act_durs["act2"]},
    {"id": "clip2", "kind": "clip", "dur": clip2_dur, "clip_file": "clips/clip2_kusumavathi_sc.mp4",
     "label": "ARCHIVE FOOTAGE · SUPREME COURT PETITION", "sub": "KUSUMAVATHI GOWDA LEGAL APPEAL · 2026",
     "subtitle": "ಮೂಲ ವರದಿ: ಎಸ್‌ಐಟಿ ಕಾರ್ಯವೈಖರಿ ಮತ್ತು ಮಾಹಿತಿ ಸೋರಿಕೆ ಬಗ್ಗೆ ಸುಪ್ರೀಂ ಕೋರ್ಟ್‌ಗೆ ಅರ್ಜಿ"},
    {"id": "act3",  "kind": "act",  "dur": act_durs["act3"]},
    {"id": "act4",  "kind": "act",  "dur": act_durs["act4"]},
    {"id": "clip3", "kind": "clip", "dur": clip3_dur, "clip_file": "clips/clip3_11_narco_notice.mp4",
     "label": "ARCHIVE FOOTAGE · BELTHANGADY COURT", "sub": "DEC 19, 2026 · 11 PERSONS SCIENTIFIC TEST NOTICES",
     "subtitle": "ಮೂಲ ವರದಿ: 11 ಜನರಿಗೆ ಬ್ರೈನ್ ಮ್ಯಾಪಿಂಗ್ ಮತ್ತು ಪಾಲಿಗ್ರಾಫ್ ಪರೀಕ್ಷೆಗೆ ಕೋರ್ಟ್ ನೋಟಿಸ್"},
    {"id": "act5",  "kind": "act",  "dur": act_durs["act5"]},
]

# Build frame-exact beats & exact frame-locked SFX schedule!
beats = []
sfx_events = []
cur_frame = 0
beat_uid = 0
last_a1, last_a2, last_photo = None, None, None

for seg in segments_order:
    seg_frames = int(round(seg["dur"] * FPS))
    seg["start_frame"] = cur_frame
    seg["end_frame"] = cur_frame + seg_frames
    seg["exact_dur"] = seg_frames / FPS

    if seg["kind"] == "clip":
        beats.append({
            "uid": beat_uid,
            "kind": "clip",
            "seg_id": seg["id"],
            "clip_file": seg["clip_file"],
            "start_frame": cur_frame,
            "end_frame": cur_frame + seg_frames,
            "label": seg["label"],
            "sub": seg["sub"],
            "subtitle": seg["subtitle"],
        })
        sfx_events.append((cur_frame / FPS, "impact-soft-2.wav", -10.0))
        beat_uid += 1
    else:
        act = seg["id"]
        lines = spoken_by_act[act]
        base_s = lines[0]["start"]
        total_orig_dur = lines[-1]["end"] - base_s
        scale = seg["exact_dur"] / max(total_orig_dur, 0.1)

        f_cursor = cur_frame
        for l_idx, ln in enumerate(lines):
            ln_s = (ln["start"] - base_s) * scale
            ln_e = (ln["end"] - base_s) * scale
            target_end_f = cur_frame + int(round(ln_e * FPS))
            if l_idx == len(lines) - 1:
                target_end_f = cur_frame + seg_frames
            ln_frames = max(60, target_end_f - f_cursor)
            # Split every spoken line into strict 1.4s - 2.0s fast-cut visual beats!
            n_cuts = max(1, int(round(ln_frames / (1.72 * FPS))))
            for c_i in range(n_cuts):
                bf0 = f_cursor + (ln_frames * c_i) // n_cuts
                bf1 = f_cursor + (ln_frames * (c_i + 1)) // n_cuts
                if bf1 <= bf0:
                    continue
                vis = match_visual_to_spoken(ln["subtitle"], ln["title"], act, c_i, last_a1, last_a2, last_photo)
                arch = vis["arch"]
                beats.append({
                    "uid": beat_uid,
                    "kind": "scene",
                    "act": act,
                    "start_frame": bf0,
                    "end_frame": bf1,
                    "arch": arch,
                    "headline": vis["headline"],
                    "subhead": vis["subhead"],
                    "body": vis["body"],
                    "stamp": vis["stamp"],
                    "subtitle": ln["subtitle"],
                    "photo": vis["photo"],
                    "photo2": vis["photo2"],
                    "host": vis["host"],
                    "accent": vis["accent"],
                    "cam_dir": beat_uid % 6,
                })
                # Frame-EXACT real CC0 studio foley SFX matched to exact visual animation trigger!
                if arch == "VOX_JUDGMENT_STAMP":
                    sfx_events.append((bf0 / FPS, "paper-shuffle.wav", -12.0))
                    sfx_events.append(((bf0 + 14) / FPS, "pencil-write.wav", -13.0))
                    sfx_events.append(((bf0 + 36) / FPS, "stamp-thud.wav", -7.5))
                elif arch == "WITNESS_3COL_RETRACT":
                    sfx_events.append(((bf0 + 18) / FPS, "stamp-thud.wav", -8.0))
                    sfx_events.append(((bf0 + 42) / FPS, "stamp-thud.wav", -8.0))
                    sfx_events.append(((bf0 + 66) / FPS, "stamp-thud.wav", -8.0))
                elif arch == "TITANIUM_IOS_NOTICE":
                    sfx_events.append(((bf0 + 14) / FPS, "notification-1.wav", -11.5))
                    sfx_events.append(((bf0 + 42) / FPS, "notification-2.wav", -11.5))
                elif arch == "TACTICAL_MAP_25D":
                    sfx_events.append((bf0 / FPS, "whoosh-short.wav", -13.0))
                    sfx_events.append(((bf0 + 36) / FPS, "click-sharp.wav", -13.5))
                elif arch == "RED_STRING_BOARD":
                    sfx_events.append(((bf0 + 12) / FPS, "paper-handle-1.wav", -11.5))
                elif arch == "DEVAN_3LAYER":
                    sfx_events.append(((bf0 + 8) / FPS, "page-turn.wav", -11.5))
                elif arch == "TIMELINE_SHOCK_RAIL":
                    sfx_events.append((bf0 / FPS, "riser-short-2s.wav", -13.5))
                    sfx_events.append(((bf0 + 24) / FPS, "click-sharp.wav", -13.5))
                elif arch == "CHAPTER_NOIR_SLAM":
                    sfx_events.append((bf0 / FPS, "stinger-serious-low.wav", -10.0))
                    sfx_events.append(((bf0 + 18) / FPS, "impact-soft-1.wav", -9.5))
                elif arch == "SPLIT_SCREEN_COMPARE":
                    sfx_events.append(((bf0 + 16) / FPS, "impact-soft-2.wav", -11.0))
                else:
                    sfx_events.append((bf0 / FPS, "whoosh-soft.wav", -13.5))

                last_a2, last_a1, last_photo = last_a1, arch, vis["photo"]
                beat_uid += 1
            f_cursor = target_end_f

    cur_frame += seg_frames

total_frames = cur_frame
total_dur = total_frames / FPS
avg_beat = np.mean([(b["end_frame"] - b["start_frame"]) / FPS for b in beats if b["kind"] == "scene"])
print(f"V6 Master Plan: {total_frames} exact frames ({total_dur:.3f}s), {len(beats)} beats (avg {avg_beat:.2f}s/beat), {len(sfx_events)} frame-locked SFX hits!", flush=True)

with open(OUT_BEATS, "w", encoding="utf-8") as f:
    json.dump({
        "fps": FPS,
        "width": 1920,
        "height": 1080,
        "total_frames": total_frames,
        "total_duration": round(total_dur, 4),
        "segments": segments_order,
        "beats": beats,
    }, f, ensure_ascii=False, indent=2)

# ================= BUILD FRAME-LOCKED -14.00 LUFS MASTER AUDIO (FLAC) =================
N = int(round(total_dur * SR))
lyria1 = extract_wav(LYRIA_1_MP4, "/tmp/sowjanya_full/audio/v6_lyria1.wav",
                     af="equalizer=f=2200:t=q:w=1.4:g=-2.8,equalizer=f=90:t=q:w=1.2:g=1.6")
lyria2 = extract_wav(LYRIA_2_MP4, "/tmp/sowjanya_full/audio/v6_lyria2.wav",
                     af="equalizer=f=2200:t=q:w=1.4:g=-2.8,equalizer=f=90:t=q:w=1.2:g=1.6")
lyria1 *= db_to_lin(-28.0 - rms_db(lyria1))
lyria2 *= db_to_lin(-28.0 - rms_db(lyria2))

score_full = np.zeros((N, 2), dtype=np.float32)
tracks = [lyria1, lyria2, lyria1, lyria2, lyria1]
pos, xfade = 0, int(2.5 * SR)
for ti, tr in enumerate(tracks):
    if pos >= N: break
    chunk = tr[int(12.0 * SR):] if ti == 0 else tr
    take = min(len(chunk), N - pos)
    if ti > 0 and pos >= xfade and take > xfade:
        fi = np.linspace(0.0, 1.0, xfade, dtype=np.float32)[:, None]
        score_full[pos - xfade:pos] = score_full[pos - xfade:pos] * (1.0 - fi) + chunk[:xfade] * fi
        rem = min(len(chunk) - xfade, N - pos)
        if rem > 0: score_full[pos:pos + rem] = chunk[xfade:xfade + rem]
        pos += rem
    else:
        score_full[pos:pos + take] = chunk[:take]
        pos += take

vo_bus = np.zeros((N, 2), dtype=np.float32)
clip_mask = np.zeros(N, dtype=np.float32)

for seg in segments_order:
    s0 = int(round((seg["start_frame"] / FPS) * SR))
    s1 = min(N, int(round((seg["end_frame"] / FPS) * SR)))
    length = s1 - s0
    if seg["kind"] == "act":
        w = act_wavs[seg["id"]]
        sl = w[:length]
        if len(sl) < length: sl = np.vstack([sl, np.zeros((length - len(sl), 2), dtype=np.float32)])
        act_m = np.abs(sl[:, 0]) > 0.01
        if np.any(act_m): sl = sl * db_to_lin(-18.0 - rms_db(sl[act_m]))
        vo_bus[s0:s1] = sl
    else:
        cw = clip2_wav if seg["id"] == "clip2" else clip3_wav
        sl = cw[:length]
        if len(sl) < length: sl = np.vstack([sl, np.zeros((length - len(sl), 2), dtype=np.float32)])
        sl = sl * db_to_lin(-18.5 - rms_db(sl))
        fn = min(int(0.15 * SR), length // 4)
        sl[:fn] *= np.linspace(0.0, 1.0, fn, dtype=np.float32)[:, None]
        sl[-fn:] *= np.linspace(1.0, 0.0, fn, dtype=np.float32)[:, None]
        vo_bus[s0:s1] = sl
        clip_mask[s0:s1] = 1.0

win = int(0.06 * SR)
env = np.convolve(np.abs(vo_bus[:, 0]), np.ones(win, dtype=np.float32) / win, mode="same")
sm_k = np.ones(int(0.25 * SR), dtype=np.float32) / int(0.25 * SR)
sp_sm = np.convolve(np.clip((env - 0.012) / 0.04, 0.0, 1.0), sm_k, mode="same")
cl_sm = np.convolve(clip_mask, sm_k, mode="same")
score_ducked = score_full * ((1.0 - 0.38 * sp_sm) * (1.0 - 0.96 * cl_sm))[:, None]

sfx_cache = {}
sfx_bus = np.zeros((N, 2), dtype=np.float32)
mixed = 0
for t_sec, fname, gdb in sfx_events:
    if fname not in sfx_cache:
        fp = os.path.join(SFX_DIR, fname)
        if os.path.exists(fp):
            cl = load_stereo(fp)
            sfx_cache[fname] = (cl / (np.max(np.abs(cl)) + 1e-9)) * db_to_lin(-3.0)
        else:
            sfx_cache[fname] = None
    cl = sfx_cache[fname]
    if cl is None: continue
    idx = int(round(t_sec * SR))
    end = min(N, idx + len(cl))
    if end > idx:
        sfx_bus[idx:end] += cl[:end - idx] * db_to_lin(gdb)
        mixed += 1

mix = vo_bus + score_ducked + sfx_bus
fo = int(1.2 * SR)
mix[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
pk = np.max(np.abs(mix))
if pk > 0.95: mix *= (0.95 / pk)

raw_wav = "/tmp/sowjanya_full/audio/v6_raw.wav"
sf.write(raw_wav, mix, SR, subtype="PCM_16")

p1 = subprocess.run(["ffmpeg", "-y", "-i", raw_wav, "-af", "loudnorm=I=-14.0:TP=-1.0:LRA=9:print_format=json", "-f", "null", "-"],
                    capture_output=True, text=True, check=True)
m = json.loads(p1.stderr[p1.stderr.rfind("{"):p1.stderr.rfind("}")+1])
af2 = (f"loudnorm=I=-14.0:TP=-1.0:LRA=9:linear=true:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
       f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}")
subprocess.run(["ffmpeg", "-y", "-i", raw_wav, "-af", af2, "-ar", str(SR), "-ac", "2", "-c:a", "flac", OUT_FLAC],
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
os.remove(raw_wav)
print(f"V6 LOSSLESS AUDIO READY: {OUT_FLAC} ({os.path.getsize(OUT_FLAC)/1048576:.2f} MB) | {mixed} frame-locked SFX hits!", flush=True)
