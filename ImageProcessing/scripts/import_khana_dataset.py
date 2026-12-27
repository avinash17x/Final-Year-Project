"""Stage selected Khana images without changing NutriGoa V1.

Khana uses extensionless image files. Identify their formats from content,
not filenames. Stream the archive; never extract archive paths directly.

Usage from ImageProcessing:
    python scripts/import_khana_dataset.py --apply

Without --apply, audit image signatures and counts only (no files written).
The output is a staging area, NOT a training/validation/test dataset.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import shutil
import sys
import tarfile
import warnings
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path, PurePosixPath

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE_URL = "https://khana.omkarprabhu.in/"
DIRECT = {
    "chapati": "chapati",
    "idli": "idli",
    "poha": "poha",
    "solkadhi": "sol_kadhi",
}
REVIEW = {
    "masala dosa": "masala_dosa",
    "neer dosa": "neer_dosa",
    "rava dosa": "rava_dosa",
    "set dosa": "set_dosa",
    "fish curry": "fish_curry",
}
NEGATIVE = {
    "chicken pizza": "chicken_pizza",
    "margherita pizza": "margherita_pizza",
    "paneer pizza": "paneer_pizza",
    "pepperoni pizza": "pepperoni_pizza",
    "grilled sandwich": "grilled_sandwich",
    "vada pav": "vada_pav",
    "samosa": "samosa",
}
SELECTED = {
    **{k: ("positive_candidates", v) for k, v in DIRECT.items()},
    **{k: ("review_candidates", v) for k, v in REVIEW.items()},
    **{k: ("negative_candidates", v) for k, v in NEGATIVE.items()},
}
SUFFIX = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MAX_FILE_BYTES = 25 * 1024**2
MAX_PIXELS = 40_000_000
MIN_FREE_BYTES = 512 * 1024**2
FIELDS = [
    "source_name", "source_url", "archive_member", "source_label",
    "bucket", "candidate_label", "relative_path", "sha256",
    "format", "width", "height", "bytes", "status", "reason",
]


def image_format(header: bytes) -> str | None:
    if header.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "WEBP"
    return None


def valid_path(member_name: str, known_classes: set[str]):
    # Use the source name only as metadata; never as an output filepath.
    path = PurePosixPath(member_name)
    parts = path.parts
    if (
        path.is_absolute()
        or len(parts) < 3
        or parts[0] != "khana"
        or parts[1] not in known_classes
        or "\\" in member_name
        or any(p.startswith(".") or p == "__MACOSX" for p in parts)
    ):
        return None
    return parts[1]


def validate_image(data: bytes, expected_format: str) -> tuple[int, int]:
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(data)) as img:
            if img.format != expected_format:
                raise ValueError("image format does not match signature")
            if getattr(img, "n_frames", 1) != 1:
                raise ValueError("animated or multi-frame image")
            w, h = img.size
            if w < 1 or h < 1 or w * h > MAX_PIXELS:
                raise ValueError("invalid or excessive image dimensions")
            img.verify()
        # verify() alone does not always catch truncated pixel data.
        with Image.open(io.BytesIO(data)) as img:
            img.load()
    return w, h


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path,
                        default=ROOT / "datasets/downloads/khana/dataset.tar.gz")
    parser.add_argument("--labels", type=Path,
                        default=ROOT / "datasets/downloads/khana/labels.txt")
    parser.add_argument("--output", type=Path,
                        default=ROOT / "datasets/v2/khana_staging")
    parser.add_argument("--apply", action="store_true",
                        help="Write the selected staging dataset")
    args = parser.parse_args()

    archive = args.archive.resolve()
    if not archive.is_file():
        raise FileNotFoundError(archive)
    known = {line.strip() for line in args.labels.read_text(
        encoding="utf-8-sig").splitlines() if line.strip()}
    missing = set(SELECTED) - known
    if missing:
        raise ValueError(f"Selected class names missing from labels.txt: {sorted(missing)}")

    output = args.output.resolve()
    partial = output.with_name(output.name + ".partial")
    counts = Counter()
    sizes = Counter()
    staged = Counter()
    duplicates = Counter()
    invalid = Counter()
    all_formats = Counter()
    stats = Counter()
    hash_labels = defaultdict(set)

    if args.apply:
        if output.exists() or partial.exists():
            raise FileExistsError(
                f"Output already exists: {output} or {partial}. "
                "No existing files will be overwritten."
            )
        partial.mkdir(parents=True)
        for bucket, label in SELECTED.values():
            (partial / bucket / label).mkdir(parents=True, exist_ok=True)

    print(f"Archive: {archive}", flush=True)
    print(f"Mode: {'STAGING' if args.apply else 'READ-ONLY AUDIT'}", flush=True)
    print(f"Classes listed: {len(known)} | Selected: {len(SELECTED)}", flush=True)

    with ExitStack() as stack:
        writer = None
        if args.apply:
            stream = stack.enter_context((partial / "manifest.csv").open(
                "w", encoding="utf-8", newline=""))
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()

        tar = stack.enter_context(tarfile.open(archive, "r|gz"))
        for member in tar:
            stats["members_scanned"] += 1
            if stats["members_scanned"] % 20000 == 0:
                print(
                    f"Scanned {stats['members_scanned']:,} members | "
                    f"Image signatures {sum(counts.values()):,} | "
                    f"Staged {sum(staged.values()):,}", flush=True
                )
            if not member.isfile():
                continue
            label = valid_path(member.name, known)
            if label is None:
                stats["metadata_or_other_path_skipped"] += 1
                continue

            selected = label in SELECTED
            row = None
            if selected and writer is not None:
                bucket, candidate = SELECTED[label]
                row = dict.fromkeys(FIELDS, "")
                row.update(
                    source_name="khana",
                    source_url=SOURCE_URL,
                    archive_member=member.name,
                    source_label=label,
                    bucket=bucket,
                    candidate_label=candidate,
                    bytes=member.size,
                )

            extracted = tar.extractfile(member)
            if extracted is None:
                raise RuntimeError(f"Unable to read regular member {member.name!r}")
            with extracted as stream:
                header = stream.read(16)
                fmt = image_format(header)
                if fmt is None:
                    stats["unknown_image_signature"] += 1
                    if row is not None:
                        invalid[label] += 1
                        row.update(status="invalid", reason="unrecognized_image_signature")
                        writer.writerow(row)
                    continue

                counts[label] += 1
                sizes[label] += member.size
                all_formats[fmt] += 1
                if not selected or writer is None:
                    continue
                assert row is not None
                row["format"] = fmt
                if member.size > MAX_FILE_BYTES:
                    invalid[label] += 1
                    row.update(status="invalid", reason="file_exceeds_25_MiB")
                    writer.writerow(row)
                    continue
                data = header + stream.read()
                if len(data) != member.size:
                    raise RuntimeError(f"Truncated archive member: {member.name!r}")

            digest = hashlib.sha256(data).hexdigest()
            row["sha256"] = digest
            try:
                width, height = validate_image(data, fmt)
            except (OSError, ValueError, SyntaxError,
                    Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
                invalid[label] += 1
                row.update(status="invalid", reason=type(exc).__name__)
                writer.writerow(row)
                continue

            row.update(width=width, height=height)
            hash_labels[digest].add(label)
            bucket, candidate = SELECTED[label]
            relative = Path(bucket) / candidate / (digest + SUFFIX[fmt])
            destination = partial / relative
            row["relative_path"] = relative.as_posix()
            if destination.exists():
                duplicates[label] += 1
                row["status"] = "duplicate_within_label"
            else:
                if shutil.disk_usage(partial).free < len(data) + MIN_FREE_BYTES:
                    raise OSError("Insufficient free disk space. Partial staging has been preserved.")
                # Exclusive create: never overwrite an existing image.
                with destination.open("xb") as out:
                    out.write(data)
                staged[label] += 1
                row["status"] = "staged"
            writer.writerow(row)

    total = sum(counts.values())
    if total == 0:
        raise RuntimeError("No recognized image signatures found in the archive.")

    conflicts = {
        digest: sorted(labels) for digest, labels in hash_labels.items()
        if len(labels) > 1
    }
    class_rows = [
        {
            "source_label": label,
            "bucket": SELECTED[label][0] if label in SELECTED else "not_selected",
            "signature_count": counts[label],
            "source_bytes": sizes[label],
            "staged_unique": staged[label],
            "duplicates_within_label": duplicates[label],
            "invalid_selected": invalid[label],
        }
        for label in sorted(known)
    ]
    summary = {
        "source": SOURCE_URL,
        "archive_filename": archive.name,
        "mode": "staging" if args.apply else "audit",
        "members_scanned": stats["members_scanned"],
        "classes_listed": len(known),
        "classes_with_recognized_signatures": len(counts),
        "archive_image_signature_count": total,
        "formats": dict(all_formats),
        "selected_image_signature_count": sum(counts[label] for label in SELECTED),
        "selected_source_bytes": sum(sizes[label] for label in SELECTED),
        "staged_unique_within_label": sum(staged.values()),
        "within_label_exact_duplicates_skipped": sum(duplicates.values()),
        "invalid_selected": sum(invalid.values()),
        "cross_label_exact_hash_conflicts": len(conflicts),
        "selected_classes_without_images": sorted(
            label for label in SELECTED if (staged[label] if args.apply else counts[label]) == 0
        ),
        "ignored": dict(stats),
        "class_counts": class_rows,
        "limitations": [
            "Signature counts are not proof of successful image decoding.",
            "Selected files were decoded only in --apply mode.",
            "Exact duplicates within a source label are skipped; cross-label duplicates are reported, not resolved.",
            "No perceptual duplicate screening, semantic label verification, split assignment or V1 comparison performed.",
            "Staging only: review candidates and negative candidates must not be treated as verified training labels.",
        ],
    }

    if args.apply:
        with (partial / "class_counts.csv").open("w", encoding="utf-8", newline="") as f:
            cw = csv.DictWriter(f, fieldnames=list(class_rows[0]))
            cw.writeheader()
            cw.writerows(class_rows)
        with (partial / "cross_label_conflicts.csv").open("w", encoding="utf-8", newline="") as f:
            cw = csv.writer(f)
            cw.writerow(["sha256", "source_labels"])
            for digest, labels in sorted(conflicts.items()):
                cw.writerow([digest, ";".join(labels)])
        (partial / "summary.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        if output.exists():
            raise FileExistsError(f"Staging destination now exists: {output}")
        partial.rename(output)

    print("\nKHANA DATASET SUMMARY", flush=True)
    print("=" * 80)
    print(f"{'Source label':25} {'Signatures':>12} {'Staged':>10} {'Duplicates':>12} {'Invalid':>10}")
    for label in SELECTED:
        print(f"{label:25} {counts[label]:>12,} {staged[label]:>10,} "
              f"{duplicates[label]:>12,} {invalid[label]:>10,}")
    print("-" * 80)
    print(f"All recognized image signatures: {total:,}")
    print(f"Classes with images: {len(counts)} / {len(known)}")
    print(f"Formats: {dict(all_formats)}")
    print(f"Selected signatures: {summary['selected_image_signature_count']:,}")
    print(f"Selected source size: {summary['selected_source_bytes'] / 1024**3:.2f} GiB")
    print(f"Staged images: {sum(staged.values()):,}")
    print(f"Within-label duplicate images skipped: {sum(duplicates.values()):,}")
    print(f"Invalid selected entries: {sum(invalid.values()):,}")
    print(f"Cross-label exact hash conflicts: {len(conflicts)}")
    print(f"Selected classes without images: {summary['selected_classes_without_images']}")
    print(f"Output: {output if args.apply else 'none (read-only audit)'}")
    print("V1 folders and source archive were not modified.")
    print("Staging only; not approved training data.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, tarfile.TarError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        print("If staging was interrupted, any .partial folder is preserved.",
              file=sys.stderr)
        raise SystemExit(1)
