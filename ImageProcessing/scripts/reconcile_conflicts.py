
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from generate_cleaned_dataset import (
    read_csv,
    write_csv,
    validate_manifest,
    validate_reviews,
    collect_votes,
    identify_conflicts,
    MANIFEST_FILE,
    CANDIDATE_FILE,
    REVIEW_FILE,
    RESOLUTION_FILE,
    REVIEW_DIR,
)


# ============================================================
# CONFIGURATION
# ============================================================

PROPOSAL_FILE = REVIEW_DIR / "proposed_resolutions.csv"
GROUP_REPORT = REVIEW_DIR / "duplicate_groups.csv"
SUMMARY_FILE = REVIEW_DIR / "reconciliation_summary.json"


# ============================================================
# GRAPH CONSTRUCTION
# ============================================================

def build_graph(reviews):

    graph = defaultdict(set)
    hard_exclusions = set()
    keep_both_pairs = []
    cross_class_images = set()

    for row in reviews.values():

        a = row["image_a"]
        b = row["image_b"]
        decision = row["decision"]

        if row["class_a"] != row["class_b"]:
            cross_class_images.update((a, b))

        if decision in {"keep_a", "keep_b"}:

            graph[a].add(b)
            graph[b].add(a)

        elif decision == "exclude_both":

            hard_exclusions.update((a, b))

        elif decision == "keep_both":

            keep_both_pairs.append((a, b))

    return (
        graph,
        hard_exclusions,
        keep_both_pairs,
        cross_class_images,
    )


def connected_components(graph, nodes):

    visited = set()
    components = []

    for start in sorted(nodes):

        if start in visited:
            continue

        stack = [start]
        component = set()

        while stack:

            node = stack.pop()

            if node in visited:
                continue

            visited.add(node)
            component.add(node)

            stack.extend(
                graph.get(node, set()) - visited
            )

        components.append(component)

    return components


# ============================================================
# CONFLICT RECONCILIATION
# ============================================================

def reconcile(
    manifest,
    votes,
    conflicts,
    graph,
    hard_exclusions,
    keep_both_pairs,
    cross_class_images,
):

    conflict_paths = {
        row["relative_path"]
        for row in conflicts
    }

    components = connected_components(
        graph,
        votes.keys(),
    )

    final_decisions = {}
    group_ids = {}
    reasons = {}
    warnings = defaultdict(set)

    protected_images = {
        path
        for pair in keep_both_pairs
        for path in pair
    }

    group_rows = []

    for index, component in enumerate(
        components, start=1
    ):

        group_id = f"GROUP_{index:04d}"

        retained = set()
        excluded = set()

        for path in component:

            group_ids[path] = group_id

            counts = votes[path]

            if path in hard_exclusions:

                excluded.add(path)
                reasons[path] = "explicit_exclude_both"

                if counts["keep"]:
                    warnings[path].add(
                        "exclude_both_conflicts_with_keep"
                    )

            elif (
                counts["exclude"] > 0
                and counts["keep"] == 0
            ):

                excluded.add(path)
                reasons[path] = "exclude_only"

            elif (
                counts["keep"] > 0
                and counts["exclude"] == 0
            ):

                retained.add(path)
                reasons[path] = "keep_only"

        # Preserve unambiguous decisions and flag
        # any unexpected incompatibility.

        for path in retained:

            if graph[path] & retained:

                warnings[path].add(
                    "incompatible_keep_only_decisions"
                )

        remaining = (
            component - retained - excluded
        )

        # Prioritize keep-both evidence, manual
        # preferences and larger image dimensions.
        # Filename is only a deterministic tie-breaker.

        def priority(path):

            record = manifest[path]
            counts = votes[path]

            pixels = (
                int(record["width"])
                * int(record["height"])
            )

            return (
                -(path in protected_images),
                -(counts["keep"] - counts["exclude"]),
                -counts["keep"],
                -pixels,
                path,
            )

        for path in sorted(
            remaining,
            key=priority,
        ):

            retained_neighbors = (
                graph[path] & retained
            )

            if retained_neighbors:

                excluded.add(path)

                reasons[path] = (
                    "duplicate_of_retained_image"
                )

            else:

                retained.add(path)

                reasons[path] = (
                    "preferred_duplicate_candidate"
                )

        # Detect potentially unsafe automatic outcomes.

        if not retained:

            for path in component:

                if path in conflict_paths:

                    warnings[path].add(
                        "no_image_retained_in_group"
                    )

        for path in component:

            if path in cross_class_images:

                warnings[path].add(
                    "cross_class_review"
                )

            if (
                path in protected_images
                and path in excluded
            ):

                warnings[path].add(
                    "keep_both_image_excluded"
                )

            final_decisions[path] = (
                "keep"
                if path in retained
                else "exclude"
            )

        class_labels = sorted({
            manifest[path]["class_label"]
            for path in component
        })

        if len(class_labels) > 1:

            for path in component:

                warnings[path].add(
                    "mixed_class_group"
                )

        group_rows.append({
            "group_id": group_id,
            "classes": ";".join(class_labels),
            "total_images": len(component),
            "retained_images": len(retained),
            "excluded_images": len(excluded),
            "conflicting_images": len(
                component & conflict_paths
            ),
            "manual_review_required": any(
                warnings[path]
                for path in component
            ),
        })

    # Propagate warnings throughout affected groups.

    flagged_groups = {
        group_ids[path]
        for path, flags in warnings.items()
        if flags
    }

    proposals = []

    for conflict in conflicts:

        path = conflict["relative_path"]

        requires_review = (
            group_ids[path] in flagged_groups
        )

        flags = set(warnings[path])

        if requires_review and not flags:

            flags.add(
                "related_group_requires_review"
            )

        proposals.append({
            **conflict,
            "group_id": group_ids[path],
            "proposed_decision": final_decisions[path],
            "reason": reasons[path],
            "manual_review_required": requires_review,
            "warnings": ";".join(sorted(flags)),
            "final_decision": "",
            "notes": "",
        })

    return (
        proposals,
        group_rows,
        final_decisions,
        warnings,
    )


