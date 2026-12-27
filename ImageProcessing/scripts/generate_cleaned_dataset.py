
import argparse
import csv
import hashlib
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = ROOT_DIR / "datasets"
RAW_DIR = DATASET_DIR / "raw"
CLEANED_DIR = DATASET_DIR / "cleaned"

REPORT_DIR = ROOT_DIR / "reports"
REVIEW_DIR = REPORT_DIR / "reviews"

MANIFEST_FILE = REPORT_DIR / "dataset_manifest.csv"
CANDIDATE_FILE = REPORT_DIR / "duplicate_candidates.csv"
REVIEW_FILE = REVIEW_DIR / "duplicate_reviews.csv"

CONFLICT_FILE = REVIEW_DIR / "review_conflicts.csv"
RESOLUTION_FILE = REVIEW_DIR / "conflict_resolutions.csv"

CLEANED_MANIFEST = REPORT_DIR / "cleaned_manifest.csv"
EXCLUDED_MANIFEST = REPORT_DIR / "excluded_manifest.csv"
CLEANING_REPORT = REPORT_DIR / "cleaning_report.json"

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

TARGET_PER_CLASS = 150

DECISIONS = {
    "keep_a": ("keep", "exclude"),
    "keep_b": ("exclude", "keep"),
    "keep_both": ("keep", "keep"),
    "exclude_both": ("exclude", "exclude"),
}


# ============================================================
# FILE UTILITIES
# ============================================================

def read_csv(path):

    if not path.is_file():
        raise FileNotFoundError(path)

    with path.open(
        "r", newline="", encoding="utf-8-sig"
    ) as file:

        reader = csv.DictReader(file)

        return list(reader), list(reader.fieldnames or [])


def write_csv(path, rows, fields):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = path.with_suffix(".tmp")

    with temporary_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields,
        )

        writer.writeheader()
        writer.writerows(rows)

    temporary_path.replace(path)


def write_json(path, data):

    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(data, indent=4),
        encoding="utf-8",
    )

    temporary_path.replace(path)


def calculate_sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def pair_key(row):

    return tuple(sorted((
        row["image_a"],
        row["image_b"],
    )))


# ============================================================
# VALIDATION
# ============================================================

def validate_manifest(records):

    manifest = {}

    for row in records:

        relative_path = row["relative_path"]
        class_label = row["class_label"]

        if relative_path in manifest:
            raise ValueError(
                f"Duplicate manifest path: {relative_path}"
            )

        if class_label not in CLASSES:
            raise ValueError(
                f"Unsupported class: {class_label}"
            )

        path = (
            ROOT_DIR / relative_path
        ).resolve()

        if not path.is_relative_to(
            RAW_DIR.resolve()
        ):
            raise ValueError(
                f"Invalid raw path: {relative_path}"
            )

        if path.parent.name != class_label:
            raise ValueError(
                f"Class mismatch: {relative_path}"
            )

        if not path.is_file():
            raise FileNotFoundError(path)

        if calculate_sha256(path) != row["sha256"]:
            raise ValueError(
                f"SHA-256 mismatch: {relative_path}"
            )

        manifest[relative_path] = row

    return manifest


def validate_reviews(candidates, reviews, manifest):

    candidate_map = {}
    review_map = {}

    for row in candidates:

        key = pair_key(row)

        if key in candidate_map:
            raise ValueError(
                f"Duplicate candidate pair: {key}"
            )

        if key[0] == key[1]:
            raise ValueError(
                f"Self-matching candidate: {key}"
            )

        for path in key:

            if path not in manifest:
                raise ValueError(
                    f"Unknown candidate image: {path}"
                )

        candidate_map[key] = row

    for row in reviews:

        key = pair_key(row)

        if key in review_map:
            raise ValueError(
                f"Duplicate review: {key}"
            )

        if key not in candidate_map:
            raise ValueError(
                f"Review has no matching candidate: {key}"
            )

        if row["decision"] not in DECISIONS:
            raise ValueError(
                f"Invalid decision: {row['decision']}"
            )

        for side in ("a", "b"):

            path = row[f"image_{side}"]

            if (
                row[f"class_{side}"]
                != manifest[path]["class_label"]
            ):
                raise ValueError(
                    f"Review class mismatch: {path}"
                )

        review_map[key] = row

    pending = set(candidate_map) - set(review_map)

    if pending:
        raise ValueError(
            f"{len(pending)} candidate pairs remain unreviewed."
        )

    return review_map


# ============================================================
# REVIEW RECONCILIATION
# ============================================================

def collect_votes(reviews):

    votes = defaultdict(Counter)

    for row in reviews.values():

        action_a, action_b = DECISIONS[
            row["decision"]
        ]

        votes[row["image_a"]][action_a] += 1
        votes[row["image_b"]][action_b] += 1

    return votes


