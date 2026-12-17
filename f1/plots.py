"""Plotting for the braking-style comparison (dark "pit wall" look)."""
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

BACKGROUND = "#0f1117"
PANEL = "#181b24"
TEXT = "#f2f3f5"
MUTED = "#9aa0ad"
GRID = "#2b2f3b"
SMOOTH = "#2a78d6"
AGGRESSIVE = "#e34948"

DARK_STYLE = {
    "figure.facecolor": BACKGROUND, "axes.facecolor": PANEL, "axes.edgecolor": GRID,
    "text.color": TEXT, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
}


def teammate_flags(table):
    """True for the second driver of a team, who gets stripes and a diamond.

    Teammates share a color. Going by car number (not by score) means a driver
    keeps the same look from race to race.
    """
    second = table.sort_values("driver_number")["team_color"].duplicated()
    return second.sort_index().tolist()


def plot_scores(ax, table):
    """Horizontal bars: left of zero = smooth, right of zero = aggressive."""
    second = teammate_flags(table)
    limit = table["aggression"].abs().max() * 1.35

    for i, row in table.iterrows():
        score = row["aggression"]
        if pd.isna(score):
            ax.text(limit * 0.03, i, "not enough racing laps", va="center", color=MUTED)
            continue
        for width, alpha in [(0.82, 0.08), (0.70, 0.15)]:      # soft glow behind the bar
            ax.barh(i, score, height=width, color=row["team_color"], alpha=alpha)
        ax.barh(i, score, height=0.55, color=row["team_color"],
                hatch="///" if second[i] else None, edgecolor=PANEL, linewidth=0)
        side = 1 if score >= 0 else -1
        ax.text(score + side * limit * 0.03, i, f"{score:+.2f}", va="center",
                ha="left" if side > 0 else "right", fontsize=11, fontweight="bold")

    ax.axvline(0, color=MUTED, linewidth=1)
    ax.set_axisbelow(True)                                     # grid lines stay behind the bars
    ax.set_xlim(-limit, limit)
    ax.set_yticks(range(len(table)), table["driver"], fontsize=13, fontweight="bold", color=TEXT)
    ax.set_ylim(len(table) - 0.5, -0.5)                        # all rows, most aggressive on top
    ax.set_xlabel("◀ SMOOTH          aggression score          AGGRESSIVE ▶")
    ax.set_title("Who attacks the brakes?", loc="left", fontweight="bold")
    ax.grid(axis="x", color=GRID, linewidth=0.8)


def plot_style_map(ax, table):
    """Scatter of braking length vs strength. Top right = short, hard stops."""
    second = teammate_flags(table)
    ax.axvline(table["avg_duration"].mean(), color=MUTED, linewidth=0.8, linestyle="--")
    ax.axhline(table["avg_decel_rate"].mean(), color=MUTED, linewidth=0.8, linestyle="--")

    for i, row in table.iterrows():
        x, y = row["avg_duration"], row["avg_decel_rate"]
        if pd.isna(x):
            continue
        marker = "D" if second[i] else "o"
        for size, alpha in [(900, 0.08), (450, 0.18)]:         # glow
            ax.scatter(x, y, s=size, color=row["team_color"], alpha=alpha, linewidths=0)
        ax.scatter(x, y, s=150, color=row["team_color"], marker=marker,
                   edgecolors=TEXT, linewidths=1.2, zorder=3)
        ax.annotate(row["driver"], (x, y), xytext=(13, 7), textcoords="offset points",
                    fontsize=11, fontweight="bold")

    missing = table.loc[table["aggression"].isna(), "driver"]
    if len(missing) > 0:
        ax.text(0.5, 0.02, "Not plotted (too few laps): " + ", ".join(missing),
                transform=ax.transAxes, ha="center", color=MUTED)

    ax.margins(0.22)
    ax.invert_xaxis()                                          # shorter braking to the right
    for x, y, label, color in [(0.98, 0.97, "SHORT + HARD", AGGRESSIVE),
                               (0.02, 0.03, "LONG + GENTLE", SMOOTH)]:
        ax.text(x, y, label, transform=ax.transAxes, color=color, fontweight="bold",
                ha="right" if x > 0.5 else "left", va="top" if y > 0.5 else "bottom")
    ax.set_xlabel("Average braking duration (s), shorter →")
    ax.set_ylabel("Average deceleration (km/h per s)")
    ax.set_title("Braking style map", loc="left", fontweight="bold")
    ax.grid(color=GRID, linewidth=0.8)


