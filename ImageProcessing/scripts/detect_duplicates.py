
import argparse
import csv
import hashlib
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import imagehash
from PIL import Image, ImageOps
from tqdm import tqdm


# Project paths
ROOT_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT_DIR / "datasets" / "raw"
REPORT_DIR = ROOT_DIR / "reports"

MANIFEST_PATH = REPORT_DIR / "dataset_manifest.csv"

HASH_REPORT = REPORT_DIR / "perceptual_hashes.csv"
DUPLICATE_REPORT = REPORT_DIR / "duplicate_candidates.csv"
INTEGRITY_REPORT = REPORT_DIR / "dataset_integrity.json"

SUPPORTED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
}

HASH_SIZE = 8
STRONG_THRESHOLD = 4
DEFAULT_THRESHOLD = 8

ROTATIONS = (0, 90, 180, 270)

CLASSES = (
    "chapati",
    "dosa",
    "goan_fish_curry",
    "idli",
    "poha",
    "rice",
    "sol_kadhi",
    "upma",
)


def calculate_sha256(path):
    """Calculate the exact file hash."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_manifest():
    """Load dataset metadata."""

    if not MANIFEST_PATH.is_file():
        raise FileNotFoundError(MANIFEST_PATH)

    with MANIFEST_PATH.open(
        "r", newline="", encoding="utf-8"
    ) as file:

        reader = csv.DictReader(file)

        required_fields = {
            "relative_path",
            "class_label",
            "source_name",
            "source_group",
            "sha256",
            "width",
            "height",
        }

        missing = required_fields - set(
            reader.fieldnames or []
        )

        if missing:
            raise ValueError(
                f"Missing manifest fields: {sorted(missing)}"
            )

        return list(reader)


def save_csv(path, records, fields):
    """Write a CSV report."""

    temporary_path = path.with_suffix(".tmp")

    with temporary_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields,
        )

        writer.writeheader()
        writer.writerows(records)

    temporary_path.replace(path)


def generate_hashes(image):
    """Generate perceptual hashes at four orientations."""

    hashes = {}

    for angle in ROTATIONS:

        rotated = (
            image
            if angle == 0
            else image.rotate(angle, expand=True)
        )

        perceptual_hash = imagehash.phash(
            rotated,
            hash_size=HASH_SIZE,
        )

        hashes[angle] = int(
            str(perceptual_hash), 16
        )

    return hashes


def validate_dataset(records):
    """Validate manifest entries and generate image hashes."""

    valid_images = []
    issues = []
    stats = Counter()

    seen_paths = set()
    manifest_paths = set()

    for record in tqdm(
        records,
        desc="Validating and hashing",
        unit="image",
    ):

        relative_path = record["relative_path"]
        class_label = record["class_label"]

        image_path = (
            ROOT_DIR / relative_path
        ).resolve()

        # Prevent paths outside the raw dataset.
        if not image_path.is_relative_to(
            RAW_DIR.resolve()
        ):
            issues.append({
                "path": relative_path,
                "issue": "path_outside_raw_dataset",
            })

            stats["invalid_paths"] += 1
            continue

        manifest_paths.add(image_path)

        if image_path in seen_paths:
            issues.append({
                "path": relative_path,
                "issue": "duplicate_manifest_path",
            })

            stats["duplicate_manifest_paths"] += 1
            continue

        seen_paths.add(image_path)

        if (
            class_label not in CLASSES
            or image_path.parent.name != class_label
        ):
            issues.append({
                "path": relative_path,
                "issue": "class_directory_mismatch",
            })

            stats["class_mismatches"] += 1
            continue

        if not image_path.is_file():
            issues.append({
                "path": relative_path,
                "issue": "missing_file",
            })

            stats["missing_files"] += 1
            continue

        try:

            actual_hash = calculate_sha256(
                image_path
            )

            if actual_hash != record["sha256"]:

                issues.append({
                    "path": relative_path,
                    "issue": "sha256_mismatch",
                })

                stats["hash_mismatches"] += 1
                continue

            with Image.open(image_path) as image:
                image.verify()

            with Image.open(image_path) as image:

                image.load()

                expected_width = int(record["width"])
                expected_height = int(record["height"])

                if image.size != (
                    expected_width,
                    expected_height,
                ):
                    issues.append({
                        "path": relative_path,
                        "issue": "dimension_mismatch",
                    })

                    stats["dimension_mismatches"] += 1
                    continue

                image = ImageOps.exif_transpose(
                    image
                ).convert("RGB")

                hashes = generate_hashes(image)

            valid_images.append({
                "relative_path": relative_path,
                "class_label": class_label,
                "source_name": record["source_name"],
                "source_group": record["source_group"],
                "original_split": record.get(
                    "original_split", ""
                ),
                "sha256": actual_hash,
                "hashes": hashes,
            })

            stats["valid_images"] += 1

        except (OSError, ValueError) as error:

            issues.append({
                "path": relative_path,
                "issue": "invalid_image",
                "details": str(error),
            })

            stats["invalid_images"] += 1

    # Detect raw images missing from the manifest.
    for path in RAW_DIR.rglob("*"):

        if (
            path.is_file()
            and path.suffix.lower()
            in SUPPORTED_EXTENSIONS
        ):

            if path.resolve() not in manifest_paths:

                issues.append({
                    "path": path.relative_to(
                        ROOT_DIR
                    ).as_posix(),
                    "issue": "untracked_raw_image",
                })

                stats["untracked_raw_images"] += 1

    return valid_images, issues, stats


def minimum_hash_distance(image_a, image_b):
    """Find the closest match across image orientations."""

    best_distance = 65
    best_angle_a = 0
    best_angle_b = 0

    for angle_a, hash_a in image_a["hashes"].items():

        for angle_b, hash_b in image_b["hashes"].items():

            distance = (
                hash_a ^ hash_b
            ).bit_count()

            if distance < best_distance:

                best_distance = distance
                best_angle_a = angle_a
                best_angle_b = angle_b

            if best_distance == 0:
                return (
                    best_distance,
                    best_angle_a,
                    best_angle_b,
                )

    return (
        best_distance,
        best_angle_a,
        best_angle_b,
    )


def detect_duplicates(images, threshold):
    """Identify suspected duplicate image pairs."""

    candidates = []
    stats = Counter()

    total_pairs = (
        len(images) * (len(images) - 1)
    ) // 2

    for image_a, image_b in tqdm(
        combinations(images, 2),
        total=total_pairs,
        desc="Comparing image pairs",
        unit="pair",
    ):

        stats["compared_pairs"] += 1

        exact_match = (
            image_a["sha256"] == image_b["sha256"]
        )

        distance, angle_a, angle_b = (
            minimum_hash_distance(image_a, image_b)
        )

        if not exact_match and distance > threshold:
            continue

        same_class = (
            image_a["class_label"]
            == image_b["class_label"]
        )

        same_source = (
            image_a["source_name"]
            == image_b["source_name"]
        )

        same_group = (
            bool(image_a["source_group"])
            and image_a["source_group"]
            == image_b["source_group"]
        )

        if exact_match:
            match_type = "exact"
        elif distance <= STRONG_THRESHOLD:
            match_type = "strong"
        else:
            match_type = "possible"

        stats[f"{match_type}_matches"] += 1

        if same_class:
            stats["same_class_matches"] += 1
        else:
            stats["cross_class_matches"] += 1

        if not same_source:
            stats["cross_source_matches"] += 1

        if same_group:
            stats["same_group_matches"] += 1

        candidates.append({
            "image_a": image_a["relative_path"],
            "image_b": image_b["relative_path"],
            "class_a": image_a["class_label"],
            "class_b": image_b["class_label"],
            "source_a": image_a["source_name"],
            "source_b": image_b["source_name"],
            "group_a": image_a["source_group"],
            "group_b": image_b["source_group"],
            "split_a": image_a["original_split"],
            "split_b": image_b["original_split"],
            "hamming_distance": distance,
            "rotation_a": angle_a,
            "rotation_b": angle_b,
            "match_type": match_type,
            "exact_match": exact_match,
            "label_conflict_candidate": not same_class,
            "same_source": same_source,
            "same_group": same_group,
            "review_status": "pending",
            "review_notes": "",
        })

    # Prioritize potential label conflicts.
    candidates.sort(
        key=lambda item: (
            not item["label_conflict_candidate"],
            not item["exact_match"],
            item["hamming_distance"],
            item["image_a"],
            item["image_b"],
        )
    )

    return candidates, stats


def write_reports(
    records,
    images,
    issues,
    integrity_stats,
    candidates,
    duplicate_stats,
    threshold,
):

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    hash_records = []

    for image in images:

        hash_records.append({
            "relative_path": image["relative_path"],
            "class_label": image["class_label"],
            "source_name": image["source_name"],
            "source_group": image["source_group"],
            "sha256": image["sha256"],
            "phash_0": f"{image['hashes'][0]:016x}",
            "phash_90": f"{image['hashes'][90]:016x}",
            "phash_180": f"{image['hashes'][180]:016x}",
            "phash_270": f"{image['hashes'][270]:016x}",
        })

    save_csv(
        HASH_REPORT,
        hash_records,
        [
            "relative_path",
            "class_label",
            "source_name",
            "source_group",
            "sha256",
            "phash_0",
            "phash_90",
            "phash_180",
            "phash_270",
        ],
    )

    save_csv(
        DUPLICATE_REPORT,
        candidates,
        [
            "image_a",
            "image_b",
            "class_a",
            "class_b",
            "source_a",
            "source_b",
            "group_a",
            "group_b",
            "split_a",
            "split_b",
            "hamming_distance",
            "rotation_a",
            "rotation_b",
            "match_type",
            "exact_match",
            "label_conflict_candidate",
            "same_source",
            "same_group",
            "review_status",
            "review_notes",
        ],
    )

    class_counts = Counter(
        image["class_label"]
        for image in images
    )

    source_counts = Counter(
        image["source_name"]
        for image in images
    )

    affected_images = {
        candidate[field]
        for candidate in candidates
        for field in ("image_a", "image_b")
    }

    report = {
        "manifest_records": len(records),
        "valid_images": len(images),
        "integrity_passed": not issues,
        "integrity_issue_count": len(issues),
        "integrity_statistics": dict(integrity_stats),
        "integrity_issues": issues,
        "class_counts": {
            label: class_counts[label]
            for label in CLASSES
        },
        "source_counts": dict(source_counts),
        "hash_size_bits": HASH_SIZE ** 2,
        "rotations": list(ROTATIONS),
        "strong_threshold": STRONG_THRESHOLD,
        "matching_threshold": threshold,
        "duplicate_candidate_pairs": len(candidates),
        "affected_unique_images": len(affected_images),
        "duplicate_statistics": dict(duplicate_stats),
        "images_deleted": 0,
    }

    temporary_path = INTEGRITY_REPORT.with_suffix(
        ".tmp"
    )

    temporary_path.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8",
    )

    temporary_path.replace(INTEGRITY_REPORT)

    return report


def main():

    parser = argparse.ArgumentParser(
        description="NutriGoa dataset duplicate detection"
    )

    parser.add_argument(
        "--threshold",
        type=int,
        default=DEFAULT_THRESHOLD,
        help="Maximum pHash Hamming distance",
    )

    args = parser.parse_args()

    if not STRONG_THRESHOLD <= args.threshold <= 64:
        parser.error("Threshold must be between 4 and 64")

    # Protect completed manual reviews from being overwritten.
    if DUPLICATE_REPORT.exists():

        with DUPLICATE_REPORT.open(
            "r", newline="", encoding="utf-8"
        ) as file:

            if any(
                row.get("review_status", "pending")
                != "pending"
                or row.get("review_notes", "").strip()
                for row in csv.DictReader(file)
            ):
                raise SystemExit(
                    "Existing review decisions found. "
                    "Back up duplicate_candidates.csv "
                    "before generating a new report."
                )

    print("\nNutriGoa Dataset Duplicate Detection")
    print("=" * 60)

    records = load_manifest()

    print(f"Manifest records: {len(records)}")
    print(f"Hash size: {HASH_SIZE ** 2} bits")
    print(f"Matching threshold: {args.threshold}")
    print(f"Rotations: {ROTATIONS}\n")

    images, issues, integrity_stats = (
        validate_dataset(records)
    )

    candidates, duplicate_stats = detect_duplicates(
        images,
        args.threshold,
    )

    report = write_reports(
        records,
        images,
        issues,
        integrity_stats,
        candidates,
        duplicate_stats,
        args.threshold,
    )

    print("\nDataset Integrity")
    print("=" * 60)

    print(f"Manifest records: {len(records)}")
    print(f"Valid images: {len(images)}")
    print(f"Integrity issues: {len(issues)}")

    print("\nDuplicate Detection")
    print("=" * 60)

    for name in (
        "compared_pairs",
        "exact_matches",
        "strong_matches",
        "possible_matches",
        "same_class_matches",
        "cross_class_matches",
        "cross_source_matches",
        "same_group_matches",
    ):
        print(f"{name:<30}: {duplicate_stats[name]}")

    print(f"Candidate pairs: {len(candidates)}")

    print(
        "Affected unique images: "
        f"{report['affected_unique_images']}"
    )

    print("\nGenerated Reports")
    print("=" * 60)

    print(HASH_REPORT)
    print(DUPLICATE_REPORT)
    print(INTEGRITY_REPORT)

    print("\nImages deleted: 0")
    print("Manual review required.")

    if issues:
        print("WARNING: Dataset integrity issues found.")
        raise SystemExit(1)

    print("Dataset integrity verification passed.")


if __name__ == "__main__":
    main()
