"""Non-destructive quality screening and conservative near-duplicate filtering.

Install in ImageProcessing/scripts. Run with the ImageProcessing Python venv:
    python scripts/clean_khana_candidates.py

Requires Pillow and NumPy. Reads previous Khana similarity audit and screening
manifests. Creates new CSV/JSON reports only. No images are deleted or copied.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import time
import warnings
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 25 * 1024**2
MAX_PIXELS = 40_000_000
THUMB = 96
MIN_SIDE = 96
MAX_DISTANCE = 4
MAX_RGB_MAE = 0.035
MIN_LUMA_CORRELATION = 0.985
MAX_LOG_ASPECT_DELTA = 0.06
REQUIRED = {
    "image_id", "source", "bucket", "source_label", "candidate_label",
    "relative_path", "sha256", "width", "height", "group_id",
    "mixed_label", "cross_source",
}
METRIC_FIELDS = [
    "oriented_width", "oriented_height", "brightness", "contrast",
    "sharpness", "quality_flags", "quality_gate", "quality_reason",
]
DECISION_FIELDS = [
    "split_group", "cleaning_decision", "cleaning_reason",
    "duplicate_of_image_id",
]


def read_csv(path, required):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        if len(fields) != len(set(fields)) or not required.issubset(fields):
            raise ValueError(f"Unexpected columns: {path}")
        rows = list(reader)
        if any(None in row or any(v is None for v in row.values()) for row in rows):
            raise ValueError(f"Malformed CSV: {path}")
    return fields, rows


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def safe_path(base, relative):
    p = PurePosixPath(relative)
    if not relative or p.is_absolute() or ".." in p.parts or "\\" in relative or ":" in relative:
        raise ValueError(f"Invalid relative image path: {relative!r}")
    result = (base / Path(*p.parts)).resolve()
    if not result.is_relative_to(base.resolve()):
        raise ValueError(f"Image path escapes staging root: {relative}")
    return result


def unique_index(rows, key):
    result = {}
    for row in rows:
        k = row[key]
        if not k or k in result:
            raise ValueError(f"Missing or duplicate {key}: {k!r}")
        result[k] = row
    return result


def is_true(value):
    if value.lower() not in {"true", "false"}:
        raise ValueError(f"Invalid boolean: {value!r}")
    return value.lower() == "true"


def load_inputs(audit, staging):
    full_fields, full_rows = read_csv(audit / "group_manifest.csv", REQUIRED)
    fields, retained = read_csv(audit / "similarity_screened_manifest.csv", REQUIRED)
    _, quarantined = read_csv(
        audit / "similarity_quarantine.csv", REQUIRED | {"quarantine_reason"}
    )
    _, source = read_csv(staging / "conflict_screened_manifest.csv", {
        "status", "relative_path", "sha256", "bucket", "candidate_label", "source_label"
    })
    summary = json.loads((audit / "similarity_summary.json").read_text(encoding="utf-8-sig"))
    if summary.get("status") != "audit_complete" or summary["total_images"] != len(full_rows):
        raise ValueError("Incomplete or inconsistent similarity audit")
    if set(fields) != set(full_fields):
        raise ValueError("Screened manifest schema differs from audit")
    all_rows = unique_index(full_rows, "image_id")
    keep = unique_index(retained, "image_id")
    excluded = unique_index(quarantined, "image_id")
    khana = {k: r for k, r in all_rows.items() if r["source"] == "khana"}
    if keep.keys() & excluded.keys() or keep.keys() | excluded.keys() != khana.keys():
        raise ValueError("Screening manifests do not partition Khana audit rows")
    source_index = unique_index(source, "relative_path")
    if len(source) != len(khana) or len({r["relative_path"] for r in khana.values()}) != len(khana):
        raise ValueError("Khana staging/audit count mismatch")
    for k, row in khana.items():
        selected = keep[k] if k in keep else excluded[k]
        if any(row[f] != selected[f] for f in full_fields):
            raise ValueError(f"Screening row differs from audit: {k}")
        blocked = is_true(row["mixed_label"]) or is_true(row["cross_source"])
        if blocked != (k in excluded):
            raise ValueError(f"Inconsistent group quarantine: {k}")
        src = source_index.get(row["relative_path"])
        if (src is None or src["status"] != "staged"
                or any(src[f] != row[f] for f in (
                    "sha256", "bucket", "candidate_label", "source_label"))):
            raise ValueError(f"Source manifest mismatch: {k}")
        if (not re.fullmatch(r"[a-f0-9]{64}", row["sha256"])
                or PurePosixPath(row["relative_path"]).parts[:2]
                != (row["bucket"], row["candidate_label"])):
            raise ValueError(f"Invalid source metadata: {k}")
    if not keep:
        raise ValueError("No retained candidates")
    pair_fields, pairs = read_csv(audit / "duplicate_candidates.csv", {
        "image_id_a", "image_id_b", "source_a", "source_b", "label_a", "label_b",
        "path_a", "path_b", "hamming_distance", "match_type", "cross_source", "cross_label"
    })
    if len(pairs) != summary["pair_statistics"]["matched_pairs"]:
        raise ValueError("Candidate pair count differs from audit summary")
    eligible = []
    seen_pairs = set()
    for p in pairs:
        a, b = p["image_id_a"], p["image_id_b"]
        if a == b or a not in all_rows or b not in all_rows:
            raise ValueError(f"Invalid audit pair: {a}, {b}")
        key = tuple(sorted((a, b)))
        if key in seen_pairs:
            raise ValueError(f"Repeated audit pair: {key}")
        seen_pairs.add(key)
        ra, rb = all_rows[a], all_rows[b]
        if (ra["group_id"] != rb["group_id"]
                or p["source_a"] != ra["source"] or p["source_b"] != rb["source"]
                or p["label_a"] != ra["candidate_label"] or p["label_b"] != rb["candidate_label"]
                or p["path_a"] != ra["relative_path"] or p["path_b"] != rb["relative_path"]
                or is_true(p["cross_source"]) != (ra["source"] != rb["source"])
                or is_true(p["cross_label"]) != (ra["candidate_label"] != rb["candidate_label"])):
            raise ValueError(f"Pair metadata mismatch: {key}")
        if (a in keep and b in keep
                and ra["source_label"] == rb["source_label"]
                and ra["candidate_label"] == rb["candidate_label"]
                and (p["match_type"] == "exact" or (
                    p["match_type"] == "strong" and int(p["hamming_distance"]) <= MAX_DISTANCE))):
            eligible.append(p)
    return fields, keep, excluded, eligible, len(pairs)


def analyse(row, staging, need_thumb):
    path = safe_path(staging, row["relative_path"])
    # Missing/changed files signal stale inputs: stop instead of silently accepting them.
    with path.open("rb") as f:
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError(f"Source hash/size mismatch: {row['relative_path']}")
    metrics = dict.fromkeys(METRIC_FIELDS, "")
    metrics.update(quality_gate="exclude", quality_reason="decode_error")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as original:
                w, h = original.size
                if (w, h) != (int(row["width"]), int(row["height"])):
                    raise ValueError(f"Audited dimensions changed: {row['relative_path']}")
                if min(w, h) < 1 or w * h > MAX_PIXELS:
                    metrics["quality_reason"] = "invalid_dimensions"
                    return metrics, None
                original.load()
                oriented = ImageOps.exif_transpose(original)
                if "A" in oriented.getbands() or "transparency" in oriented.info:
                    rgba = oriented.convert("RGBA")
                    bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
                    rgb = Image.alpha_composite(bg, rgba).convert("RGB")
                else:
                    rgb = oriented.convert("RGB")
                w, h = rgb.size
                thumb = np.array(rgb.resize((THUMB, THUMB), Image.Resampling.LANCZOS))
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError,
            Image.DecompressionBombWarning, SyntaxError):
        return metrics, None
    x = thumb.astype(np.float32)
    luma = x @ np.array([0.299, 0.587, 0.114], np.float32)
    brightness = float(luma.mean())
    contrast = float(luma.std())
    lap = (-4*luma[1:-1, 1:-1] + luma[:-2, 1:-1] + luma[2:, 1:-1]
           + luma[1:-1, :-2] + luma[1:-1, 2:])
    sharpness = float(lap.var())
    flags = []
    if min(w, h) < 224:
        flags.append("small")
    if sharpness < 25:
        flags.append("low_sharpness")
    if brightness < 35:
        flags.append("dark")
    if brightness > 225:
        flags.append("bright")
    if contrast < 15:
        flags.append("low_contrast")
    if max(w, h) / min(w, h) > 3:
        flags.append("extreme_aspect_ratio")
    reason = ""
    if min(w, h) < MIN_SIDE:
        reason = "tiny_image"
    elif float(x.std(axis=(0, 1)).max()) < 2.0:
        reason = "nearly_uniform_image"
    metrics.update(
        oriented_width=w, oriented_height=h,
        brightness=round(brightness, 3), contrast=round(contrast, 3),
        sharpness=round(sharpness, 3), quality_flags=";".join(flags),
        quality_gate="exclude" if reason else "pass", quality_reason=reason,
    )
    return metrics, thumb if need_thumb and not reason else None


def compare(ta, tb, ma, mb):
    """Strict direct thumbnail match; not a semantic label validator."""
    a = ta.astype(np.float32) / 255
    wa, ha = ma["oriented_width"], ma["oriented_height"]
    wb, hb = mb["oriented_width"], mb["oriented_height"]
    weights = np.array([0.299, 0.587, 0.114], np.float32)
    ga = a @ weights
    ga = ga - ga.mean()
    best = None
    for k in range(4):
        aspect_b = (hb / wb) if k % 2 else (wb / hb)
        if abs(math.log((wa / ha) / aspect_b)) > MAX_LOG_ASPECT_DELTA:
            continue
        b = np.rot90(tb, k).astype(np.float32) / 255
        mae = float(np.abs(a - b).mean())
        gb = b @ weights
        gb = gb - gb.mean()
        denom = math.sqrt(float((ga*ga).sum()) * float((gb*gb).sum()))
        corr = float((ga*gb).sum()) / denom if denom > 1e-12 else 0.0
        corr = min(1.0, max(-1.0, corr))
        confirmed = mae <= MAX_RGB_MAE and corr >= MIN_LUMA_CORRELATION
        candidate = (confirmed, mae, corr, k*90)
        if best is None or (not confirmed, mae, -corr) < (not best[0], best[1], -best[2]):
            best = candidate
    return best


def quality_rank(image_id, metrics):
    m = metrics[image_id]
    flags = len(m["quality_flags"].split(";")) if m["quality_flags"] else 0
    area = m["oriented_width"] * m["oriented_height"]
    # Avoid rewarding oversized or extremely sharpened/noisy images without limit.
    return (flags, -min(area, 1024**2), -min(m["sharpness"], 500), int(image_id))


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project-root", type=Path, default=ROOT)
    args = p.parse_args()
    root = args.project_root.resolve()
    staging = root / "datasets/v2/khana_staging"
    audit = root / "datasets/v2/khana_similarity_audit"
    target = root / "datasets/v2/khana_quality_audit"
    partial = target.with_name(target.name + ".partial")
    if target.exists() or partial.exists():
        raise FileExistsError(f"Output already exists: {target} or {partial}")
    started = time.monotonic()
    fields, rows, prior_quarantine, pairs, all_pairs = load_inputs(audit, staging)
    if set(fields) & set(METRIC_FIELDS + DECISION_FIELDS):
        raise ValueError("Input columns conflict with output schema")
    input_paths = [
        audit / "group_manifest.csv", audit / "similarity_screened_manifest.csv",
        audit / "similarity_quarantine.csv", audit / "duplicate_candidates.csv",
        audit / "similarity_summary.json", staging / "conflict_screened_manifest.csv",
    ]
    fingerprints = {str(path.relative_to(root)): file_sha(path) for path in input_paths}
    print(f"NutriGoa V2 quality audit | {len(rows):,} screened Khana images", flush=True)
    print(f"Eligible strong/exact candidate pairs: {len(pairs):,}", flush=True)
    ids = {p[k] for p in pairs for k in ("image_id_a", "image_id_b")}
    partial.mkdir(parents=True)
    metrics, thumbs = {}, {}
    for i, (image_id, row) in enumerate(rows.items(), 1):
        m, t = analyse(row, staging, image_id in ids)
        metrics[image_id] = m
        if t is not None:
            thumbs[image_id] = t
        if i % 1000 == 0 or i == len(rows):
            print(f"Quality checked {i:,}/{len(rows):,}", flush=True)
    neighbors = defaultdict(set)
    verified = []
    for pair in pairs:
        a, b = pair["image_id_a"], pair["image_id_b"]
        record = dict(
            image_id_a=a, image_id_b=b, group_id=rows[a]["group_id"],
            source_label=rows[a]["source_label"], candidate_label=rows[a]["candidate_label"],
            hamming_distance=pair["hamming_distance"], rgb_mae="", luma_correlation="",
            rotation_b_degrees="", verification="quality_gate_failed"
        )
        if a in thumbs and b in thumbs:
            if rows[a]["sha256"] == rows[b]["sha256"]:
                record["verification"] = "exact_sha256"
                neighbors[a].add(b); neighbors[b].add(a)
            else:
                result = compare(thumbs[a], thumbs[b], metrics[a], metrics[b])
                if result is None:
                    record["verification"] = "aspect_mismatch"
                else:
                    yes, mae, corr, rotation = result
                    record.update(rgb_mae=round(mae, 6), luma_correlation=round(corr, 6),
                                  rotation_b_degrees=rotation,
                                  verification="confirmed_near_duplicate" if yes else "unconfirmed")
                    if yes:
                        neighbors[a].add(b); neighbors[b].add(a)
        verified.append(record)
    # Greedy selection: drop an image ONLY when directly verified against an
    # already retained image. Do not collapse a transitive component blindly.
    kept = set()
    duplicate_of = {}
    passing = [k for k, m in metrics.items() if m["quality_gate"] == "pass"]
    for image_id in sorted(passing, key=lambda k: quality_rank(k, metrics)):
        direct = neighbors[image_id] & kept
        if direct:
            duplicate_of[image_id] = min(direct, key=lambda k: quality_rank(k, metrics))
        else:
            kept.add(image_id)
    if any(a in kept and b in kept for a, adj in neighbors.items() for b in adj):
        raise RuntimeError("Confirmed duplicate pair remains across retained images")
    if not kept:
        raise RuntimeError("Quality screening retained no images")
    all_out = []
    class_counts = defaultdict(Counter)
    reason_counts = Counter()
    flag_counts = Counter()
    for k, row in rows.items():
        m = metrics[k]
        cls = (row["bucket"], row["source_label"], row["candidate_label"])
        class_counts[cls]["input"] += 1
        if m["quality_gate"] != "pass":
            decision, reason = "quarantine", m["quality_reason"]
        elif k in duplicate_of:
            decision, reason = "quarantine", "confirmed_duplicate"
        else:
            decision, reason = "retain", ""
        class_counts[cls][decision] += 1
        if reason:
            reason_counts[reason] += 1
        if decision == "retain" and m["quality_flags"]:
            class_counts[cls]["retained_with_flags"] += 1
            flag_counts.update(m["quality_flags"].split(";"))
        all_out.append({
            **row, **m, "split_group": row["group_id"],
            "cleaning_decision": decision, "cleaning_reason": reason,
            "duplicate_of_image_id": duplicate_of.get(k, ""),
        })
    out_fields = fields + METRIC_FIELDS + DECISION_FIELDS
    retained = [r for r in all_out if r["cleaning_decision"] == "retain"]
    quarantined = [r for r in all_out if r["cleaning_decision"] == "quarantine"]
    if len(retained) != len(kept) or len(retained) + len(quarantined) != len(rows):
        raise RuntimeError("Cleaning counts do not reconcile")
    # Preserve all prior group IDs; the later split must use them, even for
    # links classified unconfirmed or possible. No relabeling is performed.
    for path in input_paths:
        if file_sha(path) != fingerprints[str(path.relative_to(root))]:
            raise RuntimeError(f"Input metadata changed during processing: {path}")
    write_csv(partial / "quality_metrics.csv", out_fields, all_out)
    write_csv(partial / "cleaned_candidate_manifest.csv", out_fields, retained)
    write_csv(partial / "quality_quarantine.csv", out_fields, quarantined)
    write_csv(partial / "duplicate_verification.csv", [
        "image_id_a", "image_id_b", "group_id", "source_label", "candidate_label",
        "hamming_distance", "rgb_mae", "luma_correlation", "rotation_b_degrees",
        "verification",
    ], verified)
    class_report = [
        dict(bucket=k[0], source_label=k[1], candidate_label=k[2],
             **{name: counts[name] for name in ("input", "retain", "quarantine", "retained_with_flags")})
        for k, counts in sorted(class_counts.items())
    ]
    write_csv(partial / "class_distribution.csv", [
        "bucket", "source_label", "candidate_label", "input", "retain",
        "quarantine", "retained_with_flags",
    ], class_report)
    summary = {
        "status": "quality_audit_complete",
        "screened_input": len(rows),
        "previously_quarantined": len(prior_quarantine),
        "retained_candidates": len(retained),
        "newly_quarantined": len(quarantined),
        "quarantine_reasons": dict(reason_counts),
        "audit_candidate_pairs": all_pairs,
        "eligible_pairs_verified": len(pairs),
        "pair_verification": dict(Counter(r["verification"] for r in verified)),
        "retained_images_with_flags": sum(bool(r["quality_flags"]) for r in retained),
        "retained_quality_flag_counts": dict(flag_counts),
        "retained_split_groups": len({r["split_group"] for r in retained}),
        "classes": class_report,
        "thresholds": {
            "minimum_side_pixels": MIN_SIDE, "uniform_channel_std_below": 2.0,
            "strong_phash_max_distance": MAX_DISTANCE, "thumbnail_side_pixels": THUMB,
            "max_rgb_mae_0_to_1": MAX_RGB_MAE, "min_luma_correlation": MIN_LUMA_CORRELATION,
            "max_log_aspect_delta": MAX_LOG_ASPECT_DELTA,
        },
        "input_metadata_sha256": fingerprints,
        "images_deleted": 0, "images_modified": 0, "training_splits_created": 0,
        "elapsed_seconds": round(time.monotonic() - started, 1),
        "limitations": [
            "Quality flags and near-duplicate verification are heuristic.",
            "Only strong/exact same-source-label pairs from the earlier audit are checked.",
            "Cropping, heavy edits and some other duplicates can remain.",
            "Source labels, food variants, watermarks and semantic correctness are not verified.",
            "Every retained original similarity group must stay together when splitting.",
            "These are candidate manifests, not final approved training data.",
        ],
    }
    (partial / "quality_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if target.exists():
        raise FileExistsError(target)
    partial.rename(target)
    print("\nClass distribution (candidates, not approved training data)")
    print(f"{'Source label':24} {'Input':>7} {'Keep':>7} {'Quarantine':>12}")
    for r in class_report:
        print(f"{r['source_label']:24} {r['input']:7,} {r['retain']:7,} {r['quarantine']:12,}")
    print(f"\nInput: {len(rows):,} | Retained: {len(retained):,} | Quarantined: {len(quarantined):,}")
    print("Reasons:", dict(reason_counts))
    print("Pair verification:", summary["pair_verification"])
    print(f"Retained images with warnings: {summary['retained_images_with_flags']:,}")
    print(f"Retained similarity groups: {summary['retained_split_groups']:,}")
    print(f"Reports: {target}")
    print("No source images modified or deleted; V1 untouched.")


if __name__ == "__main__":
    try:
        run()
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print("Any .partial output is incomplete and must not be used.", file=sys.stderr)
        sys.exit(1)