def plot_scorecard(ax, table):
    """The numbers behind the score, shaded red (more aggressive) or blue (smoother)."""
    columns = [("avg_decel_rate", "Deceleration (km/h/s)", 1),
               ("avg_duration", "Braking duration (s)", -1),      # -1: smaller is more aggressive
               ("decel_consistency", "Variation (std dev)", 1),
               ("zones_per_lap", "Braking zones per lap", 0)]     # 0: not part of the score
    colors = LinearSegmentedColormap.from_list("style", [SMOOTH, "#383835", AGGRESSIVE])

    for col, (name, label, direction) in enumerate(columns):
        values = table[name]
        shade = direction * (values - values.mean()) / values.std()
        for i, value in enumerate(values):
            if pd.isna(value):
                ax.text(col + 0.49, i + 0.46, "–", ha="center", va="center", color=MUTED)
                continue
            color = colors(min(max(0.5 + shade[i] / 4, 0), 1)) if direction else BACKGROUND
            ax.add_patch(plt.Rectangle((col, i), 0.98, 0.92, color=color))
            ax.text(col + 0.49, i + 0.46, f"{value:.2f}", ha="center", va="center", fontsize=11)
        ax.text(col + 0.49, -0.25, label, ha="center", color=MUTED)

    for i, driver in enumerate(table["driver"]):
        ax.text(-0.08, i + 0.46, driver, ha="right", va="center", fontweight="bold")
    ax.set_xlim(-0.4, len(columns))
    ax.set_ylim(len(table), -0.7)
    ax.axis("off")
    ax.set_title("Scorecard   (red = more aggressive, blue = smoother, unshaded = not scored)",
                 loc="left", fontweight="bold")


def plot_comparison(table, title):
    """The full dashboard: score bars, style map and scorecard."""
    with plt.rc_context(DARK_STYLE):                           # dark look for this figure only
        height = max(9, 4 + 0.45 * len(table))                 # taller figure for more drivers
        fig = plt.figure(figsize=(14, height), layout="constrained")
        grid = fig.add_gridspec(2, 2, height_ratios=[1.6, 1])
        plot_scores(fig.add_subplot(grid[0, 0]), table)
        plot_style_map(fig.add_subplot(grid[0, 1]), table)
        plot_scorecard(fig.add_subplot(grid[1, :]), table)
        fig.suptitle(f"{title.upper()}\n{table['laps_used'].iloc[0]} shared racing laps",
                     fontsize=16, fontweight="bold")
    return fig


