# Handling style: does a driver's car look understeer-like or oversteer-like in corners?
# This plugs into compare_style.py the same way braking_style.py does.
# The corner math lives in racing_Line_Curvature.py. See the note at the top of
# the "Understeer / oversteer" section there: this is a proxy, not a direct measurement.
import pandas as pd
from f1.fetch import get_cached
from f1.braking_style import get_car_data
from f1.racing_Line_Curvature import path_curvature, identify_corners, corner_handling

# Same corner settings main.py uses for the cornering analysis
CORNER_THRESHOLD = 0.0007
MIN_CORNER_POINTS = 5
MAX_GAP_POINTS = 1


def get_location_with_speed(session_key, driver_number, prefix):
    # Track position (x, y) for one driver, with the nearest speed reading added to each row
    location = get_cached(f"{prefix}_loc_{driver_number}", "location",
                          session_key=session_key, driver_number=driver_number)
    location["date"] = pd.to_datetime(location["date"], format="ISO8601")
    location = location.sort_values("date").reset_index(drop=True)

    car = get_car_data(session_key, driver_number, f"{prefix}_car_{driver_number}")
    car = car[["date", "speed"]]

    # The location and car data are not sampled at the same moments, so match each
    # location row to the closest car reading (within 0.2 seconds)
    return pd.merge_asof(location, car, on="date", direction="nearest",
                         tolerance=pd.Timedelta(seconds=0.2))


def measure_handling(session_key, driver_number, prefix, laps, lap_numbers):
    # Handling numbers for ONE driver, using only the laps in lap_numbers.
    # compare_style.py calls this function for every driver.
    path = get_location_with_speed(session_key, driver_number, prefix)
    laps = laps[laps["lap_number"].isin(lap_numbers)]

    all_corners = []
    for lap in laps.itertuples():
        lap_end = lap.date_start + pd.Timedelta(seconds=lap.lap_duration)
        in_lap = (path["date"] >= lap.date_start) & (path["date"] < lap_end)
        lap_path = path[in_lap].reset_index(drop=True)
        if len(lap_path) < 20:
            continue                                    # too little data in this lap

        # Curvature, then mark which points are in a corner, then measure each corner
        lap_path["curvature"] = path_curvature(lap_path["x"].to_numpy(), lap_path["y"].to_numpy())
        lap_path = identify_corners(lap_path, CORNER_THRESHOLD, MIN_CORNER_POINTS, MAX_GAP_POINTS)
        all_corners.append(corner_handling(lap_path))

    corners = pd.concat(all_corners, ignore_index=True)
    return {
        "corners_per_lap": len(corners) / len(laps),
        "apex_position": corners["apex_position"].mean(),
        "speed_scrub": corners["speed_scrub"].mean(),
        "exit_recovery": corners["exit_recovery"].mean(),
    }


def add_handling_score(table, z_score):
    # Combine three numbers into one handling score (high = understeer-like, low = oversteer-like).
    #   later slowest point  -> understeer-like (+)
    #   more speed scrubbed  -> understeer-like (+)
    #   less exit recovery   -> understeer-like (-, because MORE recovery is oversteer-like)
    table = table.copy()
    late = z_score(table["apex_position"])
    scrub = z_score(table["speed_scrub"])
    little_recovery = -z_score(table["exit_recovery"])
    table["handling"] = (late + scrub + little_recovery) / 3

    table = table.sort_values("handling", ascending=False)
    return table.reset_index(drop=True)
