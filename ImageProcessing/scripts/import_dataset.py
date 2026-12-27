
import csv
import hashlib
import shutil
from pathlib import Path

from PIL import Image


# Project paths
ROOT_DIR = Path(__file__).resolve().parents[1]

SOURCE_DIR = ROOT_DIR / "datasets" / "downloads"
RAW_DIR = ROOT_DIR / "datasets" / "raw"
REPORT_DIR = ROOT_DIR / "reports"

MANIFEST_PATH = REPORT_DIR / "dataset_manifest.csv"

# Dataset metadata
SOURCE_NAME = "roboflow_food_classification_v1"

SOURCE_URL = (
    "https://universe.roboflow.com/"
    "snp-tj62r/food-classification-2jlje"
)

LICENSE = "CC BY 4.0"

# Map external dataset labels to NutriGoa labels
CLASS_MAPPING = {
    "chappati": "chapati",
    "dosa": "dosa",
    "idli": "idli",
    "upma": "upma",
}

SPLITS = ("train", "valid", "test")

SUPPORTED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
}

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
]


def calculate_hash(image_path):
    """Calculate the SHA-256 hash of an image."""
    return hashlib.sha256(image_path.read_bytes()).hexdigest()


def validate_image(image_path):
    """Verify that an image can be decoded."""
    with Image.open(image_path) as image:
        image.verify()

    with Image.open(image_path) as image:
        image.load()
        return image.size


def load_manifest():
    """Preserve previously imported image metadata."""
    if not MANIFEST_PATH.exists():
        return []

    with MANIFEST_PATH.open(
        "r", newline="", encoding="utf-8"
    ) as file:
        return list(csv.DictReader(file))


def save_manifest(records):
    """Write the dataset manifest atomically."""
    temporary_path = MANIFEST_PATH.with_suffix(".tmp")

    with temporary_path.open(
        "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=MANIFEST_FIELDS,
        )
        writer.writeheader()
        writer.writerows(records)

    temporary_path.replace(MANIFEST_PATH)


def import_dataset():
    if not SOURCE_DIR.is_dir():
        raise FileNotFoundError(
            f"Dataset directory not found: {SOURCE_DIR}"
        )

    for split in SPLITS:
        if not (SOURCE_DIR / split).is_dir():
            raise FileNotFoundError(
                f"Missing dataset split: {split}"
            )

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    records = load_manifest()

    known_paths = {
        record["relative_path"]
        for record in records
    }

    # Index existing images across all raw classes
    existing_hashes = {}

    for image_path in sorted(RAW_DIR.rglob("*")):
        if (
            image_path.is_file()
            and image_path.suffix.lower()
            in SUPPORTED_EXTENSIONS
        ):
            image_hash = calculate_hash(image_path)
            existing_hashes.setdefault(
                image_hash, []
            ).append(image_path)

    imported = 0
    duplicates = 0
    conflicts = 0
    invalid = 0
    recovered = 0

    class_counts = {
        label: 0
        for label in CLASS_MAPPING.values()
    }

    print("\nNutriGoa Dataset Import")
    print("=" * 55)

    for split in SPLITS:
        split_dir = SOURCE_DIR / split

        for original_class, target_class in CLASS_MAPPING.items():
            class_dir = split_dir / original_class

            if not class_dir.is_dir():
                print(f"[WARNING] Missing class: {class_dir}")
                continue

            target_dir = RAW_DIR / target_class
            target_dir.mkdir(parents=True, exist_ok=True)

            for image_path in sorted(class_dir.rglob("*")):
                if not image_path.is_file():
                    continue

                if (
                    image_path.suffix.lower()
                    not in SUPPORTED_EXTENSIONS
                ):
                    continue

                try:
                    width, height = validate_image(image_path)
                    image_hash = calculate_hash(image_path)

                except Exception as error:
                    invalid += 1
                    print(
                        f"[INVALID] {image_path.name}: {error}"
                    )
                    continue

                filename = (
                    f"{SOURCE_NAME}_{target_class}_"
                    f"{image_hash}"
                    f"{image_path.suffix.lower()}"
                )

                destination = target_dir / filename

                relative_path = destination.relative_to(
                    ROOT_DIR
                ).as_posix()

                matches = existing_hashes.get(image_hash, [])

                if any(
                    path.parent != target_dir
                    for path in matches
                ):
                    conflicts += 1
                    print(
                        f"[LABEL CONFLICT] {image_path.name}"
                    )
                    continue

                if matches:
                    # Recover metadata if a previous run copied
                    # the image but did not finish the manifest.
                    if (
                        destination in matches
                        and relative_path not in known_paths
                    ):
                        recovered += 1
                    else:
                        duplicates += 1
                        continue
                else:
                    shutil.copy2(image_path, destination)

                    existing_hashes.setdefault(
                        image_hash, []
                    ).append(destination)

                    imported += 1
                    class_counts[target_class] += 1

                if relative_path not in known_paths:
                    records.append({
                        "filename": filename,
                        "relative_path": relative_path,
                        "class_label": target_class,
                        "original_filename": image_path.name,
                        "original_class": original_class,
                        "original_split": split,
                        "source_name": SOURCE_NAME,
                        "source_url": SOURCE_URL,
                        "license": LICENSE,
                        "sha256": image_hash,
                        "width": width,
                        "height": height,
                    })

                    known_paths.add(relative_path)

    save_manifest(records)

    print("\nImport Summary")
    print("=" * 55)

    for label, count in class_counts.items():
        print(f"{label:<20}: {count}")

    print("-" * 55)
    print(f"New images imported : {imported}")
    print(f"Duplicates skipped  : {duplicates}")
    print(f"Label conflicts     : {conflicts}")
    print(f"Invalid images      : {invalid}")
    print(f"Metadata recovered  : {recovered}")
    print(f"Manifest records    : {len(records)}")
    print(f"Manifest location   : {MANIFEST_PATH}")
    print("=" * 55)


if __name__ == "__main__":
    import_dataset()
