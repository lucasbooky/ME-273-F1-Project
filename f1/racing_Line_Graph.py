import requests
import pandas as pd
import matplotlib.pyplot as plt
import time
from f1.fetch import get, get_cached, endpoint_reference, top_drivers
from racing_Line_Curvature import calculate_curvature, identify_corners


def plot_track(session_key, driver_number):
    """
    Pull F1 car location data from OpenF1 and graph its track position.
    """

    # Pull location data
    df = get(
        "location",
        session_key=session_key,
        driver_number=driver_number
    )

    # Sort by timestamp
    df = df.sort_values("date")

    # Remove missing coordinates
    df = df.dropna(subset=["x", "y"])

    # Plot track
    plt.figure(figsize=(12, 9))

    plt.plot(
        df["x"],
        df["y"],
        linewidth=1
    )

    plt.xlabel("X Coordinate")
    plt.ylabel("Y Coordinate")
    plt.title(f"F1 Track Position - Driver {driver_number}")

    plt.axis("equal")
    plt.grid(True)

    plt.show()

    return df

def plot_corners(session_key, driver_number, curvature_threshold=0.01):

    # Calculate curvature
    df = calculate_curvature(session_key, driver_number)

    # Identify corners
    df = identify_corners(df, curvature_threshold)

    # Separate corner and non-corner points
    corners = df[df["corner"]]
    straight = df[~df["corner"]]

    # Plot racing line
    plt.figure(figsize=(12, 9))

    plt.plot(
        df["x"],
        df["y"],
        color="gray",
        linewidth=1,
        label="Racing Line"
    )

    # Plot corner points
    plt.scatter(
        corners["x"],
        corners["y"],
        color="red",
        s=10,
        label="Corners"
    )

    plt.xlabel("X Coordinate")
    plt.ylabel("Y Coordinate")
    plt.title(f"Corner Identification - Driver {driver_number}")

    plt.axis("equal")
    plt.grid(True)
    plt.legend()

    plt.show()

    return df