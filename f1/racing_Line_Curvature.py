import requests
import pandas as pd
import numpy as np
from f1.fetch import get


def get_race_window(session_key, driver_number):
    """Return (race_start, race_end) as the API's own timestamp strings."""
    laps = get("laps", session_key=session_key, driver_number=driver_number)
    laps = laps.dropna(subset=["date_start"]).sort_values("lap_number")

    race_start = laps["date_start"].iloc[0]   # start of the first lap
    race_end = laps["date_start"].iloc[-1]    # start of the final lap, so the final lap is dropped

    return race_start, race_end


def calculate_curvature(session_key, driver_number):
    """Calculate curvature of the racing line for a given session and driver. Bigger curvature values indicate sharper corners, while smaller values indicate straighter sections of the track."""
   
    # Fetch location data for the specified session and driver
    location_Data_XY = get("location", session_key=session_key, driver_number=driver_number)

     # Sort the data by timestamp to ensure correct order and resets row indices after sorting
    location_Data_XY = location_Data_XY.sort_values("date").reset_index(drop=True)

    # Keep only points between the start of lap 1 and the start of the final lap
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


def filter_pit_laps(curvature_data, session_key, driver_number):
    """Remove pit-in and pit-out laps after curvature has been calculated."""
    data = curvature_data.copy()
    data["date"] = pd.to_datetime(
        data["date"],
        format="ISO8601",
        utc=True,
    )

    laps = get(
        "laps",
        session_key=session_key,
        driver_number=driver_number,
    )
    laps["date_start"] = pd.to_datetime(
        laps["date_start"],
        format="ISO8601",
        utc=True,
    )
    laps["lap_duration"] = pd.to_numeric(
        laps["lap_duration"],
        errors="coerce",
    )
    laps = laps.dropna(
        subset=["lap_number", "date_start", "lap_duration"]
    ).sort_values("lap_number")
    laps["date_end"] = (
        laps["date_start"]
        + pd.to_timedelta(laps["lap_duration"], unit="s")
    )

    is_out_lap = laps["is_pit_out_lap"].fillna(False).astype(bool)
    is_in_lap = is_out_lap.shift(-1, fill_value=False)
    keep_laps = set(
        laps.loc[
            ~is_out_lap & ~is_in_lap,
            "lap_number",
        ].astype(int)
    )

    data["lap_number"] = pd.Series(
        pd.NA,
        index=data.index,
        dtype="Int64",
    )

    for lap in laps.itertuples():
        belongs_to_lap = (
            (data["date"] >= lap.date_start)
            & (data["date"] < lap.date_end)
        )
        data.loc[belongs_to_lap, "lap_number"] = int(lap.lap_number)

    return data[data["lap_number"].isin(keep_laps)].copy()


def identify_corners(curvature_data, curvature_threshold=0.001, min_corner_points=5, max_gap_points=5):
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


def add_speed(curvature_data, session_key, driver_number):
    """Add the nearest car_data speed to each location row."""
    location = curvature_data.copy()
    location["date"] = pd.to_datetime(
        location["date"],
        format="ISO8601",
        utc=True,
    )

    car = get(
        "car_data",
        session_key=session_key,
        driver_number=driver_number,
    )
    car["date"] = pd.to_datetime(
        car["date"],
        format="ISO8601",
        utc=True,
    )

    location = location.sort_values("date")
    car = car.sort_values("date")[["date", "speed"]]

    location = pd.merge_asof(
        location,
        car,
        on="date",
        direction="nearest",
        tolerance=pd.Timedelta(seconds=0.2),
    )

    return location


def average_speed_by_corner(curvature_data):
    """Return average, entry, and exit speed for each consecutive corner."""
    data = curvature_data.copy()

    # Mark where a new corner section starts.
    starts_new_corner = (
        data["corner"]
        & (data["corner"].shift(fill_value=False) == False)
    )

    # Give each corner section a clean number: 1, 2, 3...
    data["corner_number"] = starts_new_corner.cumsum()

    # Rows outside corners have corner_number 0.
    corner_rows = data[data["corner"] == True]

    corner_speeds = corner_rows.groupby("corner_number").agg(
        average_speed=("speed", "mean"),
        entry_speed=("speed", lambda values: values.iloc[0]),
        exit_speed=("speed", lambda values: values.iloc[-1]),
    )
    corner_speeds["speed_change"] = (
        corner_speeds["exit_speed"] - corner_speeds["entry_speed"]
    )

    return corner_speeds.reset_index()


