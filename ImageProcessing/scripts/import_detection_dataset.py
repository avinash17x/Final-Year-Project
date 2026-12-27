
import csv
import hashlib
import io
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image


ROOT_DIR = Path(__file__).resolve().parents[1]

SOURCE_DIR = (
    ROOT_DIR / "datasets" / "downloads" / "indianfoodnet30"
)

RAW_DIR = ROOT_DIR / "datasets" / "raw"
REPORT_DIR = ROOT_DIR / "reports"

MANIFEST_PATH = REPORT_DIR / "dataset_manifest.csv"

SOURCE_NAME = "indianfoodnet30_v1"

SOURCE_URL = (
    "https://universe.roboflow.com/"
    "indianfoodnet/indianfoodnet/dataset/1"
)

LICENSE = "CC BY 4.0 (listed; third-party rights unresolved)"

CLASS_MAPPING = {
    9: ("Dosa", "dosa"),
    15: ("Idli", "idli"),
    24: ("Poha", "poha"),
    29: ("WhiteRice", "rice"),
}

SPLITS = ("train", "valid", "test")

SUPPORTED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
}

MIN_CROP_SIZE = 64

BASE_FIELDS = [
    "filename",
    "relative_path",
    "class_label",
    "original_filename",
    "original_class",
    "original_split",
    "source_name",
    "source_url",
    "license",
    "sha256",
    "width",
    "height",
]

EXTRA_FIELDS = [
    "source_group",
    "annotation_index",
    "bbox_xyxy",
    "augmentation_status",
]


def long_path(path):
    """Support long absolute paths on Windows."""
    import os

    value = str(path.resolve())

    if os.name == "nt" and not value.startswith("\\\\?\\"):
        return "\\\\?\\" + value

    return value


def calculate_hash(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with open(long_path(path), "rb") as file:
        return calculate_hash(file.read())


def source_group(filename):
    """Remove the Roboflow-generated filename suffix."""
    stem = Path(filename).stem

    prefix = re.sub(
        r"\.rf\.[0-9a-fA-F]+$",
        "",
        stem,
    )

    return f"{SOURCE_NAME}:{prefix.casefold()}"


def load_manifest():
    if not MANIFEST_PATH.exists():
        return [], BASE_FIELDS + EXTRA_FIELDS

    with MANIFEST_PATH.open(
        "r", newline="", encoding="utf-8"
    ) as file:
        reader = csv.DictReader(file)
        records = list(reader)
        fields = list(reader.fieldnames or BASE_FIELDS)

    for field in BASE_FIELDS + EXTRA_FIELDS:
        if field not in fields:
            fields.append(field)

    # Preserve existing classification dataset records.
    for record in records:
        if not record.get("source_group"):
            name = record.get("original_filename", "")
            prefix = re.sub(
                r"\.rf\.[0-9a-fA-F]+$",
                "",
                Path(name).stem,
            )

            record["source_group"] = (
                f"{record.get('source_name', 'unknown')}:"
                f"{prefix.casefold()}"
            )

        if not record.get("augmentation_status"):
            record["augmentation_status"] = (
                "none_reported"
            )

    return records, fields


def save_manifest(records, fields):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    temporary_path = MANIFEST_PATH.with_suffix(".tmp")

    with temporary_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fields,
        )
        writer.writeheader()
        writer.writerows(records)

    temporary_path.replace(MANIFEST_PATH)


def parse_annotations(label_path, stats):
    annotations = []

    with open(
        long_path(label_path),
        "r",
        encoding="utf-8",
    ) as file:

        for index, line in enumerate(file):

            if not line.strip():
                continue

            parts = line.split()

            if len(parts) != 5:
                stats["invalid_annotations"] += 1
                continue

            try:
                class_id = int(parts[0])
                xc, yc, bw, bh = map(float, parts[1:])

            except ValueError:
                stats["invalid_annotations"] += 1
                continue

            values = (xc, yc, bw, bh)

            if (
                not all(math.isfinite(v) for v in values)
                or not 0 <= xc <= 1
                or not 0 <= yc <= 1
                or not 0 < bw <= 1
                or not 0 < bh <= 1
            ):
                stats["invalid_annotations"] += 1
                continue

            if class_id not in CLASS_MAPPING:
                continue

            annotations.append({
                "index": index,
                "class_id": class_id,
                "coordinates": values,
            })

    return annotations


def get_crop_box(coordinates, width, height):
    xc, yc, bw, bh = coordinates

    left = max(
        0, math.floor((xc - bw / 2) * width)
    )

    top = max(
        0, math.floor((yc - bh / 2) * height)
    )

    right = min(
        width, math.ceil((xc + bw / 2) * width)
    )

    bottom = min(
        height, math.ceil((yc + bh / 2) * height)
    )

    if (
        right - left < MIN_CROP_SIZE
        or bottom - top < MIN_CROP_SIZE
    ):
        return None

    return left, top, right, bottom


def crop_to_bytes(image, box):
    crop = image.crop(box).convert("RGB")

    buffer = io.BytesIO()

    crop.save(
        buffer,
        format="JPEG",
        quality=95,
        subsampling=0,
    )

    return buffer.getvalue(), crop.size


