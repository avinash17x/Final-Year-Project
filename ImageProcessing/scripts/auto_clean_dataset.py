"""NutriGoa: reproducible automatic cleaning from the original raw manifest.

Python 3.12+, Pillow, NumPy. Place in ImageProcessing/scripts.
Default: generate audit reports only. --apply: also create datasets/cleaned.
No use of old review decisions. Never modifies raw images or the old reports.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import shutil
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

VERSION = "1.0.0"
CLASSES = (
    "chapati", "dosa", "goan_fish_curry", "idli",
    "poha", "rice", "sol_kadhi", "upma",
)
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path("reports/dataset_manifest.csv")
RAW = Path("datasets/raw")
OUTPUT = Path("datasets/cleaned")
REPORT = Path("reports/auto_cleaning")
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

# Conservative thresholds. Weak candidates are split constraints, not removals.
HASH_CANDIDATE = 8
HASH_SAME_SOURCE = 12
MIN_SIZE = 64
DCT = np.cos(
    np.pi / 32 * (np.arange(32)[None, :] + 0.5)
    * np.arange(8)[:, None]
).astype(np.float32)


@dataclass
class Record:
    row: dict
    path: Path
    digest: str
    width: int = 0
    height: int = 0
    noise: float = 0.0
    sharp: float = 0.0
    clipping: float = 0.0
    quality_flags: list[str] = field(default_factory=list)
    fatal: str = ""
    hashes: tuple[int, ...] = ()
    thumbnails: tuple = ()
    decision: str = ""
    reason: str = ""
    representative: str = ""
    split_group: str = ""

    @property
    def label(self):
        return self.row["class_label"]

    @property
    def rel(self):
        return self.row["relative_path"]

    @property
    def source_group(self):
        group = self.row.get("source_group", "").strip()
        return (self.row.get("source_name", "").strip(), group) if group else None


class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, x):
        while x != self.parent[x]:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            self.parent[max(a, b)] = min(a, b)

    def components(self):
        groups = defaultdict(list)
        for i in range(len(self.parent)):
            groups[self.find(i)].append(i)
        return list(groups.values())


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(root):
    raw_dir = (root / RAW).resolve()
    if not raw_dir.is_dir():
        raise ValueError(f"Raw directory missing: {raw_dir}")
    with (root / MANIFEST).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        required = {"relative_path", "class_label", "sha256"}
        if not required.issubset(fields):
            raise ValueError(f"Missing manifest columns: {required - set(fields)}")
        rows = list(reader)
    if not rows:
        raise ValueError("Manifest is empty.")
    records = []
    seen = set()
    for row in rows:
        label = row["class_label"]
        if label not in CLASSES:
            raise ValueError(f"Unexpected label: {label}")
        path = (root / row["relative_path"]).resolve()
        if not path.is_relative_to(raw_dir) or path.parent != raw_dir / label:
            raise ValueError(f"Manifest path outside its raw class directory: {path}")
        if path in seen or not path.is_file() or path.suffix.lower() not in EXTENSIONS:
            raise ValueError(f"Duplicate manifest row, missing or unsupported file: {path}")
        seen.add(path)
        digest = sha256(path)
        if digest != row["sha256"].strip().lower():
            raise ValueError(f"Raw file changed relative to manifest: {path}")
        records.append(Record(row, path, digest))
    actual = {p.resolve() for p in raw_dir.rglob("*")
              if p.is_file() and p.suffix.lower() in EXTENSIONS}
    if actual != seen:
        raise ValueError(f"Raw/manifest mismatch: {len(actual-seen)} unlisted, "
                         f"{len(seen-actual)} missing. Fix import first.")
    return sorted(records, key=lambda r: r.rel), fields


def phash(gray):
    a = np.asarray(Image.fromarray(gray).resize((32, 32), Image.Resampling.LANCZOS),
                   dtype=np.float32)
    low = (DCT @ a @ DCT.T).ravel()
    bits = low > np.median(low[1:])
    bits[0] = False
    return int.from_bytes(np.packbits(bits).tobytes(), "big")


def inspect(r):
    # Verify and then decode separately (Pillow verify invalidates the decoder).
    try:
        with Image.open(r.path) as original:
            original.verify()
        with Image.open(r.path) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
            image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as e:
        r.fatal = "corrupt_or_undecodable"
        r.quality_flags.append(type(e).__name__)
        return
    r.width, r.height = image.size
    if min(image.size) < MIN_SIZE:
        r.fatal = "too_small"
        return
    # Do not downscale the impulse noise away before measuring it.
    image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    gray = image.convert("L")
    a = np.asarray(gray, dtype=np.float32)
    med = np.asarray(gray.filter(ImageFilter.MedianFilter(3)), dtype=np.float32)
    r.noise = float((np.abs(a - med) > 40).mean())
    # Smooth first so added salt-and-pepper noise won't boost sharpness.
    lap = (4 * med[1:-1, 1:-1] - med[:-2, 1:-1] - med[2:, 1:-1]
           - med[1:-1, :-2] - med[1:-1, 2:])
    r.sharp = float(np.mean(lap**2))
    rgb = np.asarray(image, dtype=np.float32)
    r.clipping = float(((rgb.max(axis=2) <= 5) | (rgb.min(axis=2) >= 250)).mean())
    # A nearly uniform image, including a single-color RGB image, has no useful detail.
    channel_range = np.percentile(rgb, 99, axis=(0, 1)) - np.percentile(rgb, 1, axis=(0, 1))
    if float(channel_range.max()) < 8 and float(rgb.std(axis=(0, 1)).max()) < 4:
        r.fatal = "nearly_blank"
        return

    # These measurements are review hints, not grounds for declaring a label wrong.
    if min(r.width, r.height) < 160:
        r.quality_flags.append("low_resolution")
    if r.noise > 0.008:
        r.quality_flags.append("possible_impulse_noise")
    if r.sharp < 8:
        r.quality_flags.append("possible_blur")
    if r.clipping > 0.75:
        r.quality_flags.append("mostly_clipped")
    small = np.asarray(image.resize((64, 64), Image.Resampling.LANCZOS), dtype=np.uint8)
    # 4 rotations, and their horizontal reflections.
    oriented = [np.rot90(small, k) for k in range(4)]
    oriented += [np.flip(x, axis=1) for x in oriented]
    r.thumbnails = tuple(np.ascontiguousarray(x, dtype=np.uint8) for x in oriented)
    r.hashes = tuple(phash(np.asarray(Image.fromarray(x).convert("L"))) for x in r.thumbnails)


def similarity(a, b):
    """Find the best aligned low-resolution RGB comparison."""
    x = a.thumbnails[0].astype(np.float32)
    best = (float("inf"), -1.0)
    for oriented in b.thumbnails:
        y = oriented.astype(np.float32)
        diff = float(np.abs(x-y).mean() / 255)
        if diff < best[0]:
            gx, gy = x.mean(axis=2).ravel(), y.mean(axis=2).ravel()
            gx, gy = gx-gx.mean(), gy-gy.mean()
            n = float(np.linalg.norm(gx) * np.linalg.norm(gy))
            corr = float(np.dot(gx, gy)/n) if n > 1e-8 else 0.0
            best = (diff, corr)
    return best


def best_representative(indices, records):
    """Within an actual duplicate family, prefer low noise; then useful detail."""
    min_noise = min(records[i].noise for i in indices)
    noise_band = max(0.00025, min_noise * 0.12)
    low_noise = [i for i in indices if records[i].noise <= min_noise + noise_band]
    def score(i):
        r = records[i]
        return (
            math.log1p(r.sharp)
            + 0.30 * math.log1p(min(r.width, r.height))
            - 2 * r.clipping - 250 * r.noise,
            r.digest,
            r.rel,
        )
    return max(low_noise, key=score)


def analyse(records):
    n = len(records)
    for i, r in enumerate(records, 1):
        inspect(r)
        if i % 100 == 0 or i == n:
            print(f"Analysed {i}/{n} images", flush=True)
    valid = [i for i, r in enumerate(records) if not r.fatal]
    same = defaultdict(set)
    confirmed = UnionFind(n)
    leakage = UnionFind(n)
    audit = []
    conflict_seeds = set()
    by_source = defaultdict(list)
    by_original = defaultdict(list)
    by_session = defaultdict(list)
    for i in valid:
        r = records[i]
        if r.source_group:
            by_source[r.source_group].append(i)
        original = r.row.get("original_sha256", "").strip().lower()
        if original:
            by_original[original].append(i)
        session = r.row.get("collection_session", "").strip()
        if session:
            by_session[(r.row.get("source_name", ""), session)].append(i)
    # Different crops or dishes from the same original/session stay together
    # at splitting, even if they should both be retained.
    for grouped in (by_source, by_original, by_session):
        for indices in grouped.values():
            for i in indices[1:]:
                leakage.union(indices[0], i)

    for a, b in combinations(valid, 2):
        ra, rb = records[a], records[b]
        exact = ra.digest == rb.digest
        same_source = ra.source_group is not None and ra.source_group == rb.source_group
        # All rotated/reflected variants are checked against the base.
        distance = min(
            min((ra.hashes[0] ^ h).bit_count() for h in rb.hashes),
            min((rb.hashes[0] ^ h).bit_count() for h in ra.hashes),
        )
        if not exact and not same_source and distance > HASH_CANDIDATE:
            continue
        diff, corr = similarity(ra, rb)
        cross = ra.label != rb.label
        # A perceptual hash alone is insufficient. Require a second visual signal.
        high_conf = exact or (distance <= HASH_CANDIDATE
                              and diff <= 0.080 and corr >= 0.93)
        source_confirmed = (same_source and not cross
                            and distance <= HASH_SAME_SOURCE
                            and diff <= 0.13 and corr >= 0.90)
        # In cross-label situations use a stricter threshold; never relabel.
        label_conflict = cross and (
            exact or (distance <= 4 and diff <= 0.055 and corr >= 0.97)
        )
        if label_conflict:
            conflict_seeds.update((a, b))
            confirmed.union(a, b)
            relation = "conflicting_label_duplicate"
        elif not cross and (high_conf or source_confirmed):
            same[a].add(b)
            same[b].add(a)
            confirmed.union(a, b)
            relation = "confirmed_duplicate"
        else:
            relation = "possible_match"
        leakage.union(a, b)
        audit.append({
            "image_a": ra.rel, "image_b": rb.rel,
            "class_a": ra.label, "class_b": rb.label,
            "relation": relation,
            "same_source_group": same_source,
            "hamming_distance": distance,
            "aligned_rgb_mae": round(diff, 6),
            "aligned_gray_correlation": round(corr, 6),
        })
    print(f"Compared {len(valid)*(len(valid)-1)//2} pairs; audit has {len(audit)} related pairs.")

    # Quarantine strongly conflicting label duplicate families rather than
    # guess which class is correct. Weak cross-label matches stay intact.
    conflict_roots = {confirmed.find(i) for i in conflict_seeds}
    for i, r in enumerate(records):
        if r.fatal:
            r.decision, r.reason = "exclude", r.fatal
        elif confirmed.find(i) in conflict_roots:
            r.decision, r.reason = "exclude", "conflicting_label_duplicate_family"

    # Pick representatives greedily with direct duplicate edges. This avoids
    # dropping two distinct photographs merely because of a transitive chain.
    for component in confirmed.components():
        pending = {i for i in component if not records[i].decision}
        while pending:
            winner = best_representative(pending, records)
            r = records[winner]
            r.decision, r.reason = "keep", "best_duplicate_representative" if same[winner] else "unique"
            r.representative = r.rel
            pending.remove(winner)
            duplicates = pending.intersection(same[winner])
            for i in duplicates:
                d = records[i]
                d.decision, d.reason, d.representative = "exclude", "confirmed_duplicate", r.rel
            pending.difference_update(duplicates)

    for component in leakage.components():
        members = sorted(records[i].rel for i in component)
        key = "sg_" + hashlib.sha256(json.dumps(members).encode()).hexdigest()[:24]
        for i in component:
            records[i].split_group = key

    # Independent safety checks on all recorded edges and chosen representatives.
    lookup = {r.rel: r for r in records}
    for edge in audit:
        a, b = lookup[edge["image_a"]], lookup[edge["image_b"]]
        if a.decision == b.decision == "keep" and edge["relation"] != "possible_match":
            raise ValueError("A confirmed duplicate/conflicting pair survived.")
        if a.split_group != b.split_group:
            raise ValueError("Related images have different split groups.")
    for r in records:
        if r.decision not in {"keep", "exclude"}:
            raise ValueError(f"Missing decision: {r.rel}")
        if r.reason == "confirmed_duplicate" and lookup[r.representative].decision != "keep":
            raise ValueError("A duplicate points to an excluded representative.")
    return audit


def atomic_csv(path, rows, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or list(rows[0])
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(value, f, indent=2)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def summarize(records, audit, root, applied):
    raw = Counter(r.label for r in records)
    kept = Counter(r.label for r in records if r.decision == "keep")
    return {
        "pipeline_version": VERSION,
        "original_images": len(records),
        "retained_images": sum(kept.values()),
        "excluded_images": len(records)-sum(kept.values()),
        "classes": {c: {"raw": raw[c], "retained": kept[c],
                        "excluded": raw[c]-kept[c]} for c in CLASSES},
        "exclusion_reasons": dict(Counter(r.reason for r in records if r.decision == "exclude")),
        "pair_statistics": dict(Counter(edge["relation"] for edge in audit)),
        "retained_images_with_quality_flags": sum(
            bool(r.quality_flags) for r in records if r.decision == "keep"
        ),
        "split_groups_retained": len({r.split_group for r in records if r.decision == "keep"}),
        "source_manifest_sha256": sha256(root / MANIFEST),
        "cleaned_dataset_generated": applied,
        "images_deleted": 0,
        "previous_manual_reviews_used": False,
        "limitations": [
            "Quality metrics are heuristic; plausible blur/noise flags are not automatic exclusions.",
            "Semantic class correctness and watermarks are not certified.",
            "Future train/validation/test split must keep split_group together.",
        ],
    }


def write_reports(root, records, audit, summary):
    report = root / REPORT
    decision_rows = [{
        "relative_path": r.rel, "class_label": r.label,
        "source_name": r.row.get("source_name", ""),
        "source_group": r.row.get("source_group", ""),
        "sha256": r.digest, "width": r.width, "height": r.height,
        "impulse_noise_fraction": round(r.noise, 7),
        "median_filtered_laplacian_variance_proxy": round(r.sharp, 5),
        "clipping_fraction": round(r.clipping, 7),
        "quality_flags": ";".join(r.quality_flags),
        "decision": r.decision, "reason": r.reason,
        "representative": r.representative, "split_group": r.split_group,
    } for r in records]
    atomic_csv(report / "image_decisions.csv", decision_rows)
    atomic_csv(report / "duplicate_pairs.csv", audit, [
        "image_a", "image_b", "class_a", "class_b", "relation",
        "same_source_group", "hamming_distance", "aligned_rgb_mae",
        "aligned_gray_correlation",
    ])
    atomic_json(report / "cleaning_summary.json", summary)


def apply(root, records, fields):
    out = root / OUTPUT
    report = root / REPORT
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"Output is not empty: {out}. Move the old output aside; no overwrite.")
    if not any(r.decision == "keep" for r in records):
        raise ValueError("No images retained; refusing to generate an empty dataset.")
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".cleaned-auto-", dir=out.parent))
    retained, excluded = [], []
    seen = set()
    try:
        for label in CLASSES:
            (staging / label).mkdir()
        for r in records:
            if sha256(r.path) != r.digest:
                raise ValueError(f"Raw image changed during cleaning: {r.path}")
            if r.decision == "keep":
                dest = staging / r.label / r.path.name
                if dest in seen:
                    raise ValueError(f"Output filename collision: {dest}")
                seen.add(dest)
                shutil.copy2(r.path, dest)
                if sha256(dest) != r.digest:
                    raise ValueError(f"Copy integrity failed: {dest}")
                retained.append({**r.row,
                    "raw_relative_path": r.rel,
                    "relative_path": (OUTPUT / r.label / r.path.name).as_posix(),
                    "split_group": r.split_group,
                    "cleaning_reason": r.reason,
                    "quality_flags": ";".join(r.quality_flags),
                })
            else:
                excluded.append({**r.row, "exclusion_reason": r.reason,
                                 "representative": r.representative,
                                 "split_group": r.split_group})
        count = sum(p.is_file() for p in staging.rglob("*"))
        if count != len(retained) or count + len(excluded) != len(records):
            raise ValueError("Output image count mismatch.")
        if out.exists():
            # rmdir only succeeds if it is still empty.
            out.rmdir()
        staging.rename(out)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    # Keep new reports separate from the earlier manual cleaning reports.
    kept_fields = list(dict.fromkeys(fields + ["raw_relative_path", "split_group", "cleaning_reason", "quality_flags"]))
    excluded_fields = list(dict.fromkeys(fields + ["exclusion_reason", "representative", "split_group"]))
    atomic_csv(report / "cleaned_manifest.csv", retained, kept_fields)
    atomic_csv(report / "excluded_manifest.csv", excluded, excluded_fields)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Generate the cleaned copies.")
    args = parser.parse_args()
    try:
        root = ROOT
        if args.apply and (root / OUTPUT).exists() and (
            not (root / OUTPUT).is_dir() or any((root / OUTPUT).iterdir())
        ):
            raise ValueError("datasets/cleaned is not empty; move the old folder aside first.")
        records, fields = load_manifest(root)
        print(f"NutriGoa automated dataset cleaning | {len(records)} raw images")
        audit = analyse(records)
        summary = summarize(records, audit, root, False)
        write_reports(root, records, audit, summary)
        if args.apply:
            apply(root, records, fields)
            summary["cleaned_dataset_generated"] = True
            atomic_json(root / REPORT / "cleaning_summary.json", summary)
        print("\nClass                    Raw   Kept  Excluded")
        for label, counts in summary["classes"].items():
            print(f"{label:22} {counts['raw']:5} {counts['retained']:6} {counts['excluded']:9}")
        print(f"\nRaw: {summary['original_images']}; kept: {summary['retained_images']}; "
              f"excluded: {summary['excluded_images']}")
        print(f"Report: {root / REPORT / 'cleaning_summary.json'}")
        print("Cleaned files created." if args.apply else "Preview only. Add --apply to create cleaned copies.")
        print("Raw files and previous manual review records were preserved.")
    except (OSError, ValueError, KeyError, csv.Error) as e:
        parser.exit(1, f"Cleaning stopped: {e}\n")


if __name__ == "__main__":
    main()