def summarize_corner_speeds(curvature_data):
    """Return overall average corner, entry, and exit speeds."""
    corner_tables = average_speed_by_corner(curvature_data)
    corner_rows = curvature_data[curvature_data["corner"] == True]

    return pd.DataFrame([{
        "average_corner_speed": corner_rows["speed"].mean(),
        "average_entry_speed": corner_tables["entry_speed"].mean(),
        "average_exit_speed": corner_tables["exit_speed"].mean(),
        "average_speed_change": corner_tables["speed_change"].mean(),
    }])


def analyze_corner_speeds(
    session_key,
    driver_number,
    curvature_threshold=0.0007,
    min_corner_points=5,
    max_gap_points=1,
):
    """Calculate curvature, filter pit laps, and return one summary row."""
    data = calculate_curvature(session_key, driver_number)
    data = filter_pit_laps(data, session_key, driver_number)
    data = identify_corners(
        data,
        curvature_threshold=curvature_threshold,
        min_corner_points=min_corner_points,
        max_gap_points=max_gap_points,
    )
    data = add_speed(data, session_key, driver_number)

    return summarize_corner_speeds(data)


# ---------------------------------------------------------------------------
# Understeer / oversteer (handling balance)
#
# OpenF1 does not give the steering angle, so we cannot measure understeer or
# oversteer directly. Instead we look at how the car behaves in each corner:
#   - apex_position: how far into the corner the slowest point is (0 = start, 1 = end).
#                    A late slowest point means the car kept pushing wide (understeer-like).
#   - speed_scrub:   fraction of entry speed lost before the slowest point.
#                    Losing a lot means the car would not turn (understeer-like).
#   - exit_recovery: fraction of entry speed gained back after the slowest point.
#                    Getting little back means the car could not put the power down (understeer-like).
# These are a PROXY. They are also affected by the driver's line choice.
# ---------------------------------------------------------------------------

def path_curvature(x, y):
    # Curvature at every point of a path, using the point and its two neighbors
    # (same triangle math as calculate_curvature above, k = 4A / abc).
    # The first and last point have no neighbor on one side, so they get 0.
    curvatures = [0.0] * len(x)
    for i in range(1, len(x) - 1):
        p1 = np.array([x[i - 1], y[i - 1]])
        p2 = np.array([x[i], y[i]])
        p3 = np.array([x[i + 1], y[i + 1]])

        a = np.linalg.norm(p2 - p3)
        b = np.linalg.norm(p1 - p3)
        c = np.linalg.norm(p1 - p2)
        area = 0.5 * abs(p1[0] * (p2[1] - p3[1]) + p2[0] * (p3[1] - p1[1]) + p3[0] * (p1[1] - p2[1]))

        if a * b * c > 0:
            curvatures[i] = 4 * area / (a * b * c)
    return curvatures


def corner_handling(lap_data):
    # Measure every corner in ONE lap. lap_data must be in time order and have
    # a "corner" column (True/False) and a "speed" column.
    # Returns one row per corner with the three handling numbers.
    is_corner = lap_data["corner"].to_numpy()
    speed = lap_data["speed"].to_numpy()

    # Find the (start, end) rows of each corner, same idea as the braking zones
    corners = []
    start = None
    for i in range(len(is_corner)):
        if is_corner[i] and start is None:
            start = i
        elif not is_corner[i] and start is not None:
            corners.append((start, i - 1))
            start = None
    if start is not None:
        corners.append((start, len(is_corner) - 1))

    rows = []
    for start, end in corners:
        corner_speed = speed[start:end + 1]
        if len(corner_speed) < 2 or np.isnan(corner_speed).any() or corner_speed[0] <= 0:
            continue                                    # not enough good data in this corner

        entry = corner_speed[0]
        exit_speed = corner_speed[-1]
        slowest = corner_speed.min()
        slowest_index = int(np.argmin(corner_speed))

        rows.append({
            "apex_position": slowest_index / (len(corner_speed) - 1),
            "speed_scrub": (entry - slowest) / entry,
            "exit_recovery": (exit_speed - slowest) / entry,
        })
    return pd.DataFrame(rows)