def collect_candidates(stats):
    candidates = defaultdict(list)
    group_splits = defaultdict(set)

    for split in SPLITS:

        image_dir = SOURCE_DIR / split / "images"
        label_dir = SOURCE_DIR / split / "labels"

        if not image_dir.is_dir():
            raise FileNotFoundError(image_dir)

        if not label_dir.is_dir():
            raise FileNotFoundError(label_dir)

        print(f"[SCANNING] {split}")

        for image_path in sorted(image_dir.iterdir()):

            if (
                not image_path.is_file()
                or image_path.suffix.lower()
                not in SUPPORTED_EXTENSIONS
            ):
                continue

            group = source_group(image_path.name)
            group_splits[group].add(split)

            label_path = (
                label_dir / f"{image_path.stem}.txt"
            )

            if not label_path.is_file():
                stats["missing_labels"] += 1
                continue

            annotations = parse_annotations(
                label_path, stats
            )

            if not annotations:
                continue

            for annotation in annotations:

                original_class, target_class = (
                    CLASS_MAPPING[annotation["class_id"]]
                )

                _, _, bw, bh = (
                    annotation["coordinates"]
                )

                candidate = {
                    "image_path": image_path,
                    "split": split,
                    "group": group,
                    "original_class": original_class,
                    "target_class": target_class,
                    "annotation_index": annotation["index"],
                    "coordinates": annotation["coordinates"],
                    "area": bw * bh,
                }

                candidates[
                    (group, target_class)
                ].append(candidate)

                stats["relevant_annotations"] += 1

    return candidates, group_splits


def import_dataset():
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    records, fields = load_manifest()

    stats = Counter()
    imported_counts = Counter()

    known_paths = {
        record["relative_path"]
        for record in records
    }

    known_groups = {
        (
            record.get("source_group"),
            record.get("class_label"),
        )
        for record in records
        if record.get("source_name") == SOURCE_NAME
    }

    existing_hashes = defaultdict(set)

    for path in RAW_DIR.rglob("*"):

        if (
            path.is_file()
            and path.suffix.lower()
            in SUPPORTED_EXTENSIONS
        ):
            existing_hashes[file_hash(path)].add(
                path.parent.name
            )

    print("\nNutriGoa IndianFoodNet Import")
    print("=" * 60)

    candidates, group_splits = collect_candidates(stats)

    print(f"Candidate class groups: {len(candidates)}")

    # Groups appearing in multiple original splits
    # are conservatively excluded for manual review.
    conflicting_groups = {
        group
        for group, splits in group_splits.items()
        if len(splits) > 1
    }

    stats["cross_split_groups"] = len(
        conflicting_groups
    )

    for key in sorted(candidates):

        group, target_class = key

        if group in conflicting_groups:
            stats["cross_split_groups_skipped"] += 1
            continue

        if key in known_groups:
            stats["existing_groups_skipped"] += 1
            continue

        # Try the largest annotated food region first.
        ordered = sorted(
            candidates[key],
            key=lambda item: (
                -item["area"],
                item["image_path"].name,
                item["annotation_index"],
            ),
        )

        for candidate in ordered:

            image_path = candidate["image_path"]

            try:
                with Image.open(
                    long_path(image_path)
                ) as image:

                    image.load()

                    box = get_crop_box(
                        candidate["coordinates"],
                        image.width,
                        image.height,
                    )

                    if box is None:
                        stats["small_crops"] += 1
                        continue

                    data, size = crop_to_bytes(
                        image, box
                    )

            except (OSError, ValueError) as error:
                stats["invalid_images"] += 1
                print(
                    f"[INVALID] {image_path.name}: {error}"
                )
                continue

            digest = calculate_hash(data)

            matches = existing_hashes.get(
                digest, set()
            )

            if matches:

                if matches - {target_class}:
                    stats["label_conflicts"] += 1
                    continue

                stats["exact_duplicates"] += 1
                continue

            filename = (
                f"ifn_{target_class}_{digest}.jpg"
            )

            destination = (
                RAW_DIR / target_class / filename
            )

            destination.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            relative_path = destination.relative_to(
                ROOT_DIR
            ).as_posix()

            if relative_path in known_paths:
                stats["existing_paths_skipped"] += 1
                continue

            destination.write_bytes(data)

            records.append({
                "filename": filename,
                "relative_path": relative_path,
                "class_label": target_class,
                "original_filename": image_path.name,
                "original_class": candidate["original_class"],
                "original_split": candidate["split"],
                "source_name": SOURCE_NAME,
                "source_url": SOURCE_URL,
                "license": LICENSE,
                "sha256": digest,
                "width": size[0],
                "height": size[1],
                "source_group": group,
                "annotation_index": candidate["annotation_index"],
                "bbox_xyxy": ",".join(map(str, box)),
                "augmentation_status": (
                    "possibly_augmented"
                    if candidate["split"] == "train"
                    else "unverified"
                ),
            })

            known_paths.add(relative_path)
            known_groups.add(key)

            existing_hashes[digest].add(
                target_class
            )

            imported_counts[target_class] += 1
            stats["imported"] += 1

            # Only one crop per source group per class.
            break

    save_manifest(records, fields)

    print("\nImport Summary")
    print("=" * 60)

    for _, target_class in CLASS_MAPPING.values():
        print(
            f"{target_class:<25}: "
            f"{imported_counts[target_class]}"
        )

    print("-" * 60)

    for name in (
        "relevant_annotations",
        "imported",
        "existing_groups_skipped",
        "cross_split_groups",
        "cross_split_groups_skipped",
        "exact_duplicates",
        "label_conflicts",
        "invalid_annotations",
        "invalid_images",
        "small_crops",
        "missing_labels",
    ):
        print(f"{name:<30}: {stats[name]}")

    print(f"Manifest records: {len(records)}")
    print(f"Manifest location: {MANIFEST_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    import_dataset()
