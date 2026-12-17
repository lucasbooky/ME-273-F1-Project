import requests
import pandas as pd
import matplotlib.pyplot as plt
import time
from f1.fetch import get, get_cached, endpoint_reference, top_drivers
from f1.racing_Line_Curvature import (
    calculate_curvature,
    identify_corners,
    filter_pit_laps,
    add_speed,
)


def plot_corners(session_key, driver_number, curvature_threshold, start=None, end=None,
                 min_corner_points=5, max_gap_points=3, title=None):
    """Plot the racing line for a driver and highlight points identified as corners.

    start / end are optional timestamps (e.g. "2026-03-15T14:05:00") to limit the plot
    to a single lap or time window.
    """
    df = calculate_curvature(session_key, driver_number)
    df = filter_pit_laps(df, session_key, driver_number)
    df = identify_corners(df, curvature_threshold, min_corner_points, max_gap_points)
    df = add_speed(df, session_key, driver_number)

    # Optionally restrict to a time window (e.g. one lap)
    if start is not None:
        start = pd.to_datetime(start, format="ISO8601", utc=True)
        df = df[df["date"] >= start]
    if end is not None:
        end = pd.to_datetime(end, format="ISO8601", utc=True)
        df = df[df["date"] <= end]

    corners = df[df["corner"]]

    starts_new_corner = (
        df["corner"]
        & (df["corner"].shift(fill_value=False) == False)
    )
    df["corner_number"] = starts_new_corner.cumsum()
    corner_sections = corners.groupby(df.loc[df["corner"], "corner_number"])

    fig, ax = plt.subplots(figsize=(14, 10))
    ax.plot(df["x"], df["y"], color="gray", linewidth=1, label="Racing Line")
    speed_plot = ax.scatter(
        df["x"],
        df["y"],
        c=df["speed"],
        cmap="viridis",
        s=8,
        label="Speed",
    )
    ax.scatter(
        corners["x"],
        corners["y"],
        color="red",
        s=12,
        label=f"Corner points ({len(corners)})",
    )

    fig.colorbar(speed_plot, ax=ax, label="Speed (km/h)")
    ax.set_xlabel("X Coordinate")
    ax.set_ylabel("Y Coordinate")
    if title is None:
        title = (
            f"Racing Line - Driver {driver_number}\n"
            f"Threshold={curvature_threshold}, {len(corner_sections)} corner sections"
        )
    ax.set_title(title, fontweight="bold")
    ax.axis("equal")
    ax.grid(True, alpha=0.35)
    ax.legend(loc="upper right")

    speed_min = df["speed"].min()
    speed_max = df["speed"].max()
    ax.text(
        0.02,
        0.98,
        f"Corner points: {len(corners)}\n"
        f"Corner sections: {len(corner_sections)}\n"
        f"Speed range: {speed_min:.0f}-{speed_max:.0f} km/h",
        transform=ax.transAxes,
        va="top",
        fontsize=10,
        bbox={"boxstyle": "round", "fc": "white", "ec": "gray", "alpha": 0.85},
    )
    plt.show()

    return df