# ============================================================
# PROPOSAL VALIDATION
# ============================================================

def validate_proposals(
    reviews,
    final_decisions,
):

    retained_duplicate_pairs = []

    for row in reviews.values():

        if row["decision"] not in {
            "keep_a", "keep_b"
        }:
            continue

        a = row["image_a"]
        b = row["image_b"]

        if (
            final_decisions[a] == "keep"
            and final_decisions[b] == "keep"
        ):

            retained_duplicate_pairs.append({
                "image_a": a,
                "image_b": b,
            })

    return retained_duplicate_pairs


# ============================================================
# MAIN
# ============================================================

def main():

    print("\nNutriGoa Graph-Based Reconciliation")
    print("=" * 60)

    records, _ = read_csv(MANIFEST_FILE)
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

    (
        graph,
        hard_exclusions,
        keep_both_pairs,
        cross_class_images,
    ) = build_graph(review_map)

    (
        proposals,
        groups,
        final_decisions,
        warnings,
    ) = reconcile(
        manifest,
        votes,
        conflicts,
        graph,
        hard_exclusions,
        keep_both_pairs,
        cross_class_images,
    )

    remaining_duplicates = validate_proposals(
        review_map,
        final_decisions,
    )

    automatic = [
        row for row in proposals
        if not row["manual_review_required"]
    ]

    manual = [
        row for row in proposals
        if row["manual_review_required"]
    ]

    excluded = {
        path
        for path, decision
        in final_decisions.items()
        if decision == "exclude"
    }

    retained = [
        row
        for path, row in manifest.items()
        if path not in excluded
    ]

    original_counts = Counter(
        row["class_label"]
        for row in records
    )

    retained_counts = Counter(
        row["class_label"]
        for row in retained
    )

    # Avoid overwriting completed proposal reviews.

    if PROPOSAL_FILE.exists():

        existing, _ = read_csv(PROPOSAL_FILE)

        if any(
            row.get("final_decision", "").strip()
            or row.get("notes", "").strip()
            for row in existing
        ):

            raise SystemExit(
                "Existing proposal decisions found. "
                "Back up proposed_resolutions.csv "
                "before generating new proposals."
            )

    write_csv(
        PROPOSAL_FILE,
        proposals,
        [
            "relative_path",
            "class_label",
            "source_name",
            "source_group",
            "keep_votes",
            "exclude_votes",
            "group_id",
            "proposed_decision",
            "reason",
            "manual_review_required",
            "warnings",
            "final_decision",
            "notes",
        ],
    )

    write_csv(
        GROUP_REPORT,
        groups,
        [
            "group_id",
            "classes",
            "total_images",
            "retained_images",
            "excluded_images",
            "conflicting_images",
            "manual_review_required",
        ],
    )

    summary = {
        "original_images": len(records),
        "reviewed_pairs": len(review_map),
        "conflicting_images": len(conflicts),
        "duplicate_graph_groups": len(groups),
        "groups_with_conflicts": sum(
            row["conflicting_images"] > 0
            for row in groups
        ),
        "automatic_proposals": len(automatic),
        "manual_review_proposals": len(manual),
        "groups_requiring_review": sum(
            row["manual_review_required"]
            for row in groups
        ),
        "explicit_exclude_both_images": len(
            hard_exclusions
        ),
        "images_with_warnings": sum(
            bool(flags)
            for flags in warnings.values()
        ),
        "retained_duplicate_pairs": len(
            remaining_duplicates
        ),
        "proposed_exclusions": len(excluded),
        "proposed_retained_images": len(retained),
        "proposed_class_counts": dict(
            retained_counts
        ),
        "images_deleted": 0,
        "resolutions_applied": 0,
    }

    SUMMARY_FILE.write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8",
    )

    print("\nReconciliation Summary")
    print("=" * 60)

    for key, value in summary.items():

        if isinstance(value, dict):
            continue

        print(f"{key:<35}: {value}")

    print("\nProposed Dataset Distribution")
    print("=" * 60)

    print(
        f"{'Class':<20}"
        f"{'Raw':>8}"
        f"{'Retained':>10}"
        f"{'Excluded':>10}"
    )

    for label in sorted(original_counts):

        original = original_counts[label]
        remaining = retained_counts[label]

        print(
            f"{label:<20}"
            f"{original:>8}"
            f"{remaining:>10}"
            f"{original - remaining:>10}"
        )

    print("\nGenerated Reports")
    print("=" * 60)

    print(PROPOSAL_FILE)
    print(GROUP_REPORT)
    print(SUMMARY_FILE)

    print("\nPROPOSAL MODE ONLY")
    print("No raw images modified.")
    print("No original review decisions modified.")
    print("No conflict resolutions applied.")

    if remaining_duplicates:

        print(
            "WARNING: Retained duplicate pairs "
            "require further reconciliation."
        )


if __name__ == "__main__":
    main()
