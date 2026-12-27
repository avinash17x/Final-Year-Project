"""Create a reproducible visual-label audit sample from cleaned Khana candidates.

Run from ImageProcessing with the ImageProcessing Python venv:
    python scripts/create_khana_semantic_review.py

Requires Pillow. Creates contact sheets and a review CSV; never relabels, splits,
copies, edits, or deletes original image files.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import random
import re
from collections import defaultdict, Counter
from pathlib import Path, PurePosixPath
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
COLS = 5
ROWS = 5
CELL_W = 236
CELL_H = 260
HEADER = 86
PAGE_SIZE = COLS * ROWS
NEEDED = {
    "image_id", "source", "bucket", "source_label", "candidate_label",
    "relative_path", "sha256", "group_id", "split_group", "mixed_label",
    "cross_source", "quality_flags", "quality_gate", "cleaning_decision",
}
EXTRA = ["sample_id", "sample_kind", "sheet_filename", "review_decision", "review_notes"]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def load_rows(path, summary):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = list(reader.fieldnames or [])
        if not NEEDED.issubset(fields) or set(fields) & set(EXTRA):
            raise ValueError("Unexpected cleaned candidate manifest columns.")
        rows = list(reader)
    if summary["status"] != "quality_audit_complete" or len(rows) != summary["retained_candidates"]:
        raise ValueError("Quality summary and retained manifest disagree.")
    if not rows:
        raise ValueError("Cleaned candidate manifest is empty.")
    for k in ("image_id", "relative_path", "sha256"):
        vals = [row[k] for row in rows]
        if len(set(vals)) != len(vals) or not all(vals):
            raise ValueError(f"Missing or repeated values in {k}.")
    for r in rows:
        if (
            r["source"] != "khana" or r["cleaning_decision"] != "retain"
            or r["quality_gate"] != "pass" or not r["split_group"]
            or r["split_group"] != r["group_id"]
            or r["mixed_label"].lower() != "false" or r["cross_source"].lower() != "false"
            or not re.fullmatch("[0-9a-f]{64}", r["sha256"])
        ):
            raise ValueError(f"Unexpected retained row: {r['image_id']}")
    expected = {
        (r["bucket"], r["source_label"], r["candidate_label"]): r["retain"]
        for r in summary["classes"] if r["retain"]
    }
    counts = Counter((r["bucket"], r["source_label"], r["candidate_label"]) for r in rows)
    if counts != expected:
        raise ValueError("Per-class counts differ from quality summary.")
    return fields, rows


def safe_file(staging, row):
    relative = row["relative_path"]
    p = PurePosixPath(relative)
    if p.is_absolute() or ".." in p.parts or ":" in relative or "\\" in relative:
        raise ValueError(f"Unsafe relative image path: {relative}")
    if p.parts[:2] != (row["bucket"], row["candidate_label"]):
        raise ValueError(f"Unexpected staging path: {relative}")
    file = staging.joinpath(*p.parts).resolve()
    if not file.is_relative_to(staging.resolve()) or not file.is_file():
        raise ValueError(f"Missing or unsafe image file: {relative}")
    data = file.read_bytes()
    if hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError(f"SHA-256 mismatch: {relative}. Rerun integrity audit.")
    return data


def thumbnail(staging, row):
    with Image.open(io.BytesIO(safe_file(staging, row))) as im:
        im.load()
        im = ImageOps.exif_transpose(im)
        if "A" in im.getbands() or "transparency" in im.info:
            rgba = im.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            im = Image.alpha_composite(bg, rgba).convert("RGB")
        else:
            im = im.convert("RGB")
        im.thumbnail((CELL_W - 16, CELL_H - 38), Image.Resampling.LANCZOS)
        return im.copy()


def font(size, bold=False):
    choices = [
        Path("C:/Windows/Fonts") / ("segoeuib.ttf" if bold else "segoeui.ttf"),
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
    ]
    for name in choices:
        try:
            return ImageFont.truetype(str(name), size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def sample_groups(rows, n, rng):
    """Uniform sample of distinct detected similarity groups, one image each."""
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["split_group"]].append(r)
    ids = sorted(grouped)
    selected = rng.sample(ids, min(len(ids), n))
    return [rng.choice(sorted(grouped[g], key=lambda r: r["image_id"])) for g in selected], len(ids)


def make_sheet(path, title, subtitle, records, staging):
    canvas = Image.new("RGB", (COLS * CELL_W, HEADER + ROWS * CELL_H), "#f2f4f1")
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, canvas.width, HEADER - 4), fill="#153b31")
    draw.text((14, 10), title, font=font(26, True), fill="white")
    draw.text((14, 49), subtitle, font=font(17), fill="#e1f1e8")
    label_font = font(19, True)
    for i, row in enumerate(records):
        x, y = (i % COLS) * CELL_W, HEADER + (i // COLS) * CELL_H
        draw.rectangle((x + 3, y + 3, x + CELL_W - 4, y + CELL_H - 4),
                       fill="white", outline="#c8d3cc")
        image = thumbnail(staging, row)
        canvas.paste(image, (x + (CELL_W - image.width)//2,
                             y + 6 + (CELL_H - 38 - image.height)//2))
        draw.text((x + 10, y + CELL_H - 30), row["sample_id"],
                  font=label_font, fill="#143d30")
    canvas.save(path, format="JPEG", quality=92, optimize=True, subsampling=0)


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=ROOT)
    parser.add_argument("--samples-per-class", type=int, default=25)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if not 1 <= args.samples_per_class <= 100:
        parser.error("--samples-per-class must be between 1 and 100")
    base = args.project_root.resolve() / "datasets/v2"
    staged = base / "khana_staging"
    audit = base / "khana_quality_audit"
    manifest = audit / "cleaned_candidate_manifest.csv"
    summary_path = audit / "quality_summary.json"
    out = base / "khana_semantic_review"
    partial = out.with_name(out.name + ".partial")
    if out.exists() or partial.exists():
        raise FileExistsError(f"Review output already exists: {out} or {partial}")
    manifest_sha, summary_sha = digest(manifest), digest(summary_path)
    summary = json.loads(summary_path.read_text(encoding="utf-8-sig"))
    fields, rows = load_rows(manifest, summary)
    grouped = defaultdict(list)
    for r in rows:
        grouped[(r["bucket"], r["source_label"], r["candidate_label"])].append(r)
    rng = random.Random(args.seed)
    partial.mkdir(parents=True)
    sheets = partial / "contact_sheets"
    sheets.mkdir()
    samples, class_counts = [], []
    chosen_groups = set()
    for number, (key, members) in enumerate(sorted(grouped.items()), 1):
        bucket, source_label, candidate_label = key
        code = f"C{number:02d}"
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", candidate_label)
        selected, group_count = sample_groups(members, args.samples_per_class, rng)
        class_counts.append(dict(class_code=code, bucket=bucket,
                                 source_label=source_label, candidate_label=candidate_label,
                                 population=len(members), similarity_groups=group_count,
                                 sampled=len(selected)))
        chosen_groups.update(r["split_group"] for r in selected)
        for offset in range(0, len(selected), PAGE_SIZE):
            page_no = offset // PAGE_SIZE + 1
            filename = f"{code}_{safe_name}_{page_no:02d}.jpg"
            page = [
                dict(row, sample_id=f"{code}-{i+1:03d}", sample_kind="random_group_sample",
                     sheet_filename=filename, review_decision="", review_notes="")
                for i, row in enumerate(selected[offset:offset+PAGE_SIZE], offset)
            ]
            make_sheet(sheets / filename, f"{code} | {source_label}",
                       "Group sample | IDs identify images for label review", page, staged)
            samples.extend(page)
        print(f"{code} {source_label:22} {len(selected):3} samples / {group_count:6,} groups",
              flush=True)
    # Separately sample quality warnings, excluding groups already sampled.
    # This sample is intentionally biased and must not enter random-sample rates.
    flagged = [r for r in rows if r["quality_flags"] and r["split_group"] not in chosen_groups]
    selected, flagged_groups = sample_groups(flagged, PAGE_SIZE, rng)
    if selected:
        filename = "Q01_quality_flags.jpg"
        page = [dict(r, sample_id=f"Q01-{i+1:03d}", sample_kind="quality_flag_sample",
                     sheet_filename=filename, review_decision="", review_notes="")
                for i, r in enumerate(selected)]
        make_sheet(sheets / filename, "Q01 | Quality warnings",
                   "Separate targeted sample | Not representative of all images", page, staged)
        samples.extend(page)
    if digest(manifest) != manifest_sha or digest(summary_path) != summary_sha:
        raise RuntimeError("Input report changed during sampling.")
    with (partial / "sample_manifest.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields + EXTRA)
        writer.writeheader()
        writer.writerows(samples)
    review_fields = ["sample_id", "sheet_filename", "sample_kind", "source_label",
                     "candidate_label", "review_decision", "review_notes"]
    with (partial / "review_template.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=review_fields)
        writer.writeheader()
        writer.writerows({k: r[k] for k in review_fields} for r in samples)
    report = {
        "status": "awaiting_semantic_review",
        "population": len(rows), "seed": args.seed,
        "requested_samples_per_class": args.samples_per_class,
        "class_count": len(grouped), "classes": class_counts,
        "class_sample_images": sum(c["sampled"] for c in class_counts),
        "quality_flag_sample_images": len(selected),
        "quality_flag_groups_available_for_targeted_sample": flagged_groups,
        "contact_sheets": len(list(sheets.glob("*.jpg"))),
        "cleaned_candidate_manifest_sha256": manifest_sha,
        "quality_summary_sha256": summary_sha,
        "images_relabelled": 0, "images_deleted": 0, "training_splits_created": 0,
        "limitations": [
            "Sample-level visual review only; unreviewed candidates are not automatically approved.",
            "Uniform group sampling is not uniform sampling of individual image files.",
            "Review source label correctness and distinguish dish variants and regional identity.",
            "Quality-warning samples are separate and must not enter class sample rates.",
        ],
    }
    (partial / "review_summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if out.exists():
        raise FileExistsError(out)
    partial.rename(out)
    print(f"\nClass samples: {report['class_sample_images']}")
    print(f"Quality-warning samples: {report['quality_flag_sample_images']}")
    print(f"Contact sheets: {report['contact_sheets']}")
    print(f"Upload contact-sheet JPG files from: {out / 'contact_sheets'}")
    print("No images approved, relabelled, moved, or deleted.")


if __name__ == "__main__":
    run()
