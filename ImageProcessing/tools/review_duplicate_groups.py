"""Review connected duplicate groups and generate the cleaned dataset.

Place in ImageProcessing/tools. Requires the existing cleaning and
reconciliation scripts and Pillow. Raw data and pair reviews are read-only.
"""
import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import generate_cleaned_dataset as clean
import reconcile_conflicts as recon

STATE = ROOT / "reports/reviews/group_review_decisions.json"
SUMMARY = ROOT / "reports/reviews/group_cleaning_summary.json"


def fail(message):
    raise ValueError(message)


def true(value):
    return str(value).lower() == "true"


def duplicate_pairs(reviews, decisions):
    return [
        (a, b) for (a, b), row in reviews.items()
        if row["decision"] in {"keep_a", "keep_b"}
        and decisions.get(a) == decisions.get(b) == "keep"
    ]


def build_groups(reviews, warnings, proposals, decisions):
    """Use every reviewed relationship to form connected components."""
    graph = defaultdict(set)
    for a, b in reviews:
        graph[a].add(b)
        graph[b].add(a)
    flagged = {p for p, reasons in warnings.items() if reasons}
    for row in proposals:
        if true(row.get("manual_review_required", False)):
            flagged.add(row["relative_path"])
    for (a, b), row in reviews.items():
        if row["decision"] == "keep_both" and (
            decisions[a] != "keep" or decisions[b] != "keep"
        ):
            flagged.update((a, b))
    groups = {}
    for members in recon.connected_components(graph, set(graph)):
        members = sorted(members)
        if not flagged.intersection(members):
            continue
        group_id = hashlib.sha256(
            json.dumps(members, ensure_ascii=False).encode("utf-8")
        ).hexdigest()[:16]
        groups[group_id] = members
    if flagged.difference(p for g in groups.values() for p in g):
        fail("Some flagged images are absent from reviewed relationships.")
    return groups


class ReviewProject:
    def __init__(self):
        rows, self.fields = clean.read_csv(clean.MANIFEST_FILE)
        candidates, _ = clean.read_csv(clean.CANDIDATE_FILE)
        reviews, _ = clean.read_csv(clean.REVIEW_FILE)
        self.manifest = clean.validate_manifest(rows)
        self.reviews = clean.validate_reviews(candidates, reviews, self.manifest)
        self.votes = clean.collect_votes(self.reviews)
        conflicts = clean.identify_conflicts(self.votes, self.manifest)
        graph, hard, both, cross = recon.build_graph(self.reviews)
        proposals, _, final, warnings = recon.reconcile(
            self.manifest, self.votes, conflicts, graph, hard, both, cross
        )
        self.warnings = warnings
        self.default = {p: "keep" for p in self.manifest}
        self.default.update(final)
        if set(self.default) != set(self.manifest):
            fail("Reconciliation contains an unknown image.")
        if set(self.default.values()) - {"keep", "exclude"}:
            fail("Invalid proposed decision.")
        if duplicate_pairs(self.reviews, self.default):
            fail("Original reconciliation still retains a confirmed duplicate pair.")
        self.groups = build_groups(
            self.reviews, warnings, proposals, self.default
        )
        h = hashlib.sha256()
        for path in (clean.MANIFEST_FILE, clean.CANDIDATE_FILE, clean.REVIEW_FILE):
            h.update(hashlib.sha256(Path(path).read_bytes()).digest())
        h.update(json.dumps(
            [1, self.groups, self.default], sort_keys=True
        ).encode("utf-8"))
        self.fingerprint = h.hexdigest()
        self.saved = {}
        if STATE.exists():
            data = json.loads(STATE.read_text(encoding="utf-8-sig"))
            if data.get("fingerprint") != self.fingerprint:
                fail("Review inputs changed. Back up the old group review JSON "
                     "and move it aside before starting a new review.")
            self.saved = data["groups"]
            for key, values in self.saved.items():
                self.validate_group(key, values)

    def validate_group(self, key, values):
        if key not in self.groups or set(values) != set(self.groups[key]):
            fail("Group membership mismatch.")
        if set(values.values()) - {"keep", "exclude"}:
            fail("Invalid group decisions.")
        bad = duplicate_pairs(self.reviews, values)
        if bad:
            a, b = bad[0]
            fail(f"Confirmed duplicates cannot both be kept.\n"
                 f"{Path(a).name}\n{Path(b).name}")

    def save(self, key, values):
        self.validate_group(key, values)
        # Refuse to overwrite edits made by another running reviewer.
        if STATE.exists():
            current = json.loads(STATE.read_text(encoding="utf-8-sig"))
            if current != {"fingerprint": self.fingerprint, "groups": self.saved}:
                fail("Another reviewer changed the decisions. Reopen this tool.")
        updated = {**self.saved, key: values}
        STATE.parent.mkdir(parents=True, exist_ok=True)
        clean.write_json(STATE, {"fingerprint": self.fingerprint, "groups": updated})
        self.saved = updated

    def final_decisions(self):
        if set(self.saved) != set(self.groups):
            fail("Approve every flagged group before generating the dataset.")
        result = self.default.copy()
        for key, values in self.saved.items():
            self.validate_group(key, values)
            result.update(values)
        if duplicate_pairs(self.reviews, result):
            fail("A confirmed duplicate pair is still retained.")
        return result

    def status(self):
        print(f"Raw images: {len(self.manifest)}")
        print(f"Proposed retained images: {sum(v == 'keep' for v in self.default.values())}")
        print(f"Flagged connected groups: {len(self.groups)}")
        print(f"Images in flagged groups: {sum(map(len, self.groups.values()))}")
        print(f"Approved: {len(self.saved)}")
        print(f"Pending: {len(self.groups) - len(self.saved)}")

    def apply(self):
        decisions = self.final_decisions()
        reviewed = {p for group in self.groups.values() for p in group}
        excluded = {
            p: "group_review_excluded" if p in reviewed else "reconciliation_excluded"
            for p, decision in decisions.items() if decision == "exclude"
        }
        kept = Counter(self.manifest[p]["class_label"] for p in decisions if p not in excluded)
        raw = Counter(row["class_label"] for row in self.manifest.values())
        print("\nFinal class distribution")
        for label in clean.CLASSES:
            print(f"{label:20} raw={raw[label]:4} kept={kept[label]:4}")
        print(f"Retained: {len(decisions) - len(excluded)}")
        print(f"Excluded: {len(excluded)}")
        if input("Type APPLY to create cleaned copies: ").strip() != "APPLY":
            print("Cancelled; no files changed.")
            return
        retained_rows, excluded_rows = clean.generate_dataset(
            self.manifest, self.fields, excluded
        )
        clean.write_json(SUMMARY, {
            "original_images": len(self.manifest),
            "reviewed_pairs": len(self.reviews),
            "approved_groups": len(self.saved),
            "retained_images": len(retained_rows),
            "excluded_images": len(excluded_rows),
            "class_counts": {label: kept[label] for label in clean.CLASSES},
            "retained_duplicate_pairs": 0,
            "images_deleted": 0,
            "review_fingerprint": self.fingerprint,
        })
        print(f"Cleaned dataset: {clean.CLEANED_DIR}")
        print(f"Summary: {SUMMARY}")
        print("Original images and pair review records were preserved.")


