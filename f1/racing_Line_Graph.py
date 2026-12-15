import requests
import pandas as pd
import matplotlib.pyplot as plt
import time
from f1.fetch import get, get_cached, endpoint_reference, top_drivers
from f1.racing_Line_Curvature import calculate_curvature, identify_corners

def plot_track(session_key, driver_number):
    """Pull F1 car location data from OpenF1 and graph its track position."""
    df = get("location", session_key=session_key, driver_number=driver_number)
    df = df.sort_values("date").dropna(subset=["x", "y"])

    plt.figure(figsize=(12, 9))
    plt.plot(df["x"], df["y"], linewidth=1)
    plt.xlabel("X Coordinate")
    plt.ylabel("Y Coordinate")
    plt.title(f"F1 Track Position - Driver {driver_number}")
    plt.axis("equal")
    plt.grid(True)
    plt.show()

    return df


def plot_corners(session_key, driver_number, curvature_threshold, start=None, end=None,
                 min_corner_points=5, max_gap_points=3):
    """Plot the racing line for a driver and highlight points identified as corners.

    start / end are optional timestamps (e.g. "2026-03-15T14:05:00") to limit the plot
    to a single lap or time window.
    """
    df = calculate_curvature(session_key, driver_number)
    df = identify_corners(df, curvature_threshold, min_corner_points, max_gap_points)

    # Optionally restrict to a time window (e.g. one lap)
    if start is not None:
        df = df[df["date"] >= start]
    if end is not None:
        df = df[df["date"] <= end]

    corners = df[df["corner"]]

    plt.figure(figsize=(12, 9))
    plt.plot(df["x"], df["y"], color="gray", linewidth=1, label="Racing Line")
    plt.scatter(corners["x"], corners["y"], color="red", s=10, label=f"Corners ({len(corners)} pts)")

    plt.xlabel("X Coordinate")
    plt.ylabel("Y Coordinate")
    plt.title(f"Corner Identification - Driver {driver_number} (threshold={curvature_threshold})")
    plt.axis("equal")
    plt.grid(True)
    plt.legend()
    plt.show()

    return df