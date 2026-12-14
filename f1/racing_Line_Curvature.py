import requests
import pandas as pd
import numpy as np
from f1.fetch import get, get_cached, endpoint_reference, top_drivers


def get_race_window(session_key, driver_number):
    """Return (race_start, race_end) timestamps for one driver in a session."""
    laps = get("laps", session_key=session_key, driver_number=driver_number)
    laps["date_start"] = pd.to_datetime(laps["date_start"], utc=True)
    laps = laps.sort_values("lap_number").reset_index(drop=True)

    # Race start = start of lap 1
    race_start = laps.loc[0, "date_start"]

    # Race end = start of the final lap + that lap's duration (in seconds)
    last_lap = laps.iloc[-1]
    race_end = last_lap["date_start"] + pd.to_timedelta(last_lap["lap_duration"], unit="s")

    return race_start, race_end


def calculate_curvature(session_key, driver_number):
    """Calculate curvature of the racing line for a given session and driver. Bigger curvature values indicate sharper corners, while smaller values indicate straighter sections of the track."""
   
    # Fetch location data for the specified session and driver
    location_Data_XY = get("location", session_key=session_key, driver_number=driver_number)

    # Sort the data by timestamp to ensure correct order and resets row indices after sorting
    location_Data_XY = location_Data_XY.sort_values("date").reset_index(drop=True)

    # Convert to datetimes so they compare correctly with the lap timestamps
    location_Data_XY["date"] = pd.to_datetime(location_Data_XY["date"], utc=True)

    # Keep only points between the start and end of the race
    race_start, race_end = get_race_window(session_key, driver_number)
    location_Data_XY = location_Data_XY[
        (location_Data_XY["date"] >= race_start) &
        (location_Data_XY["date"] <= race_end)
    ].reset_index(drop=True)

    # Curviture array to store curvature values for each point
    curvatures = []

    # Calculate curviture using 3 (x,y) points in a row curviture corrensponds to the middle point of the 3 points used to calculate it.
    for i in range(1, len(location_Data_XY) - 1):
        # Need 1 point before and 1 point after to calculate curvature

        # Put the 3 points into numpy arrays for easier calculations
        p1 = np.array([location_Data_XY.loc[i-1, "x"], location_Data_XY.loc[i-1, "y"]])
        p2 = np.array([location_Data_XY.loc[i, "x"], location_Data_XY.loc[i, "y"]])
        p3 = np.array([location_Data_XY.loc[i+1, "x"], location_Data_XY.loc[i+1, "y"]])

        # Find side lenghts of the triangle formed by the 3 points
        a = np.linalg.norm(p2 - p3)
        b = np.linalg.norm(p1 - p3)
        c = np.linalg.norm(p1 - p2)

        # Find the area of the triangle formed by the 3 points
        A = 0.5 * np.abs(p1[0] * (p2[1] - p3[1]) + p2[0] * (p3[1] - p1[1]) + p3[0] * (p1[1] - p2[1]))

        # Caluclate curvature using k = 4A / (abc)
        if a * b * c == 0:
            curvature = 0
        else:
            curvature = 4 * A / (a * b * c)

        # Add curvatures to curvature array
        curvatures.append(curvature)

    # Remove first and last rows as they don't have curvature values
    location_Data_XY = location_Data_XY.iloc[1:-1].copy()

    # Add curvature values to the dataframe
    location_Data_XY["curvature"] = curvatures
    
    return location_Data_XY 


def identify_corners(curvature_data, curvature_threshold=0.001, min_corner_points=5, max_gap_points=3):
    """Labels each point as part of a corner or not. Corner runs shorter than min_corner_points are removed as noise, and gaps shorter than max_gap_points inside a corner are filled in. Returns the DataFrame with a boolean 'corner' column."""

    # Raw per-point check against the threshold
    is_corner = curvature_data["curvature"] >= curvature_threshold

    # Step 1: fill short gaps inside a corner so one corner doesn't get split into pieces
    run_id = (is_corner != is_corner.shift()).cumsum()                  # new id each time True/False flips
    run_len = is_corner.groupby(run_id).transform("size")               # length of the run each point is in
    is_edge_run = (run_id == run_id.iloc[0]) | (run_id == run_id.iloc[-1])  # runs touching the start/end of the data
    short_gap = (~is_corner) & (run_len <= max_gap_points) & (~is_edge_run)
    is_corner = is_corner | short_gap

    # Step 2: remove corner runs that are too short to be a real corner
    run_id = (is_corner != is_corner.shift()).cumsum()
    run_len = is_corner.groupby(run_id).transform("size")
    is_corner = is_corner & (run_len >= min_corner_points)

    curvature_data["corner"] = is_corner

    return curvature_data

def find_apex(corner, x, y):
    # Find the approximate apex of a corner
    pass

def get_apex_velocity(apex_time, speed_data):
    # Find speed closest to apex timestamp
    pass