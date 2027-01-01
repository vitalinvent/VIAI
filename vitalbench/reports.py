from __future__ import annotations

import csv
import html
import json
from datetime import datetime, timezone
from pathlib import Path

from .console import fmt_metric
from .models import TestResult
from .registry import TESTS
from .scoring import calculate_viaiscore, metric_ratio


def export_reports(latest: dict[str, TestResult], output_dir: Path, history: list[dict] | None = None) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    score, coverage, count = calculate_viaiscore(TESTS, latest.values())
    records = []
    for spec in TESTS:
        result = latest.get(spec.id)
        ratio = metric_ratio(spec, result) if result else None
        records.append({
            "test_id": spec.id,
            "title": spec.title,
            "category": spec.category,
            "status": result.status if result else "NOT_RUN",
            "metric": fmt_metric(result, spec) if result else "—",
            "metrics": result.metrics if result else {},
            "viai_parrots": 100.0 * ratio if ratio is not None else None,
            "duration_s": result.duration_s if result else None,
            "message": result.message if result else "",
        })
    payload = {
        "project": "VIAI",
        "version": "0.4.0",
        "normalizer_version": "viaiscore-v2",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "viaiscore": score,
        "viaiscore_unit": "VIAI parrots",
        "coverage_percent": coverage,
        "scored_tests": count,
        "aggregation": "latest successful result per test on this local hardware profile",
        "tests": records,
        "history": history or [],
    }
    json_path = output_dir / f"viaiscore-{stamp}.json"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    csv_path = output_dir / f"viaiscore-{stamp}.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["test_id", "title", "category", "status", "metric", "viai_parrots", "duration_s", "message"])
        writer.writeheader()
        for item in records:
            writer.writerow({key: item[key] for key in writer.fieldnames})

    md_path = output_dir / f"viaiscore-{stamp}.md"
    lines = [
        "# VIAI — VIAISCORE report",
        "",
        f"- **VIAISCORE:** {score:.2f} VIAI parrots" if score is not None else "- **VIAISCORE:** not calculated",
        f"- **Coverage:** {coverage:.1f}%",
        f"- **Scored tests:** {count}",
        f"- **Normalizer:** `viaiscore-v2`",
        "",
        "| Test | Status | Result | VIAI parrots | Time |",
        "|---|---:|---|---:|---:|",
    ]
    for item in records:
        points = f"{item['viai_parrots']:.1f}" if item["viai_parrots"] is not None else "—"
        duration = f"{item['duration_s']:.2f}s" if item["duration_s"] is not None else "—"
        lines.append(f"| {item['title']} | {item['status']} | {item['metric']} | {points} | {duration} |")
        if item["message"]:
            lines.append(f"\n> {item['message']}\n")
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    svg_path = output_dir / f"viaiscore-{stamp}.svg"
    score_items = [(item["title"], item["viai_parrots"]) for item in records if item["viai_parrots"] is not None]
    width, row_height, left, right = 1100, 34, 360, 140
    height = 100 + max(1, len(score_items)) * row_height
    max_value = max([100.0] + [float(value) for _, value in score_items])
    usable = width - left - right
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="38" font-family="Arial" font-size="25" font-weight="bold">VIAI — VIAI parrots per test</text>',
        f'<line x1="{left + usable * 100 / max_value:.1f}" y1="55" x2="{left + usable * 100 / max_value:.1f}" y2="{height - 20}" stroke="#444" stroke-dasharray="5,5"/>',
        f'<text x="{left + usable * 100 / max_value + 6:.1f}" y="70" font-family="Arial" font-size="12">Baseline = 100</text>',
    ]
    for idx, (name, value) in enumerate(score_items):
        y = 90 + idx * row_height
        bar = usable * float(value) / max_value
        svg.append(f'<text x="{left - 12}" y="{y + 17}" text-anchor="end" font-family="Arial" font-size="14">{html.escape(name[:48])}</text>')
        svg.append(f'<rect x="{left}" y="{y}" width="{bar:.1f}" height="22" rx="3" fill="#4778a8"/>')
        svg.append(f'<text x="{left + bar + 8:.1f}" y="{y + 17}" font-family="Arial" font-size="13">{float(value):.1f}</text>')
    svg.append("</svg>")
    svg_path.write_text("\n".join(svg), encoding="utf-8")

    history_path = output_dir / f"viaiscore-history-{stamp}.svg"
    points = [item for item in (history or []) if item.get("score") is not None]
    points = list(reversed(points[-20:]))
    h_width, h_height = 1100, 420
    plot_left, plot_top, plot_width, plot_height = 80, 90, 960, 250
    max_score = max([100.0] + [float(item["score"]) for item in points])
    coordinates = []
    if points:
        for index, item in enumerate(points):
            x = plot_left + (plot_width * index / max(1, len(points) - 1))
            y = plot_top + plot_height - (float(item["score"]) / max_score * plot_height)
            coordinates.append((x, y, item))
    history_svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{h_width}" height="{h_height}" viewBox="0 0 {h_width} {h_height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="42" font-family="Arial" font-size="25" font-weight="bold">VIAI history — latest benchmark runs</text>',
        f'<line x1="{plot_left}" y1="{plot_top + plot_height - 100 / max_score * plot_height:.1f}" x2="{plot_left + plot_width}" y2="{plot_top + plot_height - 100 / max_score * plot_height:.1f}" stroke="#444" stroke-dasharray="5,5"/>',
        f'<text x="{plot_left + plot_width + 8}" y="{plot_top + plot_height - 100 / max_score * plot_height + 4:.1f}" font-family="Arial" font-size="12">100 baseline</text>',
    ]
    if coordinates:
        polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in coordinates)
        history_svg.append(f'<polyline points="{polyline}" fill="none" stroke="#4778a8" stroke-width="3"/>')
        for x, y, item in coordinates:
            history_svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#4778a8"/>')
            history_svg.append(f'<text x="{x:.1f}" y="{y - 10:.1f}" text-anchor="middle" font-family="Arial" font-size="12">{float(item["score"]):.1f}</text>')
        history_svg.append(f'<text x="{plot_left}" y="385" font-family="Arial" font-size="12">{html.escape(str(points[0].get("created_at", ""))[:10])}</text>')
        history_svg.append(f'<text x="{plot_left + plot_width}" y="385" text-anchor="end" font-family="Arial" font-size="12">{html.escape(str(points[-1].get("created_at", ""))[:10])}</text>')
    else:
        history_svg.append('<text x="550" y="220" text-anchor="middle" font-family="Arial" font-size="18">No benchmark history available yet</text>')
    history_svg.append("</svg>")
    history_path.write_text("\n".join(history_svg), encoding="utf-8")
    return [json_path, csv_path, md_path, svg_path, history_path]
