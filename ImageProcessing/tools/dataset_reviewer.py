
import csv
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

from PIL import Image, ImageTk, ImageOps


# ============================================================
# CONFIGURATION
# ============================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT_DIR / "datasets" / "raw"
REPORT_DIR = ROOT_DIR / "reports"

CANDIDATE_FILE = REPORT_DIR / "duplicate_candidates.csv"

REVIEW_DIR = REPORT_DIR / "reviews"
REVIEW_FILE = REVIEW_DIR / "duplicate_reviews.csv"

PREVIEW_SIZE = (480, 350)

BACKGROUND = "#151719"
SURFACE = "#212426"
BORDER = "#343B3A"
PRIMARY = "#91DFB6"
TEXT = "#F1F6F3"
MUTED = "#A0ACA5"
WARNING = "#E7B66C"
DANGER = "#E58B80"

DECISIONS = {
    "keep_a": "Keep A - Exclude B",
    "keep_b": "Keep B - Exclude A",
    "keep_both": "Keep Both",
    "exclude_both": "Exclude Both",
}

REVIEW_FIELDS = [
    "image_a",
    "image_b",
    "class_a",
    "class_b",
    "decision",
    "notes",
    "reviewed_at",
]


# ============================================================
# DATA MANAGEMENT
# ============================================================

def pair_key(row):
    return tuple(sorted([
        row["image_a"],
        row["image_b"],
    ]))


def load_candidates():

    if not CANDIDATE_FILE.is_file():
        raise FileNotFoundError(CANDIDATE_FILE)

    with CANDIDATE_FILE.open(
        "r", newline="", encoding="utf-8"
    ) as file:

        return list(csv.DictReader(file))


def load_reviews():

    if not REVIEW_FILE.exists():
        return {}

    with REVIEW_FILE.open(
        "r", newline="", encoding="utf-8"
    ) as file:

        return {
            pair_key(row): row
            for row in csv.DictReader(file)
        }


def save_reviews(reviews):

    REVIEW_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_file = REVIEW_FILE.with_suffix(".tmp")

    with temporary_file.open(
        "w", newline="", encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=REVIEW_FIELDS,
        )

        writer.writeheader()

        writer.writerows(reviews.values())

    temporary_file.replace(REVIEW_FILE)


def is_true(value):
    return str(value).lower() == "true"


def format_class(value):
    return value.replace("_", " ").title()


# ============================================================
# APPLICATION
# ============================================================

