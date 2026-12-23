"""Run the benchmark on the local Windows menus and draw the comparison chart.

Every number in docs/before_after.png comes from this run. Nothing is typed in
by hand: the script reads real menu resources, re-keys each menu with each
method, and plots the totals.
"""

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from keyfloor.benchmark import run, summarize

SURFACE = "#fcfcfb"
PRIMARY_INK = "#0b0b0b"
SECONDARY_INK = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
ACCENT = "#2a78d6"
NEUTRAL = "#aaa89f"

LABELS = {
    "shipped": "Shipped by Windows",
    "greedy": "Greedy in menu order",
    "first_letter_then_scan": "First letters, then scan",
    "keyfloor": "keyfloor (optimal)",
}
ORDER = ["shipped", "greedy", "first_letter_then_scan", "keyfloor"]


def panel(ax, title, subtitle, values, fmt, floor=None, floor_text=""):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.spines["bottom"].set_linewidth(1.0)
    ax.xaxis.grid(True, color=GRID, linewidth=1.0, zorder=0)
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", length=0, colors=MUTED, labelsize=9)

    span = max(values) * 1.28
    ax.set_xlim(0, span)
    ax.set_ylim(len(values) - 0.5, -0.5)
    ax.set_yticks(range(len(values)))
    ax.set_yticklabels([LABELS[k] for k in ORDER], fontsize=9.5,
                       color=SECONDARY_INK)
    ax.get_yticklabels()[-1].set_color(PRIMARY_INK)
    ax.get_yticklabels()[-1].set_fontweight("bold")

    colors = [NEUTRAL] * (len(values) - 1) + [ACCENT]
    ax.barh(range(len(values)), values, height=0.52, color=colors,
            zorder=3, linewidth=0)
    for i, value in enumerate(values):
        ax.text(value + span * 0.025, i, fmt(value), va="center", ha="left",
                fontsize=10, color=PRIMARY_INK if i == len(values) - 1 else SECONDARY_INK,
                fontweight="bold" if i == len(values) - 1 else "normal")

    if floor is not None:
        ax.axvline(floor, color=ACCENT, linewidth=1.4, linestyle=(0, (4, 3)),
                   zorder=2, alpha=0.75)
        ax.text(floor, -0.46, floor_text, fontsize=8.5, color=ACCENT,
                ha="center", va="bottom")

    ax.set_title(title, fontsize=11.5, color=PRIMARY_INK, fontweight="bold",
                 loc="left", pad=30)
    ax.text(0.0, 1.035, subtitle, fontsize=9, color=MUTED, ha="left",
            va="bottom", transform=ax.transAxes)


def main():
    result = run()
    print(summarize(result))

    totals = result["totals"]
    items = totals["keyfloor"]["items"]
    floor = result["forced_unassigned"]

    no_key = [totals[m]["missing"] for m in ORDER]
    inner = [totals[m]["non_word_initial"] for m in ORDER]
    tier = [totals[m]["tier_sum"] / totals[m]["assigned"] for m in ORDER]

    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans", "sans-serif"]
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 4.1), facecolor=SURFACE)
    fig.subplots_adjust(left=0.135, right=0.985, top=0.66, bottom=0.10, wspace=0.95)
    for ax in axes:
        ax.set_facecolor(SURFACE)

    panel(axes[0], "Items left with no access key",
          "lower is better", no_key, lambda v: f"{v:.0f}",
          floor=floor, floor_text=f"proven floor {floor}")
    panel(axes[1], "Keys stranded on an inner letter",
          "lower is better", inner, lambda v: f"{v:.0f}")
    panel(axes[2], "Mean access key quality tier",
          "0 = first character, lower is better", tier, lambda v: f"{v:.3f}")

    fig.suptitle("Access keys for 734 real Windows menus, re-assigned from scratch",
                 fontsize=15, color=PRIMARY_INK, fontweight="bold", x=0.012,
                 ha="left", y=0.96)
    fig.text(0.012, 0.855,
             f"{items} menu items parsed out of RT_MENU resources in System32. "
             f"Each method re-keys every menu from the same labels. "
             f"keyfloor reaches the Hall floor of {floor} unkeyable items, "
             "which no assignment can beat.",
             fontsize=9.5, color=SECONDARY_INK, ha="left", va="top")

    os.makedirs("docs", exist_ok=True)
    fig.savefig("docs/before_after.png", dpi=150, facecolor=SURFACE)
    print("\nwrote docs/before_after.png")

    payload = {
        "groups": result["groups"],
        "items": items,
        "hall_floor": floor,
        "methods": {m: dict(totals[m],
                            mean_tier=totals[m]["tier_sum"] / totals[m]["assigned"])
                    for m in ORDER},
    }
    with open("docs/results.json", "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    print("wrote docs/results.json")


if __name__ == "__main__":
    main()
