"""Human-readable rendering for cross-source comparison results."""
from __future__ import annotations

from earthdetail.compare import ComparisonResult


def _cell(value: object) -> str:
    """Keep values on one Markdown table row and escape table separators."""
    return str(value).replace("|", r"\|").replace("\r", " ").replace("\n", " ")


def render_comparison_report(
    result: ComparisonResult,
    left_name: str = "Source A",
    right_name: str = "Source B",
) -> str:
    """Render a concise Markdown report without upgrading candidates to facts."""
    exact = result.exact_matches
    possible = result.possible_matches

    lines = [
        "# Cross-source comparison",
        "",
        f"- **Source A:** {_cell(left_name)} ({result.left_count} features)",
        f"- **Source B:** {_cell(right_name)} ({result.right_count} features)",
        f"- **Exact geometry matches:** {len(exact)}",
        f"- **Possible spatial candidates:** {len(possible)}",
        f"- **Only in source A:** {len(result.left_only)}",
        f"- **Only in source B:** {len(result.right_only)}",
        "",
        "## Exact geometry matches",
        "",
        "| Source A feature | Source B feature | Classification |",
        "|---|---|---|",
    ]
    if exact:
        lines.extend(
            f"| {_cell(item.left_id)} | {_cell(item.right_id)} | Exact geometry |"
            for item in exact
        )
    else:
        lines.append("| — | — | No exact matches |")

    lines.extend([
        "",
        "## Possible spatial candidates — require human review",
        "",
        "| Source A feature | Source B feature | Bounding-box overlap | Approx. envelope distance (m) |",
        "|---|---|---:|---:|",
    ])
    if possible:
        for item in possible:
            distance = "—" if item.envelope_distance_m is None else f"{item.envelope_distance_m:.2f}"
            lines.append(
                f"| {_cell(item.left_id)} | {_cell(item.right_id)} | "
                f"{item.overlap_ratio:.6f} | {distance} |"
            )
    else:
        lines.append("| — | — | — | No possible candidates |")

    for heading, values in (
        ("Only in source A", result.left_only),
        ("Only in source B", result.right_only),
    ):
        lines.extend(["", f"## {heading}", ""])
        if values:
            lines.extend(f"- { _cell(value) }" for value in values)
        else:
            lines.append("- None")

    lines.extend([
        "",
        "## Limitations and review guidance",
        "",
        "Possible spatial candidates are screening results, not confirmed duplicates or "
        "verified equivalences. Inspect the original geometries and source attributes "
        "before making any decision. This report does not modify either source and "
        "does not create an OpenStreetMap changeset.",
        "",
    ])
    return "\n".join(lines)