def plot_handling(table, title):
    # Handling dashboard: score bars on the left, scatter of the two main numbers on the right.
    # Top of the bar chart = most understeer-like.
    second = teammate_flags(table)
    with plt.rc_context(DARK_STYLE):
        fig, (ax_bars, ax_dots) = plt.subplots(1, 2, figsize=(14, 5 + 0.3 * len(table)),
                                               layout="constrained")

        # Left: one bar per driver (extra room on both sides so the number labels fit)
        limit = table["handling"].abs().max() * 1.35
        ax_bars.set_xlim(-limit, limit)
        for i, row in table.iterrows():
            if pd.isna(row["handling"]):
                ax_bars.text(0.02, i, "not enough racing laps", va="center", color=MUTED)
                continue
            ax_bars.barh(i, row["handling"], height=0.55, color=row["team_color"],
                         hatch="///" if second[i] else None, edgecolor=PANEL, linewidth=0)
            side = 1 if row["handling"] >= 0 else -1
            ax_bars.text(row["handling"] + side * limit * 0.03, i, f"{row['handling']:+.2f}", va="center",
                         ha="left" if side > 0 else "right", fontweight="bold")
        ax_bars.axvline(0, color=MUTED, linewidth=1)
        ax_bars.set_yticks(range(len(table)), table["driver"], fontsize=13, fontweight="bold", color=TEXT)
        ax_bars.set_ylim(len(table) - 0.5, -0.5)
        ax_bars.set_xlabel("◀ OVERSTEER-LIKE          handling score          UNDERSTEER-LIKE ▶")
        ax_bars.set_title("Handling balance (proxy)", loc="left", fontweight="bold")
        ax_bars.grid(axis="x", color=GRID, linewidth=0.8)
        ax_bars.set_axisbelow(True)

        # Right: where the slowest point is in the corner vs how much speed is lost getting there
        for i, row in table.iterrows():
            if pd.isna(row["handling"]):
                continue
            ax_dots.scatter(row["apex_position"], row["speed_scrub"], s=150, color=row["team_color"],
                            marker="D" if second[i] else "o", edgecolors=TEXT, linewidths=1.2, zorder=3)
            ax_dots.annotate(row["driver"], (row["apex_position"], row["speed_scrub"]),
                             xytext=(10, 6), textcoords="offset points", fontweight="bold")
        ax_dots.margins(0.2)
        ax_dots.set_xlabel("Slowest point in the corner (0 = start, 1 = end), later →")
        ax_dots.set_ylabel("Speed lost before the slowest point (fraction of entry speed)")
        ax_dots.set_title("Top right = most understeer-like", loc="left", fontweight="bold")
        ax_dots.grid(color=GRID, linewidth=0.8)

        fig.suptitle(f"{title.upper()}\n{table['laps_used'].iloc[0]} shared racing laps",
                     fontsize=16, fontweight="bold")
    return fig


def plot_style_dots(table, title):
    # The combined dot plot: braking style on x, handling balance on y, one dot per driver.
    # table needs columns driver, team_color, aggression, handling.
    # If it also has a "race" column, each race is drawn as a small faint dot and the
    # driver's average over all races as the big dot.
    table = table.dropna(subset=["aggression", "handling"])       # drivers with too few laps have no dot
    with plt.rc_context(DARK_STYLE):
        fig, ax = plt.subplots(figsize=(10, 8), layout="constrained")

        if "race" in table.columns:
            ax.scatter(table["aggression"], table["handling"], s=35, c=table["team_color"], alpha=0.35)
            average = table.groupby("driver").agg(aggression=("aggression", "mean"),
                                                  handling=("handling", "mean"),
                                                  team_color=("team_color", "first")).reset_index()
        else:
            average = table

        for row in average.itertuples():
            ax.scatter(row.aggression, row.handling, s=250, color=row.team_color,
                       edgecolors=TEXT, linewidths=1.5, zorder=3)
            ax.annotate(row.driver, (row.aggression, row.handling), xytext=(14, 8),
                        textcoords="offset points", fontsize=13, fontweight="bold")

        ax.axvline(0, color=MUTED, linewidth=1)
        ax.axhline(0, color=MUTED, linewidth=1)
        ax.margins(0.2)
        left, right = ax.get_xlim()
        bottom, top = ax.get_ylim()
        for x, y, label, ha, va in [(right, top, "AGGRESSIVE + UNDERSTEER-LIKE", "right", "top"),
                                    (left, top, "SMOOTH + UNDERSTEER-LIKE", "left", "top"),
                                    (right, bottom, "AGGRESSIVE + OVERSTEER-LIKE", "right", "bottom"),
                                    (left, bottom, "SMOOTH + OVERSTEER-LIKE", "left", "bottom")]:
            ax.text(x, y, label, color=MUTED, fontsize=10, fontweight="bold", ha=ha, va=va)

        ax.set_xlabel("◀ SMOOTH          braking aggression score          AGGRESSIVE ▶")
        ax.set_ylabel("◀ OVERSTEER-LIKE          handling score          UNDERSTEER-LIKE ▶")
        ax.set_title(title, fontsize=15, fontweight="bold")
        ax.grid(color=GRID, linewidth=0.8)
    return fig