def launch(project):
    import tkinter as tk
    from tkinter import ttk, messagebox
    from PIL import Image, ImageOps, ImageTk

    root = tk.Tk()
    root.title("NutriGoa | Duplicate group reviewer")
    root.geometry("1150x800")
    root.minsize(760, 520)
    try:
        root.state("zoomed")
    except tk.TclError:
        pass
    bg, panel, fg, accent = "#151719", "#212426", "#F1F6F3", "#91DFB6"
    root.configure(bg=bg)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TFrame", background=bg)
    style.configure("TLabel", background=bg, foreground=fg)
    style.configure("TButton", padding=8)
    style.configure("TCheckbutton", background=panel, foreground=fg)
    top = ttk.Frame(root, padding=16)
    top.pack(fill="x")
    headline = ttk.Label(top, font=("Segoe UI", 16, "bold"))
    headline.pack(anchor="w")
    guidance = ttk.Label(top, text="Keep only distinct, correctly labelled images. "
                         "Approve each group explicitly.")
    guidance.pack(anchor="w", pady=(4, 0))
    bottom = ttk.Frame(root, padding=12)
    bottom.pack(side="bottom", fill="x")
    body = ttk.Frame(root)
    body.pack(fill="both", expand=True)
    canvas = tk.Canvas(body, bg=bg, highlightthickness=0)
    scrollbar = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    grid = tk.Frame(canvas, bg=bg)
    window = canvas.create_window((0, 0), window=grid, anchor="nw")
    grid.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
    root.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(
        -int(e.delta / 120), "units"))
    for i in range(3):
        grid.columnconfigure(i, weight=1, uniform="cards")
    keys = list(project.groups)
    index = next((i for i, key in enumerate(keys) if key not in project.saved), 0)
    variables, photos = {}, []

    def current_values():
        return {p: "keep" if var.get() else "exclude" for p, var in variables.items()}

    def render():
        for widget in grid.winfo_children():
            widget.destroy()
        variables.clear()
        photos.clear()
        canvas.yview_moveto(0)
        if not keys:
            headline.config(text="No additional group review required")
            return
        key = keys[index]
        members = project.groups[key]
        approved = key in project.saved
        values = project.saved.get(key, project.default)
        headline.config(text=f"Group {index+1}/{len(keys)}  |  "
                        f"Approved {len(project.saved)}/{len(keys)}  |  "
                        f"{'Saved' if approved else 'Proposed — awaiting approval'}")
        for i, path in enumerate(members):
            row = project.manifest[path]
            card = tk.Frame(grid, bg=panel, padx=10, pady=10)
            card.grid(row=i//3, column=i%3, sticky="nsew", padx=6, pady=6)
            def label(text, color=fg, font=("Segoe UI", 10)):
                tk.Label(card, text=text, bg=panel, fg=color, font=font,
                         wraplength=260, justify="left").pack(anchor="w")
            label(f"{i+1}. {row['class_label']}", accent, ("Segoe UI", 12, "bold"))
            # All manifest paths were checked before opening the reviewer.
            raw_dir = Path(clean.RAW_DIR).resolve()
            candidates = [ROOT / Path(path), raw_dir / Path(path),
                          raw_dir / row["class_label"] / Path(path).name]
            file_path = next((p.resolve() for p in candidates
                              if p.is_file() and p.resolve().is_relative_to(raw_dir)
                              and hashlib.sha256(p.read_bytes()).hexdigest() == row["sha256"].lower()), None)
            if file_path is None:
                fail(f"Image missing or changed: {path}")
            with Image.open(file_path) as im:
                preview = ImageOps.exif_transpose(im).convert("RGB")
                preview.thumbnail((240, 180))
                photo = ImageTk.PhotoImage(preview)
            photos.append(photo)
            image_label = tk.Label(card, image=photo, bg=panel, cursor="hand2")
            image_label.pack(pady=8)
            def enlarge(p=file_path):
                dialog = tk.Toplevel(root)
                dialog.title(p.name)
                with Image.open(p) as im:
                    big = ImageOps.exif_transpose(im).convert("RGB")
                    big.thumbnail((root.winfo_screenwidth()-100, root.winfo_screenheight()-150))
                    dialog.photo = ImageTk.PhotoImage(big)
                tk.Label(dialog, image=dialog.photo).pack()
            image_label.bind("<Button-1>", lambda e, f=enlarge: f())
            variables[path] = tk.BooleanVar(value=values[path] == "keep")
            ttk.Checkbutton(card, text="Keep this image", variable=variables[path]).pack(anchor="w")
            vote = project.votes.get(path, {})
            label(f"Proposal: {project.default[path]} | Votes: "
                  f"{vote.get('keep', 0)} keep, {vote.get('exclude', 0)} exclude")
            label(row.get("source_name", ""), "#B7C5C0")
            label(Path(path).name, "#B7C5C0")
            reasons = project.warnings.get(path, [])
            if reasons:
                label("Review: " + ", ".join(sorted(reasons)), "#F2B69F")
        numbers = {p: i+1 for i, p in enumerate(members)}
        lines = []
        for (a, b), row in project.reviews.items():
            if a in numbers and b in numbers:
                decision = row["decision"]
                if decision in {"keep_a", "keep_b"}:
                    # Pair keys may be sorted, so don't misstate which side won.
                    detail = "confirmed duplicates — retain at most one"
                elif decision == "keep_both":
                    detail = "previously marked as distinct"
                else:
                    detail = "previously marked exclude both"
                lines.append(f"{numbers[a]} & {numbers[b]}: {detail}")
        tk.Label(grid, bg=bg, fg=fg, text="\n".join(lines), justify="left",
                 wraplength=850, padx=12, pady=12).grid(
                     row=(len(members)+2)//3, column=0, columnspan=3, sticky="w")

    def navigate(delta):
        nonlocal index
        if not keys:
            return
        key = keys[index]
        baseline = project.saved.get(key, project.default)
        if any(baseline[p] != v for p, v in current_values().items()):
            if not messagebox.askyesno("Unsaved changes", "Discard unsaved changes to this group?"):
                return
        index = (index + delta) % len(keys)
        render()

    def approve():
        nonlocal index
        if not keys:
            return
        values = current_values()
        if not any(v == "keep" for v in values.values()):
            if not messagebox.askyesno("Exclude all", "Exclude every image in this group?"):
                return
        try:
            project.save(keys[index], values)
        except (ValueError, OSError) as e:
            messagebox.showerror("Cannot approve", str(e))
            return
        pending = [i for i in range(len(keys)) if keys[i] not in project.saved]
        if not pending:
            render()
            messagebox.showinfo("Review complete", "All groups approved. Close this window and run --apply.")
            return
        index = next((i for i in pending if i > index), pending[0])
        render()

    def close():
        if keys:
            baseline = project.saved.get(keys[index], project.default)
            if any(baseline[p] != v for p, v in current_values().items()):
                if not messagebox.askyesno("Unsaved changes", "Close without saving current changes?"):
                    return
        root.destroy()

    ttk.Button(bottom, text="Previous", command=lambda: navigate(-1)).pack(side="left")
    ttk.Button(bottom, text="Next", command=lambda: navigate(1)).pack(side="left", padx=8)
    ttk.Button(bottom, text="Approve group & next", command=approve).pack(side="right")
    ttk.Button(bottom, text="Close", command=close).pack(side="right", padx=8)
    root.protocol("WM_DELETE_WINDOW", close)
    render()
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--status", action="store_true")
    mode.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        project = ReviewProject()
        project.status()
        if args.apply:
            project.apply()
        elif not args.status:
            launch(project)
    except (ValueError, OSError, KeyError, TypeError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
