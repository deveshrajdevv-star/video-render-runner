#!/usr/bin/env python3
"""
V12.0 Build-Breaker Verification Suite.
Fails with non-zero exit code if ANY V12.0 First-Pass-Perfect law is violated:
- duplicates == 0
- static_beats == 0
- abstract_filler == 0
- unverified_dialogue_clips == 0
- raw_floats == 0
- adjacent_same_archetype == 0
- banned_tokens == 0
"""
import json
import re
import sys
from pathlib import Path

BANNED_ARCHETYPES = {"sine_wave", "glowing_wave", "lens_flare", "glare_bg", "empty_dark_text", "static_zoom", "meme_cut"}
BANNED_TEXT_PATTERNS = [
    r"\bveo\b", r"\bwan\s*2\.2\b", r"name\s*is\s*devan", r"devan\s*official",
    r"\d+\.\d{4,}",  # raw float like 153.68000000
]


def validate(timeline_path: Path, manifest_path: Path) -> dict:
    tl = json.loads(timeline_path.read_text(encoding="utf-8"))
    mf = json.loads(manifest_path.read_text(encoding="utf-8"))
    verified_ids = {c["clip_id"] for c in mf["clips"] if c.get("verified_whisper")}

    errors = []
    seen_assets = set()
    seen_beat_ids = set()
    duplicates = 0
    static_beats = 0
    abstract_filler = 0
    unverified_clips = 0
    raw_floats = 0
    adjacent_same = 0
    banned_tokens = 0

    prev_arch = None
    total_dur = 0.0
    for idx, b in enumerate(tl["beats"]):
        bid = b["beat_id"]
        if bid in seen_beat_ids:
            duplicates += 1
            errors.append(f"Duplicate beat_id: {bid}")
        seen_beat_ids.add(bid)

        dur = round(b["t_end"] - b["t_start"], 3)
        if dur <= 0:
            errors.append(f"Non-positive duration on {bid}: {dur}")
        total_dur = max(total_dur, b["t_end"])

        # Asset uniqueness (except host emotion PNGs which are recurring presenter anchor)
        asset_key = b.get("unique_asset_key")
        if asset_key:
            if asset_key in seen_assets:
                duplicates += 1
                errors.append(f"Duplicate unique_asset_key '{asset_key}' on {bid}")
            seen_assets.add(asset_key)

        arch = b["archetype"]
        if arch in BANNED_ARCHETYPES:
            abstract_filler += 1
            errors.append(f"Banned abstract filler archetype '{arch}' on {bid}")

        if arch == prev_arch and arch != "proof_clip_monitor":
            adjacent_same += 1
            errors.append(f"Adjacent identical archetype '{arch}' on {bid}")
        prev_arch = arch

        if not b.get("motion_spec") or b.get("motion_spec") == "static":
            static_beats += 1
            errors.append(f"Static beat detected on {bid}")

        if arch == "proof_clip_monitor":
            cid = b.get("clip_id")
            if cid not in verified_ids:
                unverified_clips += 1
                errors.append(f"Unverified dialogue clip '{cid}' on {bid}")

        # Check all visible text for banned tokens / raw floats
        text_blob = " ".join(str(b.get(k, "")) for k in ["headline_kn", "subtitle_kn", "narration_kn", "badge", "equation"])
        for pat in BANNED_TEXT_PATTERNS:
            if re.search(pat, text_blob, flags=re.IGNORECASE):
                if pat.startswith(r"\d"):
                    raw_floats += 1
                else:
                    banned_tokens += 1
                errors.append(f"Banned pattern '{pat}' matched on {bid}: {text_blob[:80]}")

    report = {
        "total_beats": len(tl["beats"]),
        "total_duration_s": round(total_dur, 3),
        "duplicates": duplicates,
        "static_beats": static_beats,
        "abstract_filler": abstract_filler,
        "unverified_dialogue_clips": unverified_clips,
        "raw_floats": raw_floats,
        "adjacent_same_archetype": adjacent_same,
        "banned_tokens": banned_tokens,
        "passed": len(errors) == 0,
        "errors": errors,
    }
    return report


if __name__ == "__main__":
    root = Path(__file__).parent
    rep = validate(root / "timeline_v12_master.json", root / "clip_dialogue_manifest.json")
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    if not rep["passed"]:
        sys.exit(1)
