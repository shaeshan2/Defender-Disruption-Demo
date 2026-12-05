#!/usr/bin/env python3
"""Build publication-facing SVG figures from frozen blue_policy_v2 CSVs.

Stdlib only. Does not re-run experiments, recalibrate, or alter raw episode CSVs.
All plotted values are copied from existing Stage 4/5 analysis artifacts.
Paired-bootstrap / clustered intervals are drawn only where those CSVs already
provide them — absolute level CIs are not invented.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
V2 = ROOT / "outputs" / "blue_policy_v2"
OUT = ROOT / "assets" / "figures"

# Consistent policy colors (match existing section7 / Pareto SVGs).
COLORS = {
    "immediate": "#b4483c",
    "gather": "#2f6d8c",
    "staged": "#4a7c59",
}
ORDER = ("immediate", "gather", "staged")
LABELS = {
    "immediate": "Immediate",
    "gather": "Gather",
    "staged": "Staged",
}


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def esc(text: object) -> str:
    return (str(text)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;"))


def svg_wrap(width: int, height: int, body: str, title: str, desc: str) -> str:
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">\n'
        f'<title id="title">{esc(title)}</title>\n'
        f'<desc id="desc">{esc(desc)}</desc>\n'
        f'<rect width="100%" height="100%" fill="#f7f7f4"/>\n'
        f'{body}\n</svg>\n'
    )


def text(x, y, content, *, size=12, anchor="start", weight="normal", fill="#222"):
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
        f'font-family="IBM Plex Sans, Segoe UI, Helvetica, Arial, sans-serif" '
        f'font-weight="{weight}" fill="{fill}">{esc(content)}</text>'
    )


def line(x1, y1, x2, y2, *, stroke="#888", width=1, dash=None):
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="{stroke}" stroke-width="{width}"{dash_attr}/>'
    )


def rect(x, y, w, h, *, fill, stroke=None):
    stroke_attr = f' stroke="{stroke}" stroke-width="1"' if stroke else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"{stroke_attr}/>'


def build_provocation_loss(rows: list[dict], paired: list[dict]) -> str:
    vals = {r["blue"]: float(r["blue_loss_per_100"])
            for r in rows if r["case"] == "provocation"}
    eps = {r["blue"]: int(r["episodes"])
           for r in rows if r["case"] == "provocation"}
    width, height = 720, 460
    left, right, top, bottom = 70, 40, 70, 120
    plot_w = width - left - right
    plot_h = height - top - bottom
    ymax = 40.0
    bar_w = 70
    gap = plot_w / len(ORDER)

    parts = [
        text(width / 2, 28, "Figure 1. Provocation blue-only work loss (synthetic)",
             size=16, anchor="middle", weight="600"),
        text(width / 2, 48,
             "Scripted misleading-alert provocation · Blue-only lost work / 100 attempts",
             size=12, anchor="middle", fill="#555"),
        line(left, top, left, top + plot_h, stroke="#666"),
        line(left, top + plot_h, left + plot_w, top + plot_h, stroke="#666"),
    ]
    for tick in range(0, 41, 10):
        y = top + plot_h - (tick / ymax) * plot_h
        parts.append(line(left, y, left + plot_w, y, stroke="#ddd"))
        parts.append(text(left - 8, y + 4, str(tick), size=11, anchor="end", fill="#555"))
    parts.append(text(18, top + plot_h / 2, "Blue-only loss / 100 attempts",
                      size=12, anchor="middle", fill="#444"))
    # Rotate label via transform
    parts[-1] = (
        f'<text x="18" y="{top + plot_h / 2}" text-anchor="middle" font-size="12" '
        f'font-family="IBM Plex Sans, Segoe UI, Helvetica, Arial, sans-serif" fill="#444" '
        f'transform="rotate(-90 18,{top + plot_h / 2})">'
        f'Blue-only loss / 100 attempts</text>'
    )

    for i, blue in enumerate(ORDER):
        cx = left + gap * (i + 0.5)
        h = (vals[blue] / ymax) * plot_h
        x = cx - bar_w / 2
        y = top + plot_h - h
        parts.append(rect(x, y, bar_w, h, fill=COLORS[blue]))
        parts.append(text(cx, y - 8, f"{vals[blue]:.2f}", size=12, anchor="middle",
                          weight="600"))
        parts.append(text(cx, top + plot_h + 18, LABELS[blue], size=13, anchor="middle",
                          weight="600", fill=COLORS[blue]))
        parts.append(text(cx, top + plot_h + 34, f"n={eps[blue]} eps",
                          size=10, anchor="middle", fill="#666"))

    # Paired-diff annotations already computed in analysis CSVs.
    diffs = {
        (r["blue_a"], r["blue_b"]): r
        for r in paired
        if r["case_slice"] == "provocation" and r["metric"] == "blue_loss_per_100"
    }
    ig = diffs[("immediate", "gather")]
    gs = diffs[("gather", "staged")]
    note = (
        f"Paired bootstrap mean diffs (matched case/target/quality/seed; "
        f"n_pairs={ig['n_pairs']}; 2000 reps; seed 20261202): "
        f"Immediate−Gather {float(ig['mean_diff']):.3f} "
        f"[{float(ig['ci_low']):.3f}, {float(ig['ci_high']):.3f}]; "
        f"Gather−Staged {float(gs['mean_diff']):.3f} "
        f"[{float(gs['ci_low']):.3f}, {float(gs['ci_high']):.3f}]. "
        f"Containment undefined (0 attack attempts). Absolute bars have no invented CI."
    )
    parts.append(text(width / 2, height - 28, note, size=10, anchor="middle", fill="#555"))
    parts.append(text(width / 2, height - 12,
                      "Source: outputs/blue_policy_v2/summary_by_case_blue.csv + "
                      "paired_policy_comparisons.csv",
                      size=9, anchor="middle", fill="#777"))
    return svg_wrap(width, height, "\n".join(parts),
                    "Provocation blue-only work loss",
                    "Bar chart of Blue-only legitimate-work loss per 100 attempts "
                    "under scripted provocation for Immediate, Gather, and Staged.")


def build_genuine_containment(rows: list[dict], paired: list[dict]) -> str:
    vals = {r["blue"]: float(r["containment_per_100_attack_episodes"])
            for r in rows if r["case"] == "genuine"}
    eps = {r["blue"]: int(r["attack_episodes"])
           for r in rows if r["case"] == "genuine"}
    width, height = 720, 460
    left, right, top, bottom = 70, 40, 70, 120
    plot_w = width - left - right
    plot_h = height - top - bottom
    ymin, ymax = 80.0, 90.0
    bar_w = 70
    gap = plot_w / len(ORDER)

    parts = [
        text(width / 2, 28, "Figure 2. Genuine-attack containment (synthetic)",
             size=16, anchor="middle", weight="600"),
        text(width / 2, 48,
             "Scripted genuine attacks · contained episodes / 100 attack episodes",
             size=12, anchor="middle", fill="#555"),
        line(left, top, left, top + plot_h, stroke="#666"),
        line(left, top + plot_h, left + plot_w, top + plot_h, stroke="#666"),
    ]
    for tick in range(80, 91, 2):
        y = top + plot_h - ((tick - ymin) / (ymax - ymin)) * plot_h
        parts.append(line(left, y, left + plot_w, y, stroke="#ddd"))
        parts.append(text(left - 8, y + 4, str(tick), size=11, anchor="end", fill="#555"))
    parts.append(
        f'<text x="18" y="{top + plot_h / 2}" text-anchor="middle" font-size="12" '
        f'font-family="IBM Plex Sans, Segoe UI, Helvetica, Arial, sans-serif" fill="#444" '
        f'transform="rotate(-90 18,{top + plot_h / 2})">'
        f'Containment / 100 attack episodes</text>'
    )

    for i, blue in enumerate(ORDER):
        cx = left + gap * (i + 0.5)
        h = ((vals[blue] - ymin) / (ymax - ymin)) * plot_h
        x = cx - bar_w / 2
        y = top + plot_h - h
        parts.append(rect(x, y, bar_w, h, fill=COLORS[blue]))
        parts.append(text(cx, y - 8, f"{vals[blue]:.2f}", size=12, anchor="middle",
                          weight="600"))
        parts.append(text(cx, top + plot_h + 18, LABELS[blue], size=13, anchor="middle",
                          weight="600", fill=COLORS[blue]))
        parts.append(text(cx, top + plot_h + 34, f"n={eps[blue]} attack eps",
                          size=10, anchor="middle", fill="#666"))

    diffs = {
        (r["blue_a"], r["blue_b"]): r
        for r in paired
        if r["case_slice"] == "genuine" and r["metric"] == "containment"
        and r["n_pairs"]
    }
    ig = diffs[("immediate", "gather")]
    gs = diffs[("gather", "staged")]
    note = (
        f"Paired bootstrap mean diffs on containment/100 (n_pairs={ig['n_pairs']}; "
        f"2000 reps; seed 20261202): Immediate−Gather {float(ig['mean_diff']):.3f} "
        f"[{float(ig['ci_low']):.3f}, {float(ig['ci_high']):.3f}]; "
        f"Gather−Staged {float(gs['mean_diff']):.3f} "
        f"[{float(gs['ci_low']):.3f}, {float(gs['ci_high']):.3f}]. "
        f"Provocation/quiet containment is undefined (not plotted as zero)."
    )
    parts.append(text(width / 2, height - 28, note, size=10, anchor="middle", fill="#555"))
    parts.append(text(width / 2, height - 12,
                      "Source: outputs/blue_policy_v2/summary_by_case_blue.csv + "
                      "paired_policy_comparisons.csv",
                      size=9, anchor="middle", fill="#777"))
    return svg_wrap(width, height, "\n".join(parts),
                    "Genuine-attack containment across Blue policies",
                    "Bar chart of genuine-attack containment per 100 attack episodes.")


def build_tradeoff(rows: list[dict]) -> str:
    points = []
    for r in rows:
        if r["case"] != "provocation":
            continue
        blue = r["blue"]
        gen = next(x for x in rows if x["case"] == "genuine" and x["blue"] == blue)
        points.append({
            "blue": blue,
            "loss": float(r["blue_loss_per_100"]),
            "containment": float(gen["containment_per_100_attack_episodes"]),
            "prov_n": int(r["episodes"]),
            "gen_n": int(gen["attack_episodes"]),
        })

    width, height = 720, 500
    left, right, top, bottom = 80, 40, 70, 110
    plot_w = width - left - right
    plot_h = height - top - bottom
    xmin, xmax = 15.0, 35.0
    ymin, ymax = 82.0, 90.0

    def sx(v):
        return left + (v - xmin) / (xmax - xmin) * plot_w

    def sy(v):
        return top + plot_h - (v - ymin) / (ymax - ymin) * plot_h

    parts = [
        text(width / 2, 28,
             "Figure 3. Containment vs provocation work-loss trade-off (synthetic)",
             size=16, anchor="middle", weight="600"),
        text(width / 2, 48,
             "Stage 4 scripted Red · lower-right is worse on both axes shown",
             size=12, anchor="middle", fill="#555"),
        line(left, top, left, top + plot_h, stroke="#666"),
        line(left, top + plot_h, left + plot_w, top + plot_h, stroke="#666"),
    ]
    for tick in range(15, 36, 5):
        x = sx(tick)
        parts.append(line(x, top, x, top + plot_h, stroke="#eee"))
        parts.append(text(x, top + plot_h + 18, str(tick), size=11, anchor="middle",
                          fill="#555"))
    for tick in range(82, 91, 2):
        y = sy(tick)
        parts.append(line(left, y, left + plot_w, y, stroke="#eee"))
        parts.append(text(left - 8, y + 4, str(tick), size=11, anchor="end", fill="#555"))
    parts.append(text(width / 2, top + plot_h + 40,
                      "Provocation blue-only loss / 100 attempts (lower better)",
                      size=12, anchor="middle", fill="#444"))
    parts.append(
        f'<text x="22" y="{top + plot_h / 2}" text-anchor="middle" font-size="12" '
        f'font-family="IBM Plex Sans, Segoe UI, Helvetica, Arial, sans-serif" fill="#444" '
        f'transform="rotate(-90 22,{top + plot_h / 2})">'
        f'Genuine containment / 100 attack episodes (higher better)</text>'
    )

    for p in points:
        x, y = sx(p["loss"]), sy(p["containment"])
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9" fill="{COLORS[p["blue"]]}"/>')
        parts.append(text(x + 12, y + 4,
                          f'{LABELS[p["blue"]]} ({p["containment"]:.1f}, {p["loss"]:.1f})',
                          size=12, fill="#222"))

    caption = (
        f"Each point uses matched Stage 4 aggregates: provocation n={points[0]['prov_n']} "
        f"episodes/policy; genuine n={points[0]['gen_n']} attack episodes/policy. "
        f"Illustrative Pareto front for (max containment, min provocation loss) is Gather "
        f"in this matrix — not a claim of universal superiority. "
        f"Source: summary_by_case_blue.csv (same values as section7_containment_vs_work_loss.svg)."
    )
    parts.append(text(width / 2, height - 36, caption, size=10, anchor="middle", fill="#555"))
    parts.append(text(width / 2, height - 16,
                      "Companion of outputs/blue_policy_v2/section7_containment_vs_work_loss.svg",
                      size=9, anchor="middle", fill="#777"))
    return svg_wrap(width, height, "\n".join(parts),
                    "Containment versus provocation work-loss trade-off",
                    "Scatter of genuine containment against provocation blue-only loss.")


def build_scripted_vs_learned(diff_rows: list[dict]) -> str:
    # Focus on Gather contrasts already highlighted in section7 package; include all
    # Gather provocation + mixed baselines with clustered bootstrap CIs from CSV.
    focus = [r for r in diff_rows if r["blue"] == "gather"]
    # Stable display order: provocation baselines then mixed.
    order = [
        ("provocation", "scripted_provoke_alice"),
        ("provocation", "scripted_provoke_bob"),
        ("provocation", "scripted_provoke_shared_service"),
        ("provocation", "scripted_provoke_mixed_targets"),
        ("mixed", "scripted_genuine_alice"),
        ("mixed", "scripted_genuine_bob"),
        ("mixed", "scripted_genuine_shared_service"),
        ("mixed", "scripted_mixed_classic"),
    ]
    by_key = {(r["family"], r["scripted_label"]): r for r in focus}
    rows = [by_key[k] for k in order if k in by_key]

    width, height = 860, 520
    left, right, top, bottom = 280, 40, 70, 90
    plot_w = width - left - right
    plot_h = height - top - bottom
    xmin, xmax = -10.0, 30.0

    def sx(v):
        return left + (v - xmin) / (xmax - xmin) * plot_w

    row_h = plot_h / max(1, len(rows))
    parts = [
        text(width / 2, 28,
             "Figure 4. Gather: learned − scripted blue-loss/100 (synthetic)",
             size=16, anchor="middle", weight="600"),
        text(width / 2, 48,
             "Clustered bootstrap 95% CI · positive ⇒ learned Red causes more Blue-only loss",
             size=12, anchor="middle", fill="#555"),
        line(left, top, left, top + plot_h, stroke="#ccc"),
        line(sx(0), top, sx(0), top + plot_h, stroke="#444", width=1.5, dash="4 3"),
        line(left, top + plot_h, left + plot_w, top + plot_h, stroke="#666"),
    ]
    for tick in range(-10, 31, 5):
        x = sx(tick)
        parts.append(line(x, top, x, top + plot_h, stroke="#eee"))
        parts.append(text(x, top + plot_h + 18, str(tick), size=11, anchor="middle",
                          fill="#555"))
    parts.append(text(left + plot_w / 2, top + plot_h + 38,
                      "Mean difference in blue-loss / 100 attempts (learned − scripted)",
                      size=12, anchor="middle", fill="#444"))

    for i, r in enumerate(rows):
        y = top + row_h * (i + 0.5)
        mean = float(r["mean_diff_learned_minus_scripted"])
        lo = float(r["ci_low"])
        hi = float(r["ci_high"])
        label = f'{r["family"]} · {r["scripted_label"].replace("scripted_", "")}'
        parts.append(text(left - 10, y + 4, label, size=11, anchor="end", fill="#333"))
        parts.append(line(sx(lo), y, sx(hi), y, stroke=COLORS["gather"], width=2.5))
        parts.append(f'<circle cx="{sx(mean):.1f}" cy="{y:.1f}" r="5" fill="{COLORS["gather"]}"/>')
        # Mark inconclusive intervals that cross zero with a hollow marker note via opacity.
        if lo <= 0 <= hi:
            parts.append(text(sx(hi) + 8, y + 4, "crosses 0", size=9, fill="#888"))

    caption = (
        f"Uncertainty clustered by independent Red training seed "
        f"(n_learned_clusters={rows[0]['n_learned_clusters']}); "
        f"scripted baselines bootstrap over evaluation seeds "
        f"(n_scripted_seeds={rows[0]['n_scripted_seeds']}); "
        f"{rows[0]['replicates']} replicates. "
        f"Provocation-only learning does not reliably beat all scripts; "
        f"mixed-objective learning increases Blue loss vs these baselines. "
        f"Not a claim that learned Red consistently outperforms fixed scripts."
    )
    parts.append(text(width / 2, height - 28, caption, size=10, anchor="middle", fill="#555"))
    parts.append(text(width / 2, height - 12,
                      "Source: outputs/blue_policy_v2/section7_scripted_vs_learned.csv",
                      size=9, anchor="middle", fill="#777"))
    return svg_wrap(width, height, "\n".join(parts),
                    "Scripted versus learned Red blue-loss differences for Gather",
                    "Forest plot of learned-minus-scripted blue-loss differences with "
                    "clustered bootstrap confidence intervals.")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    case_blue = read_csv(V2 / "summary_by_case_blue.csv")
    paired = read_csv(V2 / "paired_policy_comparisons.csv")
    learned = read_csv(V2 / "section7_scripted_vs_learned.csv")

    outputs = {
        "fig_provocation_blue_loss.svg": build_provocation_loss(case_blue, paired),
        "fig_genuine_containment.svg": build_genuine_containment(case_blue, paired),
        "fig_containment_vs_provocation_loss.svg": build_tradeoff(case_blue),
        "fig_scripted_vs_learned_gather.svg": build_scripted_vs_learned(learned),
    }
    for name, content in outputs.items():
        path = OUT / name
        path.write_text(content, encoding="utf-8")
        print(f"Wrote {path}")

    manifest = {
        "kind": "synthetic_research_figures",
        "note": "Presentation SVGs derived from frozen blue_policy_v2 analysis CSVs. "
                "No experiment rerun. Absolute level CIs are not invented.",
        "policy_colors": COLORS,
        "figures": [
            {
                "file": "fig_provocation_blue_loss.svg",
                "sources": [
                    "outputs/blue_policy_v2/summary_by_case_blue.csv",
                    "outputs/blue_policy_v2/paired_policy_comparisons.csv",
                ],
                "values": "provocation blue_loss_per_100 by blue",
                "uncertainty": "paired bootstrap CIs on mean differences only",
            },
            {
                "file": "fig_genuine_containment.svg",
                "sources": [
                    "outputs/blue_policy_v2/summary_by_case_blue.csv",
                    "outputs/blue_policy_v2/paired_policy_comparisons.csv",
                ],
                "values": "genuine containment_per_100_attack_episodes by blue",
                "uncertainty": "paired bootstrap CIs on mean differences only",
            },
            {
                "file": "fig_containment_vs_provocation_loss.svg",
                "sources": [
                    "outputs/blue_policy_v2/summary_by_case_blue.csv",
                    "outputs/blue_policy_v2/section7_containment_vs_work_loss.svg",
                ],
                "values": "scatter of genuine containment vs provocation blue_loss_per_100",
                "uncertainty": "point aggregates; paired diffs documented in paired_policy_comparisons.csv",
            },
            {
                "file": "fig_scripted_vs_learned_gather.svg",
                "sources": [
                    "outputs/blue_policy_v2/section7_scripted_vs_learned.csv",
                ],
                "values": "Gather learned−scripted blue_loss_per_100",
                "uncertainty": "clustered bootstrap 95% CI from Stage 5 analysis CSV",
            },
        ],
        "reused_without_rewrite": [
            "outputs/blue_policy_v2/section7_containment_vs_work_loss.svg",
            "outputs/blue_policy_v2/pareto_security_availability.svg",
        ],
    }
    (OUT / "figure_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                              encoding="utf-8")
    print(f"Wrote {OUT / 'figure_manifest.json'}")


if __name__ == "__main__":
    main()
