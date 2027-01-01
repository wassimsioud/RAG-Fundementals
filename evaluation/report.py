"""Builds the tables and charts from results/runs.json (no LLM call).

    python -m evaluation.report
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from evaluation.questions import QUESTIONS
from evaluation.run import limit_reached

FOLDER = Path("results")
COLORS = {"classic": "#257de0", "agent": "#f47230"}
NAMES = {"classic": "RAG classique", "agent": "Agentic RAG"}
GROUPS = [("Documents uniquement", "agent_docs", [q["id"] for q in QUESTIONS if "agent_docs" in q["systems"]]),
          ("Questions SQL, Web et combinées", "agent_full",
           [q["id"] for q in QUESTIONS if "classic" in q["systems"] and "agent_docs" not in q["systems"]])]
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"


def mean(values):
    values = list(values)
    return sum(values) / len(values)


def summary(rows):
    return {"n": len(rows),
            "correct": 50 * mean(r["judge"]["correct"] for r in rows),
            "relevant": 50 * mean(r["judge"]["relevant"] for r in rows),
            "hallucinations": sum(bool(r["judge"]["hallucination"]) for r in rows),
            "seconds": mean(r["seconds"] for r in rows),
            "calls": mean(r["llm_calls"] for r in rows),
            "tokens_in": mean(r["tokens_in"] for r in rows),
            "tokens_out": mean(r["tokens_out"] for r in rows),
            "total_tokens": sum(r["tokens_in"] + r["tokens_out"] for r in rows)}


def number(value, digits=0):
    return f"{value:,.{digits}f}".replace(",", "\u202f").replace(".", ",")


def columns(ax, groups, key, title, digits=0, top=None):
    width = 0.3
    for i, side in enumerate(("classic", "agent")):
        for x, (_, result) in enumerate(groups):
            value = result[side][key]
            place = x + (i - 0.5) * (width + 0.03)
            ax.bar(place, value, width, color=COLORS[side], label=NAMES[side] if x == 0 else None)
            ax.annotate(number(value, digits), (place, value), (0, 4), textcoords="offset points",
                        ha="center", color=INK, fontsize=10)
    ax.set_title(title, loc="left", color=INK, fontsize=11, pad=12)
    ax.set_xticks(range(len(groups)), [g[0].replace("Questions SQL, ", "SQL,\n").replace("Documents ", "Documents\n")
                                       for g in groups], color=MUTED)
    ax.set_xlim(-0.6, len(groups) - 0.4)
    ax.margins(y=0.15)
    if top:
        ax.set_ylim(0, top)
    ax.tick_params(length=0, colors=MUTED)
    ax.yaxis.set_major_formatter(lambda v, _: number(v, 1 if v % 1 else 0))
    ax.grid(axis="y", color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)


def figure(groups, panels, file):
    fig, axes = plt.subplots(1, len(panels), figsize=(3.7 * len(panels), 4), facecolor="white")
    for ax, panel in zip(axes, panels):
        columns(ax, groups, *panel)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper left", ncols=2, frameon=False, labelcolor=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.91), w_pad=3)
    fig.savefig(FOLDER / file, dpi=160)
    plt.close(fig)


def main():
    runs = json.loads((FOLDER / "runs.json").read_text("utf-8"))
    missing = [f"{q['id']}/{s}" for q in QUESTIONS for s in q["systems"] 
               if f"{q['id']}/{s}" not in runs or limit_reached(runs[f"{q['id']}/{s}"])]
    if missing:
        raise SystemExit("Missing runs: " + ", ".join(missing))

    groups = [(name, {"classic": summary([runs[f"{i}/classic"] for i in ids]),
                      "agent": summary([runs[f"{i}/{system}"] for i in ids])}) for name, system, ids in GROUPS]
    figure(groups, [("correct", "Exactitude (%)", 0, 115), ("relevant", "Pertinence (%)", 0, 115),
                    ("hallucinations", "Réponses avec hallucination", 0, 5)], "quality.png")
    figure(groups, [("seconds", "Temps moyen par question (s)", 1), ("total_tokens", "Tokens, total des questions"),
                    ("calls", "Appels au LLM par question", 1)], "cost.png")

    lines = ["## Synthèse", "",
             "| Questions | Système | Exactitude | Pertinence | Hallucinations | Temps moyen | Appels LLM | Tokens entrée | Tokens sortie | Total tokens |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for name, result in groups:
        for side, s in result.items():
            lines.append(f"| {name} ({s['n']}) | {NAMES[side]} | {number(s['correct'])} % | {number(s['relevant'])} % | "
                         f"{s['hallucinations']} | {number(s['seconds'], 1)} s | {number(s['calls'], 1)} | "
                         f"{number(s['tokens_in'])} | {number(s['tokens_out'])} | {number(s['total_tokens'])} |")
    lines += ["", "Temps, appels et tokens d'entrée/sortie : moyennes par question.", "", "## Détail par question", "",
              "| Id | Question | Système | Exactitude /2 | Hallucination | Temps | Appels | Tokens |", "|---|---|---|---|---|---|---|---|"]
    for _, system, ids in GROUPS:
        for i in ids:
            question = next(q["question"] for q in QUESTIONS if q["id"] == i)
            for s in ("classic", system):
                r = runs[f"{i}/{s}"]
                lines.append(f"| {i} | {question} | {s} | {r['judge']['correct']} | "
                             f"{'oui' if r['judge']['hallucination'] else 'non'} | {number(r['seconds'], 1)} s | "
                             f"{r['llm_calls']} | {number(r['tokens_in'] + r['tokens_out'])} |")
    lines += ["", "## Tests fonctionnels", "", "| Id | Test | Question | Agents attendus | Agents utilisés | Statut | Résultat |",
              "|---|---|---|---|---|---|---|"]
    for q in QUESTIONS:
        if "agent_full" in q["systems"]:
            r = runs[f"{q['id']}/agent_full"]
            ok = (set(q["agents"]) <= set(r["agents"]) and r["status"] in q.get("status", ["answered"])
                  and r["judge"]["correct"] == 2)
            lines.append(f"| {q['id']} | {q['kind']} | {q['question']} | {', '.join(q['agents']) or 'aucun'} | "
                         f"{', '.join(r['agents']) or 'aucun'} | {r['status']} | {'✅' if ok else '❌'} |")
    (FOLDER / "summary.md").write_text("\n".join(lines) + "\n", "utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