class DatasetReviewer:

    def __init__(self, root):

        self.root = root

        self.root.title(
            "NutriGoa | Dataset Reviewer"
        )

        self.root.geometry("1180x850")
        self.root.minsize(900, 720)

        self.root.configure(
            bg=BACKGROUND
        )

        self.candidates = load_candidates()
        self.reviews = load_reviews()

        self.filtered_candidates = []
        self.current_index = 0

        self.history = []

        self.photo_a = None
        self.photo_b = None

        self.images_available = False

        self.filter_var = tk.StringVar(
            value="Pending"
        )

        self.progress_var = tk.DoubleVar(
            value=0
        )

        self.configure_styles()
        self.build_interface()
        self.bind_shortcuts()
        self.apply_filter()

    # --------------------------------------------------------
    # STYLES
    # --------------------------------------------------------

    def configure_styles(self):

        style = ttk.Style()

        style.theme_use("clam")

        style.configure(
            "Review.Horizontal.TProgressbar",
            background=PRIMARY,
            troughcolor=BORDER,
            bordercolor=BORDER,
            lightcolor=PRIMARY,
            darkcolor=PRIMARY,
        )

        style.configure(
            "TCombobox",
            fieldbackground=SURFACE,
            background=SURFACE,
            foreground=TEXT,
            arrowcolor=TEXT,
            padding=5,
        )

        style.map(
            "TCombobox",
            fieldbackground=[
                ("readonly", SURFACE)
            ],
            foreground=[
                ("readonly", TEXT)
            ],
        )

    def make_label(
        self,
        parent,
        text="",
        size=11,
        color=TEXT,
        background=BACKGROUND,
        bold=False,
        **kwargs,
    ):

        return tk.Label(
            parent,
            text=text,
            font=(
                "Segoe UI",
                size,
                "bold" if bold else "normal",
            ),
            fg=color,
            bg=background,
            **kwargs,
        )

    def make_button(
        self,
        parent,
        text,
        command,
        background=SURFACE,
        foreground=TEXT,
    ):

        return tk.Button(
            parent,
            text=text,
            command=command,
            font=("Segoe UI", 10, "bold"),
            bg=background,
            fg=foreground,
            activebackground=BORDER,
            activeforeground=TEXT,
            disabledforeground=MUTED,
            relief="flat",
            bd=0,
            padx=14,
            pady=10,
            cursor="hand2",
        )

    # --------------------------------------------------------
    # INTERFACE
    # --------------------------------------------------------

    def build_interface(self):

        container = tk.Frame(
            self.root,
            bg=BACKGROUND,
            padx=20,
            pady=15,
        )

        container.pack(
            fill="both",
            expand=True,
        )

        header = tk.Frame(
            container,
            bg=BACKGROUND,
        )

        header.pack(fill="x")

        self.make_label(
            header,
            "NutriGoa",
            size=23,
            color=PRIMARY,
            bold=True,
        ).pack(side="left")

        self.make_label(
            header,
            "  /  Dataset Reviewer",
            size=15,
            color=MUTED,
        ).pack(side="left")

        self.progress_label = self.make_label(
            header,
            size=11,
            color=PRIMARY,
            bold=True,
        )

        self.progress_label.pack(
            side="right"
        )

        ttk.Progressbar(
            container,
            variable=self.progress_var,
            maximum=100,
            style="Review.Horizontal.TProgressbar",
        ).pack(
            fill="x",
            pady=(12, 15),
        )

        # Filter and navigation information

        toolbar = tk.Frame(
            container,
            bg=BACKGROUND,
        )

        toolbar.pack(fill="x")

        self.make_label(
            toolbar,
            "Review filter:",
            color=MUTED,
        ).pack(
            side="left",
            padx=(0, 10),
        )

        self.filter_box = ttk.Combobox(
            toolbar,
            textvariable=self.filter_var,
            state="readonly",
            width=22,
            values=[
                "Pending",
                "All Pairs",
                "Cross-Class",
                "Strong Matches",
                "Possible Matches",
                "Same Group",
                "Reviewed",
            ],
        )

        self.filter_box.pack(side="left")

        self.filter_box.bind(
            "<<ComboboxSelected>>",
            self.apply_filter,
        )

        self.position_label = self.make_label(
            toolbar,
            color=MUTED,
        )

        self.position_label.pack(
            side="right"
        )

        # Pair information

        self.match_label = self.make_label(
            container,
            size=12,
            color=WARNING,
            bold=True,
            wraplength=850,
        )

        self.match_label.pack(
            pady=12
        )

        # Image panels

        image_container = tk.Frame(
            container,
            bg=BACKGROUND,
        )

        image_container.pack(
            fill="both",
            expand=True,
        )

        image_container.columnconfigure(
            0, weight=1
        )

        image_container.columnconfigure(
            1, weight=1
        )

        image_container.rowconfigure(
            0, weight=1
        )

        (
            self.image_label_a,
            self.class_label_a,
            self.source_label_a,
        ) = self.create_image_panel(
            image_container,
            "IMAGE A",
            0,
        )

        (
            self.image_label_b,
            self.class_label_b,
            self.source_label_b,
        ) = self.create_image_panel(
            image_container,
            "IMAGE B",
            1,
        )

        # Review notes

        notes_frame = tk.Frame(
            container,
            bg=BACKGROUND,
        )

        notes_frame.pack(
            fill="x",
            pady=(12, 8),
        )

        self.make_label(
            notes_frame,
            "Review notes:",
            color=MUTED,
        ).pack(
            anchor="w",
            pady=(0, 5),
        )

        self.notes_entry = tk.Entry(
            notes_frame,
            bg=SURFACE,
            fg=TEXT,
            insertbackground=TEXT,
            relief="flat",
            font=("Segoe UI", 11),
        )

        self.notes_entry.pack(
            fill="x",
            ipady=7,
        )

        # Decision buttons

        actions = tk.Frame(
            container,
            bg=BACKGROUND,
        )

        actions.pack(
            fill="x",
            pady=8,
        )

        self.decision_buttons = []

        button_specs = [
            (
                "[1] Keep A",
                "keep_a",
                "#245C43",
            ),
            (
                "[2] Keep B",
                "keep_b",
                "#245C43",
            ),
            (
                "[3] Keep Both",
                "keep_both",
                SURFACE,
            ),
            (
                "[4] Exclude Both",
                "exclude_both",
                "#713D38",
            ),
        ]

        for index, spec in enumerate(
            button_specs
        ):

            label, decision, color = spec

            actions.columnconfigure(
                index,
                weight=1,
            )

            button = self.make_button(
                actions,
                label,
                lambda d=decision: self.review(d),
                background=color,
            )

            button.grid(
                row=0,
                column=index,
                sticky="ew",
                padx=4,
            )

            self.decision_buttons.append(
                button
            )

        # Navigation controls

        navigation = tk.Frame(
            container,
            bg=BACKGROUND,
        )

        navigation.pack(
            fill="x",
            pady=6,
        )

        self.make_button(
            navigation,
            "< Previous",
            self.previous_pair,
        ).pack(side="left")

        self.make_button(
            navigation,
            "Next >",
            self.next_pair,
        ).pack(
            side="left",
            padx=6,
        )

        self.make_button(
            navigation,
            "Skip",
            self.next_pair,
        ).pack(side="left")

        self.make_button(
            navigation,
            "Undo",
            self.undo_review,
        ).pack(side="right")

        self.make_button(
            navigation,
            "Summary",
            self.show_summary,
        ).pack(
            side="right",
            padx=6,
        )

        self.status_label = self.make_label(
            container,
            "Decisions are saved automatically.",
            color=MUTED,
            size=10,
            wraplength=850,
        )

        self.status_label.pack(
            pady=(8, 0)
        )

    def create_image_panel(
        self,
        parent,
        heading,
        column,
    ):

        panel = tk.Frame(
            parent,
            bg=SURFACE,
            padx=12,
            pady=12,
            highlightthickness=1,
            highlightbackground=BORDER,
        )

        panel.grid(
            row=0,
            column=column,
            sticky="nsew",
            padx=5,
        )

        self.make_label(
            panel,
            heading,
            size=10,
            color=MUTED,
            background=SURFACE,
            bold=True,
        ).pack(anchor="w")

        image_label = tk.Label(
            panel,
            bg=SURFACE,
            fg=MUTED,
            text="No image",
        )

        image_label.pack(
            fill="both",
            expand=True,
            pady=8,
        )

        class_label = self.make_label(
            panel,
            size=16,
            color=PRIMARY,
            background=SURFACE,
            bold=True,
        )

        class_label.pack()

        source_label = self.make_label(
            panel,
            size=9,
            color=MUTED,
            background=SURFACE,
            wraplength=420,
            justify="center",
        )

        source_label.pack(
            pady=(5, 0)
        )

        return (
            image_label,
            class_label,
            source_label,
        )

    # --------------------------------------------------------
    # FILTERING
    # --------------------------------------------------------

    def apply_filter(self, event=None):

        selected = self.filter_var.get()

        filtered = []

        for row in self.candidates:

            reviewed = (
                pair_key(row) in self.reviews
            )

            if selected == "Pending":
                include = not reviewed

            elif selected == "Reviewed":
                include = reviewed

            elif selected == "Cross-Class":
                include = is_true(
                    row["label_conflict_candidate"]
                )

            elif selected == "Strong Matches":
                include = (
                    row["match_type"]
                    in {"strong", "exact"}
                )

            elif selected == "Possible Matches":
                include = (
                    row["match_type"] == "possible"
                )

            elif selected == "Same Group":
                include = is_true(
                    row["same_group"]
                )

            else:
                include = True

            if include:
                filtered.append(row)

        self.filtered_candidates = filtered

        self.current_index = 0

        self.display_pair()

    # --------------------------------------------------------
    # IMAGE PREVIEW
    # --------------------------------------------------------

    def load_preview(self, relative_path):

        path = (
            ROOT_DIR / relative_path
        ).resolve()

        if not path.is_relative_to(
            RAW_DIR.resolve()
        ):
            raise ValueError(
                "Invalid image path"
            )

        with Image.open(path) as image:

            image = ImageOps.exif_transpose(
                image
            ).convert("RGB")

            image.thumbnail(
                PREVIEW_SIZE,
                Image.Resampling.LANCZOS,
            )

            return ImageTk.PhotoImage(
                image
            )

    def current_pair(self):

        if not self.filtered_candidates:
            return None

        return self.filtered_candidates[
            self.current_index
        ]

    def display_pair(self):

        self.update_progress()

        row = self.current_pair()

        self.notes_entry.delete(
            0, tk.END
        )

        self.images_available = False

        if row is None:

            self.position_label.config(
                text="No matching pairs"
            )

            self.match_label.config(
                text="No pairs to review"
            )

            self.image_label_a.config(
                image="",
                text="No image",
            )

            self.image_label_b.config(
                image="",
                text="No image",
            )

            self.class_label_a.config(text="")
            self.class_label_b.config(text="")
            self.source_label_a.config(text="")
            self.source_label_b.config(text="")

            self.set_decision_state(False)

            return

        self.position_label.config(
            text=(
                f"Pair {self.current_index + 1}"
                f" / {len(self.filtered_candidates)}"
            )
        )

        conflict = is_true(
            row["label_conflict_candidate"]
        )

        same_group = is_true(
            row["same_group"]
        )

        description = (
            f"Distance: {row['hamming_distance']}/64"
            f"  |  {row['match_type'].title()} match"
            f"  |  "
            f"{'Cross-class' if conflict else 'Same class'}"
            f"  |  "
            f"{'Same group' if same_group else 'Different groups'}"
        )

        self.match_label.config(
            text=description,
            fg=DANGER if conflict else WARNING,
        )

        self.class_label_a.config(
            text=format_class(
                row["class_a"]
            )
        )

        self.class_label_b.config(
            text=format_class(
                row["class_b"]
            )
        )

        self.source_label_a.config(
            text=(
                f"{row['source_a']}\n"
                f"Original split: {row['split_a']}"
            )
        )

        self.source_label_b.config(
            text=(
                f"{row['source_b']}\n"
                f"Original split: {row['split_b']}"
            )
        )

        try:

            self.photo_a = self.load_preview(
                row["image_a"]
            )

            self.photo_b = self.load_preview(
                row["image_b"]
            )

            self.image_label_a.config(
                image=self.photo_a,
                text="",
            )

            self.image_label_b.config(
                image=self.photo_b,
                text="",
            )

            self.images_available = True

        except (OSError, ValueError) as error:

            self.image_label_a.config(
                image="",
                text="Image unavailable",
            )

            self.image_label_b.config(
                image="",
                text="Image unavailable",
            )

            self.status_label.config(
                text=str(error),
                fg=DANGER,
            )

            self.set_decision_state(False)

            return

        previous_review = self.reviews.get(
            pair_key(row)
        )

        if previous_review:

            self.notes_entry.insert(
                0,
                previous_review.get("notes", ""),
            )

            decision = previous_review["decision"]

            self.status_label.config(
                text=(
                    "Saved decision: "
                    f"{DECISIONS.get(decision, decision)}"
                ),
                fg=PRIMARY,
            )

        else:

            self.status_label.config(
                text="Awaiting review decision",
                fg=MUTED,
            )

        self.set_decision_state(True)

    def set_decision_state(self, enabled):

        state = (
            "normal" if enabled else "disabled"
        )

        for button in self.decision_buttons:

            button.config(state=state)

    # --------------------------------------------------------
    # REVIEW DECISIONS
    # --------------------------------------------------------

    def review(self, decision):

        row = self.current_pair()

        if (
            row is None
            or not self.images_available
            or decision not in DECISIONS
        ):
            return

        key = pair_key(row)

        previous = self.reviews.get(key)

        updated_reviews = dict(
            self.reviews
        )

        updated_reviews[key] = {
            "image_a": row["image_a"],
            "image_b": row["image_b"],
            "class_a": row["class_a"],
            "class_b": row["class_b"],
            "decision": decision,
            "notes": self.notes_entry.get().strip(),
            "reviewed_at": datetime.now(
                timezone.utc
            ).isoformat(),
        }

        try:

            save_reviews(updated_reviews)

        except OSError as error:

            messagebox.showerror(
                "Save failed",
                str(error),
            )

            return

        self.history.append(
            (key, previous)
        )

        self.reviews = updated_reviews

        if self.filter_var.get() == "Pending":

            self.filtered_candidates.pop(
                self.current_index
            )

            if self.filtered_candidates:

                self.current_index = min(
                    self.current_index,
                    len(self.filtered_candidates) - 1,
                )

            else:

                self.current_index = 0

        else:

            self.current_index = min(
                self.current_index + 1,
                len(self.filtered_candidates) - 1,
            )

        self.display_pair()

        self.status_label.config(
            text=(
                f"Saved: {DECISIONS[decision]}"
            ),
            fg=PRIMARY,
        )

    def undo_review(self):

        if not self.history:

            self.status_label.config(
                text="No decisions to undo in this session.",
                fg=MUTED,
            )

            return

        key, previous = self.history[-1]

        updated_reviews = dict(
            self.reviews
        )

        if previous is None:

            updated_reviews.pop(
                key, None
            )

        else:

            updated_reviews[key] = previous

        try:

            save_reviews(updated_reviews)

        except OSError as error:

            messagebox.showerror(
                "Undo failed",
                str(error),
            )

            return

        self.history.pop()

        self.reviews = updated_reviews

        self.apply_filter()

        for index, row in enumerate(
            self.filtered_candidates
        ):

            if pair_key(row) == key:

                self.current_index = index
                break

        self.display_pair()

        self.status_label.config(
            text="Previous decision undone.",
            fg=WARNING,
        )

    # --------------------------------------------------------
    # NAVIGATION
    # --------------------------------------------------------

    def next_pair(self):

        if not self.filtered_candidates:
            return

        self.current_index = (
            self.current_index + 1
        ) % len(self.filtered_candidates)

        self.display_pair()

    def previous_pair(self):

        if not self.filtered_candidates:
            return

        self.current_index = (
            self.current_index - 1
        ) % len(self.filtered_candidates)

        self.display_pair()

    def update_progress(self):

        total = len(self.candidates)

        reviewed = sum(
            pair_key(row) in self.reviews
            for row in self.candidates
        )

        percentage = (
            reviewed / total * 100
            if total
            else 0
        )

        self.progress_var.set(
            percentage
        )

        self.progress_label.config(
            text=(
                f"{reviewed}/{total} reviewed"
                f" ({percentage:.1f}%)"
            )
        )

    # --------------------------------------------------------
    # SUMMARY
    # --------------------------------------------------------

    def show_summary(self):

        active_reviews = [
            self.reviews[pair_key(row)]
            for row in self.candidates
            if pair_key(row) in self.reviews
        ]

        counts = Counter(
            row["decision"]
            for row in active_reviews
        )

        total = len(self.candidates)
        reviewed = len(active_reviews)

        lines = [
            f"Total pairs: {total}",
            f"Reviewed: {reviewed}",
            f"Pending: {total - reviewed}",
            "",
        ]

        for decision, label in DECISIONS.items():

            lines.append(
                f"{label}: {counts[decision]}"
            )

        lines.extend([
            "",
            "Original images deleted: 0",
            "",
            "Pair decisions must be reconciled",
            "before generating the cleaned dataset.",
        ])

        messagebox.showinfo(
            "Review Summary",
            "\n".join(lines),
        )

    # --------------------------------------------------------
    # KEYBOARD SHORTCUTS
    # --------------------------------------------------------

    def bind_shortcuts(self):

        shortcuts = {
            "1": lambda: self.review("keep_a"),
            "2": lambda: self.review("keep_b"),
            "3": lambda: self.review("keep_both"),
            "4": lambda: self.review("exclude_both"),
            "Left": self.previous_pair,
            "Right": self.next_pair,
            "space": self.next_pair,
            "Control-z": self.undo_review,
        }

        for key, callback in shortcuts.items():

            self.root.bind(
                f"<{key}>",
                lambda event, action=callback:
                    self.handle_shortcut(event, action),
            )

    def handle_shortcut(self, event, action):

        # Do not trigger review actions while typing notes.
        if isinstance(
            self.root.focus_get(),
            (tk.Entry, ttk.Entry, ttk.Combobox),
        ):
            return

        action()

        return "break"


# ============================================================
# ENTRY POINT
# ============================================================

def main():

    root = tk.Tk()

    try:

        DatasetReviewer(root)

    except (OSError, ValueError, KeyError) as error:

        messagebox.showerror(
            "NutriGoa Dataset Reviewer",
            str(error),
        )

        root.destroy()
        return

    root.mainloop()


if __name__ == "__main__":
    main()
