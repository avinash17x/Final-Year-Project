"""NutriGoa: deterministic 70/15/15 stratified group split.

Place in ImageProcessing/scripts. Uses the automated cleaned manifest.
No external dependencies, no augmentation, no changes to cleaned/raw data.
Preview by default; --apply creates datasets/split; --verify validates it.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import shutil
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = Path("reports/auto_cleaning/cleaned_manifest.csv")
CLEANING_SUMMARY = Path("reports/auto_cleaning/cleaning_summary.json")
PAIRS = Path("reports/auto_cleaning/duplicate_pairs.csv")
CLEANED = Path("datasets/cleaned")
OUTPUT = Path("datasets/split")
CLASSES = (
    "chapati", "dosa", "goan_fish_curry", "idli", "poha",
    "rice", "sol_kadhi", "upma",
)
SPLITS = ("train", "validation", "test")
RATIOS = (70, 15, 15)
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
SEED = 42
RESTARTS = 24
VERSION = "1.0.0"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        return list(reader), fields


def load_cleaned(root):
    rows, fields = read_csv(root / MANIFEST)
    required = {"relative_path", "raw_relative_path", "class_label", "sha256", "split_group"}
    if not rows or not required.issubset(fields):
        raise ValueError("Cleaned manifest is empty or missing required columns.")
    summary = json.loads((root / CLEANING_SUMMARY).read_text(encoding="utf-8-sig"))
    if summary.get("cleaned_dataset_generated") is not True:
        raise ValueError("Run automated cleaning with --apply before splitting.")
    if summary.get("retained_images") != len(rows):
        raise ValueError("Cleaning summary and cleaned manifest counts disagree.")

    base = (root / CLEANED).resolve()
    seen, seen_raw, hashes = set(), set(), set()
    source_groups, source_originals, source_sessions = {}, {}, {}
    raw_to_group = {}
    for row in rows:
        label = row["class_label"]
        group = row["split_group"].strip()
        path = (root / row["relative_path"]).resolve()
        hash_value = row["sha256"].strip().lower()
        if label not in CLASSES or not group:
            raise ValueError("Unknown class or missing split_group.")
        if (not path.is_relative_to(base) or path.parent != base / label
                or path.suffix.lower() not in EXTENSIONS or not path.is_file()):
            raise ValueError(f"Invalid cleaned image path: {path}")
        if path in seen or row["raw_relative_path"] in seen_raw:
            raise ValueError(f"Repeated image in the manifest: {path}")
        if sha256(path) != hash_value:
            raise ValueError(f"Cleaned image hash mismatch: {path}")
        if hash_value in hashes:
            raise ValueError(f"Exact duplicate remains in cleaned manifest: {path}")
        seen.add(path)
        seen_raw.add(row["raw_relative_path"])
        hashes.add(hash_value)
        raw_to_group[row["raw_relative_path"]] = group

        # Provenance constraints from the cleaning step must still agree.
        source = row.get("source_name", "").strip()
        for value, mapping, key in [
            (row.get("source_group", "").strip(), source_groups,
             (source, row.get("source_group", "").strip())),
            (row.get("original_sha256", "").strip(), source_originals,
             row.get("original_sha256", "").strip().lower()),
            (row.get("collection_session", "").strip(), source_sessions,
             (source, row.get("collection_session", "").strip())),
        ]:
            if value:
                old = mapping.setdefault(key, group)
                if old != group:
                    raise ValueError("A provenance group is split across different split_group IDs.")
    actual = {p.resolve() for p in base.rglob("*")
              if p.is_file() and p.suffix.lower() in EXTENSIONS}
    if seen != actual:
        raise ValueError(f"Cleaned folder/manifest mismatch: {len(actual-seen)} unlisted files.")

    # Audit all relationships from the cleaner, including possible matches.
    related, pair_fields = read_csv(root / PAIRS)
    if not {"image_a", "image_b", "relation"}.issubset(pair_fields):
        raise ValueError("Duplicate pair audit columns are missing.")
    retained_edges = 0
    for pair in related:
        a, b = pair["image_a"], pair["image_b"]
        if a in raw_to_group and b in raw_to_group:
            retained_edges += 1
            if pair["relation"] != "possible_match":
                raise ValueError("A confirmed duplicate or label conflict survived cleaning.")
            if raw_to_group[a] != raw_to_group[b]:
                raise ValueError("A possible duplicate pair has inconsistent split groups.")

    if "split_groups_retained" in summary and summary["split_groups_retained"] != len(set(raw_to_group.values())):
        raise ValueError("Cleaning summary and retained group count disagree.")
    return sorted(rows, key=lambda r: r["relative_path"]), fields, retained_edges


def integer_targets(number):
    # Largest remainder allocation preserves exactly the class's total.
    targets = [number * r // 100 for r in RATIOS]
    order = sorted(range(3), key=lambda s: (-(number * RATIOS[s] % 100), s))
    for s in order[:number-sum(targets)]:
        targets[s] += 1
    # Each class needs at least one image in each split.
    for s in range(3):
        if targets[s] == 0:
            donor = max(range(3), key=lambda k: targets[k])
            if targets[donor] <= 1:
                raise ValueError("Too few images to populate all three splits.")
            targets[donor] -= 1
            targets[s] += 1
    return targets


def plan_split(rows, seed=SEED):
    classes = sorted({row["class_label"] for row in rows})
    group_rows = defaultdict(list)
    for row in rows:
        group_rows[row["split_group"]].append(row)
    total_class = Counter(row["class_label"] for row in rows)
    group_vectors = {
        g: Counter(row["class_label"] for row in members)
        for g, members in group_rows.items()
    }
    class_groups = Counter(c for v in group_vectors.values() for c in v)
    for c in classes:
        if class_groups[c] < 3:
            raise ValueError(f"Class {c} has only {class_groups[c]} independent groups. "
                             "Collect at least three independent groups; do not split a related group.")
    class_target = {c: integer_targets(total_class[c]) for c in classes}
    overall_target = integer_targets(len(rows))
    group_ids = sorted(group_vectors)
    rng = random.Random(seed)
    best = None

    # Weighted deviation favors class balance, especially low-count classes.
    # A large missing-class penalty ensures each active class appears in every split.
    def cell(value, target):
        return ((value-target) ** 2 / max(target, 1)) + (20.0 if value == 0 else 0.0)

    for restart in range(RESTARTS):
        # Larger and multi-class groups are harder to place: consider them first.
        tie = {g: rng.random() for g in group_ids}
        if restart % 3 == 0:
            priority = lambda g: (-len(group_vectors[g]), -sum(group_vectors[g].values()), tie[g])
        elif restart % 3 == 1:
            priority = lambda g: (-sum(group_vectors[g].values()), -len(group_vectors[g]), tie[g])
        else:
            priority = lambda g: (-max(group_vectors[g][c] / total_class[c] for c in group_vectors[g]), tie[g])
        order = sorted(group_ids, key=priority)
        counts = [Counter() for _ in SPLITS]
        sizes = [0] * 3
        assignment = {}

        def delta(g, s, sign):
            v = group_vectors[g]
            d = sum(
                cell(counts[s][c]+sign*k, class_target[c][s])
                - cell(counts[s][c], class_target[c][s])
                for c, k in v.items()
            )
            t = overall_target[s]
            d += 0.2 * ((sizes[s]+sign*sum(v.values())-t)**2
                        - (sizes[s]-t)**2) / max(t, 1)
            return d

        def change(g, s, sign):
            for c, k in group_vectors[g].items():
                counts[s][c] += sign*k
            sizes[s] += sign*sum(group_vectors[g].values())

        for g in order:
            s = min(range(3), key=lambda k: (delta(g, k, 1), rng.random()))
            assignment[g] = s
            change(g, s, 1)

        # Improve the greedy assignment using whole-group moves only.
        for _ in range(5):
            improvement = False
            rng.shuffle(order)
            for g in order:
                old = assignment[g]
                options = [(0.0, old)]
                for s in range(3):
                    if s != old:
                        options.append((delta(g, old, -1)+delta(g, s, 1), s))
                d, new = min(options)
                if new != old and d < -1e-9:
                    change(g, old, -1)
                    change(g, new, 1)
                    assignment[g] = new
                    improvement = True
            if not improvement:
                break

        if any(counts[s][c] <= 0 for s in range(3) for c in classes):
            continue
        score = sum(cell(counts[s][c], class_target[c][s])
                    for s in range(3) for c in classes)
        score += 0.2 * sum((sizes[s]-overall_target[s])**2/max(overall_target[s], 1)
                           for s in range(3))
        if best is None or score < best[0] - 1e-9:
            best = (score, assignment.copy())

    if best is None:
        raise ValueError("Could not populate every class in every split without separating groups.")
    assignment = {g: SPLITS[s] for g, s in best[1].items()}
    return classes, assignment, class_target


def make_split_rows(rows, classes, assignment):
    mapping = {c: i for i, c in enumerate(classes)}
    result = []
    targets = set()
    for row in rows:
        label = row["class_label"]
        split = assignment[row["split_group"]]
        rel = (OUTPUT / split / label / Path(row["relative_path"]).name).as_posix()
        # Windows is case insensitive: also guard names differing only by case.
        if rel.casefold() in targets:
            raise ValueError(f"Split filename collision: {rel}")
        targets.add(rel.casefold())
        result.append({
            **row,
            "cleaned_relative_path": row["relative_path"],
            "relative_path": rel,
            "split": split,
            "class_index": str(mapping[label]),
        })
    return result


def validate_split(rows, classes, expected_count):
    if len(rows) != expected_count:
        raise ValueError("Split count mismatch.")
    group_splits, hash_splits = {}, {}
    per_class = {c: Counter() for c in classes}
    seen = set()
    for row in rows:
        group, h, s = row["split_group"], row["sha256"].lower(), row["split"]
        c = row["class_label"]
        if s not in SPLITS or c not in per_class:
            raise ValueError("Invalid split or class.")
        if row["relative_path"].casefold() in seen:
            raise ValueError("Repeated output path.")
        seen.add(row["relative_path"].casefold())
        if group_splits.setdefault(group, s) != s:
            raise ValueError(f"Leakage: group {group} spans splits.")
        if hash_splits.setdefault(h, s) != s:
            raise ValueError("Leakage: exact file hash spans splits.")
        per_class[c][s] += 1
    if any(per_class[c][s] < 1 for c in classes for s in SPLITS):
        raise ValueError("A class is absent from one split.")
    return per_class


def create_summary(root, rows, classes, targets, retained_edges):
    per_class = validate_split(rows, classes, len(rows))
    counts = Counter(row["split"] for row in rows)
    group_counts = {s: len({r["split_group"] for r in rows if r["split"] == s})
                    for s in SPLITS}
    warnings = []
    for c in classes:
        if per_class[c]["train"] < 30:
            warnings.append(f"{c}: fewer than 30 original training images.")
        if min(per_class[c]["validation"], per_class[c]["test"]) < 10:
            warnings.append(f"{c}: very small validation/test support; metrics will be unstable.")
        for i, s in enumerate(SPLITS):
            if abs(per_class[c][s] - targets[c][i]) > max(2, targets[c][i]*0.15):
                warnings.append(f"{c}/{s}: substantial deviation due to indivisible groups.")
    return {
        "version": VERSION, "seed": SEED,
        "source_cleaned_manifest_sha256": sha256(root / MANIFEST),
        "total_images": len(rows), "total_groups": sum(group_counts.values()),
        "target_ratios_percent": dict(zip(SPLITS, RATIOS)),
        "split_counts": {s: counts[s] for s in SPLITS},
        "actual_ratios_percent": {s: round(100*counts[s]/len(rows), 2) for s in SPLITS},
        "split_group_counts": group_counts,
        "active_classes": classes,
        "missing_classes": sorted(set(CLASSES)-set(classes)),
        "class_counts": {c: {s: per_class[c][s] for s in SPLITS} for c in classes},
        "class_targets": {c: dict(zip(SPLITS, targets[c])) for c in classes},
        "retained_related_pairs_verified": retained_edges,
        "cross_split_known_group_overlaps": 0,
        "cross_split_exact_hash_overlaps": 0,
        "images_augmented": 0, "images_duplicated_for_balancing": 0,
        "warnings": warnings,
    }


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def verify_images(root, rows, folder):
    expected = set()
    for row in rows:
        label, split = row["class_label"], row["split"]
        rel = Path(row["relative_path"])
        expected_rel = OUTPUT / split / label / Path(row["cleaned_relative_path"]).name
        if rel != expected_rel:
            raise ValueError(f"Unexpected split path: {rel}")
        # 'folder' can point to staging or the finalized output.
        image = folder / split / label / rel.name
        if not image.is_file() or sha256(image) != row["sha256"].strip().lower():
            raise ValueError(f"Split image missing or changed: {image}")
        expected.add(image.resolve())
    actual = {p.resolve() for p in folder.rglob("*")
              if p.is_file() and p.suffix.lower() in EXTENSIONS}
    if expected != actual:
        raise ValueError("Split directory contains unlisted images.")


def materialize(root, rows, fields, classes, summary):
    dest = root / OUTPUT
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise ValueError(f"Output already exists and is not empty: {dest}. Move it aside before making a new split.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".split-staging-", dir=dest.parent))
    try:
        for s in SPLITS:
            for c in classes:
                (staging / s / c).mkdir(parents=True)
        for row in rows:
            source = root / row["cleaned_relative_path"]
            out = staging / row["split"] / row["class_label"] / Path(row["relative_path"]).name
            shutil.copy2(source, out)
        verify_images(root, rows, staging)
        # Keep metadata with the split, so exporting it to Colab preserves
        # exactly the same classes, membership and provenance.
        out_fields = list(dict.fromkeys(fields+["cleaned_relative_path", "split", "class_index"]))
        with (staging / "split_manifest.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=out_fields)
            writer.writeheader()
            writer.writerows(rows)
        write_json(staging / "class_mapping.json", {
            "class_names": classes,
            "class_to_index": {c: i for i, c in enumerate(classes)},
            "index_to_class": {str(i): c for i, c in enumerate(classes)},
        })
        write_json(staging / "split_summary.json", summary)
        if dest.exists():
            dest.rmdir()  # only removes an empty directory
        staging.rename(dest)
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def verify_existing(root, cleaned_rows):
    folder = root / OUTPUT
    summary = json.loads((folder / "split_summary.json").read_text(encoding="utf-8"))
    mapping = json.loads((folder / "class_mapping.json").read_text(encoding="utf-8"))
    classes = sorted({r["class_label"] for r in cleaned_rows})
    if mapping["class_names"] != classes or mapping["class_to_index"] != {
        c: i for i, c in enumerate(classes)
    } or mapping["index_to_class"] != {str(i): c for i, c in enumerate(classes)}:
        raise ValueError("Class mapping mismatch.")
    if summary["source_cleaned_manifest_sha256"] != sha256(root / MANIFEST):
        raise ValueError("Cleaned manifest changed after the split was created.")
    rows, _ = read_csv(folder / "split_manifest.csv")
    cleaned = {r["relative_path"]: r for r in cleaned_rows}
    seen = set()
    for r in rows:
        p = r["cleaned_relative_path"]
        if p in seen or p not in cleaned:
            raise ValueError("Split manifest does not correspond one-to-one with cleaned manifest.")
        seen.add(p)
        if any(r[k] != cleaned[p][k] for k in ("sha256", "class_label", "split_group", "raw_relative_path")):
            raise ValueError("Split provenance mismatch.")
        if r["class_index"] != str(classes.index(r["class_label"])):
            raise ValueError("Class index mismatch.")
    counts = validate_split(rows, classes, len(cleaned_rows))
    actual_counts = {s: sum(counts[c][s] for c in classes) for s in SPLITS}
    actual_groups = {s: len({r["split_group"] for r in rows if r["split"] == s}) for s in SPLITS}
    if (summary["split_counts"] != actual_counts
            or summary["class_counts"] != {c: {s:counts[c][s] for s in SPLITS} for c in classes}
            or summary["total_images"] != len(rows)
            or summary["split_group_counts"] != actual_groups
            or summary["total_groups"] != sum(actual_groups.values())
            or summary["active_classes"] != classes):
        raise ValueError("Split summary no longer matches the split manifest.")
    verify_images(root, rows, folder)
    print("PASS: cleaned/split membership, class mapping, group isolation, hashes and copied files.")
    return summary


def display(summary):
    print("\nClass                    Train   Valid    Test   Total")
    for c in summary["active_classes"]:
        v = summary["class_counts"][c]
        print(f"{c:22} {v['train']:7} {v['validation']:7} {v['test']:7} {sum(v.values()):7}")
    print("\nTotal images:", summary["total_images"])
    print("Total independent split groups:", summary["total_groups"])
    print("Split counts:", summary["split_counts"])
    print("Actual percentages:", summary["actual_ratios_percent"])
    print("Known group overlaps: 0; exact hash overlaps: 0")
    print("Missing classes:", ", ".join(summary["missing_classes"]) or "None")
    for warning in summary["warnings"]:
        print("WARNING:", warning)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Create the split dataset.")
    mode.add_argument("--verify", action="store_true", help="Verify an existing split.")
    args = parser.parse_args()
    try:
        root = ROOT
        print("NutriGoa group-aware dataset split")
        if args.apply and (root / OUTPUT).exists() and (
            not (root / OUTPUT).is_dir() or any((root / OUTPUT).iterdir())
        ):
            raise ValueError("datasets/split is not empty; will not overwrite it.")
        rows, fields, retained_edges = load_cleaned(root)
        print(f"Validated {len(rows)} cleaned images and {retained_edges} retained related pairs.")
        if args.verify:
            summary = verify_existing(root, rows)
        else:
            classes, assignment, targets = plan_split(rows)
            split_rows = make_split_rows(rows, classes, assignment)
            summary = create_summary(root, split_rows, classes, targets, retained_edges)
            if args.apply:
                materialize(root, split_rows, fields, classes, summary)
                verify_existing(root, rows)
                print("Created:", root / OUTPUT)
            else:
                print("Preview only. Add --apply to create the split.")
        display(summary)
        print("Original raw and cleaned datasets remain unchanged.")
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        parser.exit(1, f"Split stopped: {exc}\n")


if __name__ == "__main__":
    main()
