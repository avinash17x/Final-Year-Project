
import csv
import hashlib
import io
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image, ImageOps


# Project paths
ROOT_DIR = Path(__file__).resolve().parents[1]

SOURCE_DIR = ROOT_DIR / "datasets" / "downloads" / "custom"
RAW_DIR = ROOT_DIR / "datasets" / "raw"
REPORT_DIR = ROOT_DIR / "reports"

MANIFEST_PATH = REPORT_DIR / "dataset_manifest.csv"

SOURCE_NAME = "nutrigoa_custom_v1"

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

SUPPORTED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
}

MIN_IMAGE_SIZE = 128
MAX_IMAGE_SIZE = 1600

MANIFEST_FIELDS = [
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
    "source_group",
    "annotation_index",
    "bbox_xyxy",
    "augmentation_status",
    "original_sha256",
    "collection_session",
]


def calculate_hash(data):
    """Generate SHA-256 hash."""
    return hashlib.sha256(data).hexdigest()


def load_manifest():
    """Load existing records without losing metadata."""
    if not MANIFEST_PATH.exists():
        return [], list(MANIFEST_FIELDS)

    with MANIFEST_PATH.open(
        "r", newline="", encoding="utf-8"
    ) as file:
        reader = csv.DictReader(file)
        records = list(reader)
        fields = list(reader.fieldnames or [])

    for field in MANIFEST_FIELDS:
        if field not in fields:
            fields.append(field)

    return records, fields


def save_manifest(records, fields):
    """Save manifest using atomic replacement."""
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


def prepare_image(image_path):
    """Validate and normalize an original photograph."""
    original_data = image_path.read_bytes()
    original_hash = calculate_hash(original_data)

    with Image.open(io.BytesIO(original_data)) as image:
        image.verify()

    with Image.open(io.BytesIO(original_data)) as image:

        image.load()

        # Correct camera orientation.
        image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")

        if (
            image.width < MIN_IMAGE_SIZE
            or image.height < MIN_IMAGE_SIZE
        ):
            raise ValueError("Image resolution is too small")

        # Resize without changing the aspect ratio.
        image.thumbnail(
            (MAX_IMAGE_SIZE, MAX_IMAGE_SIZE),
            Image.Resampling.LANCZOS,
        )

        # Create a clean image without original metadata.
        clean_image = Image.new("RGB", image.size)
        clean_image.paste(image)

        buffer = io.BytesIO()

        clean_image.save(
            buffer,
            format="JPEG",
            quality=95,
            subsampling=0,
        )

        data = buffer.getvalue()

        return {
            "data": data,
            "sha256": calculate_hash(data),
            "original_sha256": original_hash,
            "width": clean_image.width,
            "height": clean_image.height,
        }


def import_dataset():

    if not SOURCE_DIR.is_dir():
        raise FileNotFoundError(SOURCE_DIR)

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    records, fields = load_manifest()

    stats = Counter()
    class_counts = Counter()

    known_paths = {
        record["relative_path"]
        for record in records
    }

    existing_hashes = defaultdict(set)
    original_hashes = defaultdict(set)

    # Index all previously imported images.
    for path in RAW_DIR.rglob("*"):

        if (
            path.is_file()
            and path.suffix.lower()
            in SUPPORTED_EXTENSIONS
        ):
            digest = calculate_hash(path.read_bytes())
            existing_hashes[digest].add(path.parent.name)

    # Index original custom photograph hashes.
    for record in records:

        digest = record.get("original_sha256")

        if digest:
            original_hashes[digest].add(
                record["class_label"]
            )

    print("\nNutriGoa Custom Dataset Import")
    print("=" * 60)

    for class_label in CLASSES:

        class_dir = SOURCE_DIR / class_label
        target_dir = RAW_DIR / class_label

        target_dir.mkdir(parents=True, exist_ok=True)

        if not class_dir.is_dir():
            print(f"[WARNING] Missing class: {class_label}")
            continue

        print(f"[SCANNING] {class_label}")

        for image_path in sorted(class_dir.rglob("*")):

            if not image_path.is_file():
                continue

            if (
                image_path.suffix.lower()
                not in SUPPORTED_EXTENSIONS
            ):
                continue

            stats["scanned"] += 1

            relative_source = image_path.relative_to(
                class_dir
            )

            # Every image must belong to a session folder.
            if len(relative_source.parts) < 2:
                stats["missing_session"] += 1

                print(
                    f"[NO SESSION] {image_path.name}"
                )
                continue

            session = relative_source.parts[0].casefold()

            # The same session can span multiple food classes.
            source_group = (
                f"{SOURCE_NAME}:{session}"
            )

            try:
                prepared = prepare_image(image_path)

            except (OSError, ValueError) as error:
                stats["invalid_images"] += 1

                print(
                    f"[INVALID] {image_path.name}: {error}"
                )
                continue

            digest = prepared["sha256"]
            original_digest = prepared["original_sha256"]

            matches = (
                existing_hashes.get(digest, set())
                | existing_hashes.get(original_digest, set())
                | original_hashes.get(original_digest, set())
            )

            if matches - {class_label}:
                stats["label_conflicts"] += 1

                print(
                    f"[LABEL CONFLICT] {image_path.name}"
                )
                continue

            filename = (
                f"custom_{class_label}_{digest}.jpg"
            )

            destination = target_dir / filename

            relative_path = destination.relative_to(
                ROOT_DIR
            ).as_posix()

            if relative_path in known_paths:
                stats["duplicates"] += 1
                continue

            if matches:
                # Recover metadata for a previously copied file.
                if (
                    destination.is_file()
                    and calculate_hash(
                        destination.read_bytes()
                    ) == digest
                ):
                    stats["metadata_recovered"] += 1
                else:
                    stats["duplicates"] += 1
                    continue

            else:
                temporary_path = destination.with_suffix(
                    ".tmp"
                )

                temporary_path.write_bytes(
                    prepared["data"]
                )

                temporary_path.replace(destination)

                stats["imported"] += 1
                class_counts[class_label] += 1

            records.append({
                "filename": filename,
                "relative_path": relative_path,
                "class_label": class_label,
                "original_filename": image_path.name,
                "original_class": class_label,
                "original_split": "unassigned",
                "source_name": SOURCE_NAME,
                "source_url": "",
                "license": "Team photograph; permission to verify",
                "sha256": digest,
                "width": prepared["width"],
                "height": prepared["height"],
                "source_group": source_group,
                "annotation_index": "",
                "bbox_xyxy": "",
                "augmentation_status": "original",
                "original_sha256": original_digest,
                "collection_session": session,
            })

            known_paths.add(relative_path)

            existing_hashes[digest].add(class_label)
            original_hashes[original_digest].add(class_label)

    save_manifest(records, fields)

    print("\nImport Summary")
    print("=" * 60)

    for class_label in CLASSES:
        print(
            f"{class_label:<25}: "
            f"{class_counts[class_label]}"
        )

    print("-" * 60)

    for name in (
        "scanned",
        "imported",
        "duplicates",
        "label_conflicts",
        "invalid_images",
        "missing_session",
        "metadata_recovered",
    ):
        print(f"{name:<25}: {stats[name]}")

    print(f"Manifest records: {len(records)}")
    print(f"Manifest location: {MANIFEST_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    import_dataset()