def identify_conflicts(votes, manifest):

    conflicts = []

    for path, counts in sorted(votes.items()):

        if counts["keep"] and counts["exclude"]:

            record = manifest[path]

            conflicts.append({
                "relative_path": path,
                "class_label": record["class_label"],
                "source_name": record["source_name"],
                "source_group": record["source_group"],
                "keep_votes": counts["keep"],
                "exclude_votes": counts["exclude"],
            })

    return conflicts


def load_resolutions(conflicts):

    if not RESOLUTION_FILE.exists():
        return {}

    rows, _ = read_csv(RESOLUTION_FILE)

    conflict_paths = {
        row["relative_path"]
        for row in conflicts
    }

    resolutions = {}

    for row in rows:

        path = row["relative_path"]

        if path not in conflict_paths:
            raise ValueError(
                f"Unknown conflict resolution: {path}"
            )

        if path in resolutions:
            raise ValueError(
                f"Duplicate resolution: {path}"
            )

        decision = row["final_decision"].strip().lower()

        if not decision:
            continue

        if decision not in {"keep", "exclude"}:
            raise ValueError(
                f"Invalid resolution for {path}"
            )

        resolutions[path] = decision

    return resolutions


def create_resolution_template(conflicts):

    if RESOLUTION_FILE.exists():
        return

    rows = []

    for conflict in conflicts:

        rows.append({
            **conflict,
            "final_decision": "",
            "notes": "",
        })

    write_csv(
        RESOLUTION_FILE,
        rows,
        [
            "relative_path",
            "class_label",
            "source_name",
            "source_group",
            "keep_votes",
            "exclude_votes",
            "final_decision",
            "notes",
        ],
    )


def determine_exclusions(votes, resolutions):

    excluded = {}

    for path, counts in votes.items():

        if counts["keep"] and counts["exclude"]:

            if resolutions[path] == "exclude":
                excluded[path] = "manual_conflict_resolution"

        elif counts["exclude"]:

            excluded[path] = "duplicate_review"

    return excluded


def find_retained_duplicate_pairs(reviews, excluded):

    unresolved = []

    for row in reviews.values():

        # Keep-both pairs are not confirmed duplicates.
        if row["decision"] not in {"keep_a", "keep_b"}:
            continue

        if (
            row["image_a"] not in excluded
            and row["image_b"] not in excluded
        ):
            unresolved.append(row)

    return unresolved


# ============================================================
# CLEANED DATASET GENERATION
# ============================================================

def generate_dataset(manifest, fields, excluded):

    # Prevent accidentally mixing old and new cleaned datasets.
    if CLEANED_DIR.exists() and any(
        CLEANED_DIR.iterdir()
    ):
        raise ValueError(
            "Cleaned directory is not empty. "
            "Back up or rename it before rebuilding."
        )

    staging_dir = DATASET_DIR / "cleaned_staging"

    if staging_dir.exists():
        raise ValueError(
            f"Existing staging directory: {staging_dir}"
        )

    staging_dir.mkdir(parents=True)

    retained_rows = []
    excluded_rows = []

    destinations = set()

    try:

        for class_label in CLASSES:

            (staging_dir / class_label).mkdir()

        for relative_path, record in manifest.items():

            if relative_path in excluded:

                excluded_rows.append({
                    **record,
                    "exclusion_reason": excluded[relative_path],
                })

                continue

            source = ROOT_DIR / relative_path

            class_label = record["class_label"]

            destination = (
                staging_dir
                / class_label
                / source.name
            )

            if destination in destinations:
                raise ValueError(
                    f"Destination collision: {destination}"
                )

            destinations.add(destination)

            shutil.copy2(source, destination)

            if (
                calculate_sha256(destination)
                != record["sha256"]
            ):
                raise ValueError(
                    f"Copied image verification failed: "
                    f"{destination}"
                )

            cleaned_path = (
                CLEANED_DIR
                / class_label
                / source.name
            )

            retained_rows.append({
                **record,
                "relative_path": cleaned_path.relative_to(
                    ROOT_DIR
                ).as_posix(),
                "raw_relative_path": relative_path,
            })

        if CLEANED_DIR.exists():
            CLEANED_DIR.rmdir()

        staging_dir.rename(CLEANED_DIR)

    except Exception:

        if staging_dir.exists():
            shutil.rmtree(staging_dir)

        raise

    write_csv(
        CLEANED_MANIFEST,
        retained_rows,
        fields + ["raw_relative_path"],
    )

    write_csv(
        EXCLUDED_MANIFEST,
        excluded_rows,
        fields + ["exclusion_reason"],
    )

    return retained_rows, excluded_rows


# ============================================================
# MAIN
# ============================================================

