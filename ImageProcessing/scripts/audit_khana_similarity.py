"""Read-only source-image similarity audit for NutriGoa V2.

Compare conflict-screened Khana candidates with existing V1 raw images.
Generate candidate pairs and leakage-risk groups, not a cleaned dataset.
No source images are deleted, moved, changed, or assigned to a data split.

Install under ImageProcessing/scripts/ and run:
    python scripts/audit_khana_similarity.py

Requires NumPy and Pillow in the ImageProcessing virtual environment.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
import time
import warnings
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 25 * 1024**2
MAX_PIXELS = 40_000_000
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
V1_CLASSES = {
    "chapati", "dosa", "idli", "poha", "rice", "upma",
    "goan_fish_curry", "sol_kadhi",
}
# Low-frequency orthonormal DCT matrix for 32x32 -> 8x8.
n = np.arange(32, dtype=np.float64)
k = np.arange(8, dtype=np.float64)[:, None]
DCT = np.cos(np.pi * (n + 0.5) * k / 32) * np.sqrt(2 / 32)
DCT[0] *= 1 / np.sqrt(2)
FIELD_NAMES = [
    "image_id", "source", "bucket", "source_label", "candidate_label",
    "relative_path", "sha256", "width", "height", "phash_0",
    "phash_90", "phash_180", "phash_270",
]


@dataclass
class Record:
    source: str
    bucket: str
    source_label: str
    candidate_label: str
    relative_path: str
    path: Path
    expected_sha256: str = ""


def safe_path(base: Path, relative: str) -> Path:
    p = PurePosixPath(relative)
    if not relative or p.is_absolute() or ".." in p.parts or "\\" in relative:
        raise ValueError(f"Invalid relative image path: {relative!r}")
    full = (base / Path(*p.parts)).resolve()
    if not full.is_relative_to(base.resolve()):
        raise ValueError(f"Image path escapes source root: {relative!r}")
    return full


def load_records(staging: Path, manifest: Path, v1_raw: Path):
    records = []
    paths = set()
    hashes = set()
    with manifest.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        needed = {
            "status", "source_label", "bucket", "candidate_label",
            "relative_path", "sha256",
        }
        if not needed.issubset(reader.fieldnames or []):
            raise ValueError("Unexpected conflict-screened manifest columns.")
        for row in reader:
            if row["status"] != "staged":
                raise ValueError("The manifest must contain only staged images.")
            relative = row["relative_path"]
            digest = row["sha256"].lower()
            if not re.fullmatch(r"[a-f0-9]{64}", digest):
                raise ValueError(f"Invalid SHA-256: {relative}")
            if relative in paths or digest in hashes:
                raise ValueError("Unexpected exact duplicate in screened manifest.")
            if (
                row["bucket"] not in {"positive_candidates", "review_candidates", "negative_candidates"}
                or not row["source_label"] or not row["candidate_label"]
                or PurePosixPath(relative).parts[:2]
                != (row["bucket"], row["candidate_label"])
            ):
                raise ValueError(f"Label/path mismatch: {relative}")
            records.append(Record(
                "khana", row["bucket"], row["source_label"], row["candidate_label"],
                relative, safe_path(staging, relative), digest,
            ))
            paths.add(relative)
            hashes.add(digest)
    if not records:
        raise ValueError("Conflict-screened manifest is empty.")
    if not v1_raw.is_dir():
        raise FileNotFoundError(f"V1 raw dataset not found: {v1_raw}")
    v1_count = 0
    for label in sorted(V1_CLASSES):
        folder = v1_raw / label
        if not folder.is_dir():
            continue
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix.lower() in EXTENSIONS:
                relative = path.relative_to(v1_raw).as_posix()
                records.append(Record(
                    "v1_raw", "v1_reference", label, label, relative,
                    safe_path(v1_raw, relative),
                ))
                v1_count += 1
    if v1_count == 0:
        raise ValueError("No V1 reference images found. Refusing incomplete audit.")
    # Put V1 first so cross-source matches are identified using the same index.
    records.sort(key=lambda r: (r.source != "v1_raw", r.relative_path))
    return records


def phash64(pixels: np.ndarray) -> int:
    coeff = (DCT @ pixels @ DCT.T).reshape(-1)
    # Ignore the DC coefficient (overall brightness).
    median = np.median(coeff[1:])
    bits = coeff > median
    bits[0] = False
    return int.from_bytes(np.packbits(bits).tobytes(), "big")


def read_and_hash(record: Record):
    if not record.path.is_file():
        raise FileNotFoundError(f"Missing source image: {record.relative_path}")
    with record.path.open("rb") as f:
        data = f.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ValueError(f"Empty or unsupported large image: {record.relative_path}")
    digest = hashlib.sha256(data).hexdigest()
    if record.expected_sha256 and digest != record.expected_sha256:
        raise ValueError(f"Source SHA-256 mismatch: {record.relative_path}")
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(data)) as original:
            w, h = original.size
            if min(w, h) < 1 or w * h > MAX_PIXELS:
                raise ValueError(f"Invalid dimensions: {record.relative_path}")
            img = ImageOps.exif_transpose(original).convert("L")
            img = img.resize((32, 32), Image.Resampling.LANCZOS)
            pixels = np.asarray(img, dtype=np.float64)
    return digest, w, h, tuple(phash64(np.rot90(pixels, i)) for i in range(4))


class HammingIndex:
    """Four 16-bit bands, each probed at Hamming distance <= 1.

    For a 64-bit Hamming distance <= 7, some 16-bit band must differ in
    at most one bit (otherwise the total distance is >= 8). Thus this
    index does not miss any matches within that radius for indexed hashes.
    Candidate IDs are deduplicated before full-hash verification.
    """
    def __init__(self):
        self.bands = [defaultdict(list) for _ in range(4)]

    def insert(self, image_id: int, hashes: tuple[int, ...]):
        for index, table in enumerate(self.bands):
            keys = {(h >> (16 * index)) & 0xFFFF for h in hashes}
            for key in keys:
                table[key].append(image_id)

    def candidates(self, h: int) -> set[int]:
        result = set()
        for index, table in enumerate(self.bands):
            key = (h >> (16 * index)) & 0xFFFF
            result.update(table.get(key, ()))
            for bit in range(16):
                result.update(table.get(key ^ (1 << bit), ()))
        return result


class Groups:
    def __init__(self, count: int):
        self.parents = list(range(count))
        self.sizes = [1] * count

    def find(self, i: int) -> int:
        while self.parents[i] != i:
            self.parents[i] = self.parents[self.parents[i]]
            i = self.parents[i]
        return i

    def join(self, a: int, b: int):
        a, b = self.find(a), self.find(b)
        if a == b:
            return
        if self.sizes[a] < self.sizes[b]:
            a, b = b, a
        self.parents[b] = a
        self.sizes[a] += self.sizes[b]


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staging", type=Path, default=ROOT / "datasets/v2/khana_staging")
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--v1-raw", type=Path, default=ROOT / "datasets/raw")
    parser.add_argument("--output", type=Path, default=ROOT / "datasets/v2/khana_similarity_audit")
    parser.add_argument("--threshold", type=int, choices=range(0, 8), default=7)
    parser.add_argument("--max-pairs", type=int, default=2_000_000)
    args = parser.parse_args()
    if args.max_pairs <= 0:
        parser.error("--max-pairs must be positive")

    target = args.output.resolve()
    partial = target.with_name(target.name + ".partial")
    if target.exists() or partial.exists():
        raise FileExistsError(f"Output already exists: {target} or {partial}")
    manifest = args.manifest or args.staging / "conflict_screened_manifest.csv"
    records = load_records(args.staging, manifest, args.v1_raw)
    source_counts = Counter(r.source for r in records)
    print(f"NutriGoa similarity audit | {len(records):,} images", flush=True)
    print(f"Sources: {dict(source_counts)}", flush=True)
    print(f"Hamming threshold: {args.threshold}; strong <= {min(4, args.threshold)}", flush=True)
    print("No source images will be modified.", flush=True)
    partial.mkdir(parents=True)

    index = HammingIndex()
    groups = Groups(len(records))
    prior_hashes = []
    digests = []
    dimensions = []
    pair_stats = Counter()
    started = time.monotonic()
    pair_columns = [
        "image_id_a", "image_id_b", "source_a", "source_b",
        "label_a", "label_b", "path_a", "path_b", "hamming_distance",
        "match_type", "cross_source", "cross_label",
    ]

    with (partial / "duplicate_candidates.csv").open("w", newline="", encoding="utf-8") as f, \
            (partial / "perceptual_hashes.csv").open("w", newline="", encoding="utf-8") as hfile:
        pairs = csv.DictWriter(f, fieldnames=pair_columns)
        hashes_out = csv.DictWriter(hfile, fieldnames=FIELD_NAMES)
        pairs.writeheader()
        hashes_out.writeheader()
        for i, record in enumerate(records):
            digest, w, h, rotations = read_and_hash(record)
            digests.append(digest)
            dimensions.append((w, h))
            prior_hashes.append(rotations)
            hashes_out.writerow(dict(zip(FIELD_NAMES, [
                i, record.source, record.bucket, record.source_label, record.candidate_label,
                record.relative_path, digest, w, h, *[f"{v:016x}" for v in rotations],
            ])))

            candidates = index.candidates(rotations[0])
            pair_stats["candidate_comparisons"] += len(candidates)
            for j in sorted(candidates):
                distance = min((rotations[0] ^ old).bit_count() for old in prior_hashes[j])
                if distance > args.threshold:
                    continue
                if pair_stats["matched_pairs"] >= args.max_pairs:
                    raise RuntimeError(
                        f"Pair limit {args.max_pairs:,} reached. Audit incomplete; "
                        "review the partial report before selecting a tighter threshold."
                    )

                earlier = records[j]
                cross_source = earlier.source != record.source
                cross_label = earlier.candidate_label != record.candidate_label
                match_type = (
                    "exact" if digest == digests[j]
                    else "strong" if distance <= 4
                    else "possible"
                )
                pair_stats["matched_pairs"] += 1
                pair_stats[match_type] += 1
                if cross_source:
                    pair_stats["cross_source_pairs"] += 1
                if cross_label:
                    pair_stats["cross_label_pairs"] += 1
                if cross_source and cross_label:
                    pair_stats["cross_source_cross_label_pairs"] += 1
                groups.join(i, j)
                pairs.writerow({
                    "image_id_a": j, "image_id_b": i,
                    "source_a": earlier.source, "source_b": record.source,
                    "label_a": earlier.candidate_label, "label_b": record.candidate_label,
                    "path_a": earlier.relative_path, "path_b": record.relative_path,
                    "hamming_distance": distance, "match_type": match_type,
                    "cross_source": cross_source, "cross_label": cross_label,
                })
            index.insert(i, rotations)

            if (i + 1) % 1000 == 0 or i + 1 == len(records):
                elapsed = time.monotonic() - started
                print(f"Scanned {i+1:,}/{len(records):,} | "
                      f"candidate pairs {pair_stats['matched_pairs']:,} | "
                      f"{elapsed:.1f}s", flush=True)

    members = defaultdict(list)
    for i in range(len(records)):
        members[groups.find(i)].append(i)
    ordered_groups = sorted(members.values(), key=lambda g: min(g))
    group_info = {}
    multi = mixed = cross = affected = 0
    max_size = max(map(len, ordered_groups))
    group_columns = [
        "group_id", "size", "sources", "candidate_labels",
        "mixed_label", "cross_source",
    ]
    with (partial / "similarity_groups.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=group_columns)
        writer.writeheader()
        for number, group in enumerate(ordered_groups, 1):
            identifier = f"SIM_{number:06d}"
            sources = sorted({records[i].source for i in group})
            labels = sorted({records[i].candidate_label for i in group})
            metadata = {
                "group_id": identifier, "size": len(group),
                "sources": ";".join(sources), "candidate_labels": ";".join(labels),
                "mixed_label": len(labels) > 1, "cross_source": len(sources) > 1,
            }
            writer.writerow(metadata)
            for i in group:
                group_info[i] = metadata
            if len(group) > 1:
                multi += 1
                affected += len(group)
            if metadata["mixed_label"]:
                mixed += 1
            if metadata["cross_source"]:
                cross += 1

    with (partial / "group_manifest.csv").open("w", newline="", encoding="utf-8") as f:
        fields = FIELD_NAMES + ["group_id", "group_size", "mixed_label", "cross_source"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for i, r in enumerate(records):
            detail = group_info[i]
            row = dict(zip(FIELD_NAMES, [
                i, r.source, r.bucket, r.source_label, r.candidate_label,
                r.relative_path, digests[i], *dimensions[i],
                *[f"{v:016x}" for v in prior_hashes[i]],
            ]))
            row.update(group_id=detail["group_id"], group_size=detail["size"],
                       mixed_label=detail["mixed_label"], cross_source=detail["cross_source"])
            writer.writerow(row)

    summary = {
        "status": "audit_complete",
        "source_counts": dict(source_counts),
        "total_images": len(records),
        "hamming_threshold": args.threshold,
        "strong_threshold": min(4, args.threshold),
        "pair_statistics": {key: pair_stats[key] for key in [
            "candidate_comparisons", "matched_pairs", "exact", "strong", "possible",
            "cross_source_pairs", "cross_label_pairs", "cross_source_cross_label_pairs",
        ]},
        "all_similarity_groups": len(ordered_groups),
        "multi_image_groups": multi,
        "affected_images": affected,
        "mixed_label_groups": mixed,
        "cross_source_groups": cross,
        "largest_group": max_size,
        "images_deleted": 0,
        "training_splits_created": 0,
        "elapsed_seconds": round(time.monotonic() - started, 1),
        "limitations": [
            "Perceptual-hash matches are similarity candidates, not proof of duplicates or correct labels.",
            "Each original hash is searched against four rotations of prior images; cropping or heavy edits can be missed.",
            "Threshold 7 and four 16-bit bands provide a complete candidate search within the indexed Hamming radius; perceptual similarity itself is heuristic.",
            "Transitive groups may include false-positive links. Review mixed-label and unusually large groups before splitting.",
            "V1 raw reference images are not modified. Source provenance and V1 split membership must still be respected when creating V2 splits.",
        ],
    }
    (partial / "similarity_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    if target.exists():
        raise FileExistsError(f"Output already exists: {target}")
    partial.rename(target)
    print("\nSIMILARITY AUDIT SUMMARY")
    print("=" * 60)
    print(json.dumps(summary, indent=2))
    print(f"Reports: {target}")
    print("Audit only. No source images were modified or removed.")


if __name__ == "__main__":
    try:
        run()
    except (OSError, ValueError, RuntimeError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        print("Any partial results are incomplete and must not be used for training.", file=sys.stderr)
        raise SystemExit(1)
