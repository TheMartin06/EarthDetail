"""Human-readable QA report generation."""

from __future__ import annotations

from collections import Counter
from typing import Iterable

from earthdetail.models import Finding


def render_report(findings: Iterable[Finding], source: str) -> str:
    rows = list(findings)
    counts = Counter(item.severity for item in rows)
    lines = [
        "# EarthDetail validation report", "",
        f"- Source: `{source}`",
        f"- Findings: {len(rows)}",
        f"- Errors: {counts['error']}",
        f"- Warnings: {counts['warning']}",
        f"- Info: {counts['info']}", "", "## Findings", "",
    ]
    if not rows:
        lines.append("No structural issues detected by the current basic validator.")
    for item in rows:
        suffix = f" (feature `{item.feature_id}`)" if item.feature_id is not None else ""
        lines.append(f"- **{item.severity.upper()} — {item.code}**{suffix}: {item.message}")
    lines += ["", "> This report checks basic GeoJSON structure only. It does not establish positional accuracy, completeness, source licensing, or suitability for OSM import.", ""]
    return "\n".join(lines)