def main():

    parser = argparse.ArgumentParser(
        description="NutriGoa cleaned dataset generator"
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Generate cleaned dataset after reconciliation",
    )

    args = parser.parse_args()

    print("\nNutriGoa Dataset Cleaning")
    print("=" * 60)

    records, fields = read_csv(MANIFEST_FILE)
    candidates, _ = read_csv(CANDIDATE_FILE)
    reviews, _ = read_csv(REVIEW_FILE)

    manifest = validate_manifest(records)

    review_map = validate_reviews(
        candidates,
        reviews,
        manifest,
    )

    votes = collect_votes(review_map)

    conflicts = identify_conflicts(
        votes,
        manifest,
    )

    write_csv(
        CONFLICT_FILE,
        conflicts,
        [
            "relative_path",
            "class_label",
            "source_name",
            "source_group",
            "keep_votes",
            "exclude_votes",
        ],
    )

    if conflicts:
        create_resolution_template(conflicts)

    resolutions = load_resolutions(conflicts)

    unresolved_count = (
        len(conflicts) - len(resolutions)
    )

    keep_only = sum(
        counts["keep"] > 0
        and counts["exclude"] == 0
        for counts in votes.values()
    )

    exclude_only = sum(
        counts["exclude"] > 0
        and counts["keep"] == 0
        for counts in votes.values()
    )

    print(f"Original images: {len(manifest)}")
    print(f"Candidate pairs: {len(candidates)}")
    print(f"Reviewed pairs: {len(review_map)}")
    print(f"Images involved in reviews: {len(votes)}")
    print(f"Images not flagged: {len(manifest) - len(votes)}")

    print("\nDecision Reconciliation")
    print("=" * 60)

    print(f"Keep-only images: {keep_only}")
    print(f"Exclude-only images: {exclude_only}")
    print(f"Conflicting images: {len(conflicts)}")
    print(f"Resolved conflicts: {len(resolutions)}")
    print(f"Unresolved conflicts: {unresolved_count}")

    if unresolved_count:

        print("\nManual reconciliation required.")
        print(f"Conflict report: {CONFLICT_FILE}")
        print(f"Resolution file: {RESOLUTION_FILE}")
        print("No dataset images modified.")

        return

    excluded = determine_exclusions(
        votes,
        resolutions,
    )

    remaining_duplicates = find_retained_duplicate_pairs(
        review_map,
        excluded,
    )

    if remaining_duplicates:

        report_path = (
            REVIEW_DIR / "retained_duplicate_pairs.csv"
        )

        write_csv(
            report_path,
            remaining_duplicates,
            list(remaining_duplicates[0]),
        )

        print(
            "\nConfirmed duplicate pairs still retained: "
            f"{len(remaining_duplicates)}"
        )

        print(f"Review report: {report_path}")
        print("Revise conflict resolutions or pair decisions.")
        print("No dataset images modified.")

        return

    retained = [
        row
        for path, row in manifest.items()
        if path not in excluded
    ]

    original_counts = Counter(
        row["class_label"]
        for row in records
    )

    cleaned_counts = Counter(
        row["class_label"]
        for row in retained
    )

    class_statistics = {}

    print("\nDataset Distribution")
    print("=" * 60)

    print(
        f"{'Class':<20}"
        f"{'Raw':>8}"
        f"{'Cleaned':>10}"
        f"{'Excluded':>10}"
        f"{'Needed':>8}"
    )

    for class_label in CLASSES:

        original = original_counts[class_label]
        cleaned = cleaned_counts[class_label]

        removed = original - cleaned

        needed = max(
            0,
            TARGET_PER_CLASS - cleaned,
        )

        class_statistics[class_label] = {
            "original": original,
            "cleaned": cleaned,
            "excluded": removed,
            "additional_required": needed,
        }

        print(
            f"{class_label:<20}"
            f"{original:>8}"
            f"{cleaned:>10}"
            f"{removed:>10}"
            f"{needed:>8}"
        )

    print("-" * 60)

    print(f"Total original images: {len(records)}")
    print(f"Unique exclusions: {len(excluded)}")
    print(f"Retained images: {len(retained)}")

    if not args.apply:

        print("\nDRY RUN ONLY")
        print("No dataset images modified.")
        print("Use --apply after reviewing the results.")

        return

    retained_rows, excluded_rows = generate_dataset(
        manifest,
        fields,
        excluded,
    )

    report = {
        "original_images": len(records),
        "candidate_pairs": len(candidates),
        "reviewed_pairs": len(review_map),
        "conflicting_images": len(conflicts),
        "resolved_conflicts": len(resolutions),
        "excluded_images": len(excluded_rows),
        "cleaned_images": len(retained_rows),
        "raw_images_deleted": 0,
        "class_statistics": class_statistics,
        "additional_images_required": sum(
            row["additional_required"]
            for row in class_statistics.values()
        ),
    }

    write_json(CLEANING_REPORT, report)

    print("\nCleaned dataset generated successfully.")
    print(f"Cleaned dataset: {CLEANED_DIR}")
    print(f"Cleaned manifest: {CLEANED_MANIFEST}")
    print(f"Excluded manifest: {EXCLUDED_MANIFEST}")
    print(f"Cleaning report: {CLEANING_REPORT}")
    print("Original images deleted: 0")


if __name__ == "__main__":
    main()
