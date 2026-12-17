# Steering style: how hard does a driver load the car in the corners?
# The racing line curvature code (racing_Line_Curvature.py) tells us where the
# corners are and how sharp they are. We turn that into the sideways force
# (in g) the driver is putting on the car.
from f1.racing_Line_Curvature import (
    calculate_curvature,
    filter_pit_laps,
    identify_corners,
    add_speed,
    average_speed_by_corner,
)

# Same corner settings main.py uses for the cornering analysis
CORNER_THRESHOLD = 0.0007
MIN_CORNER_POINTS = 5
MAX_GAP_POINTS = 1


def measure_steering(session_key, driver_number, prefix, laps, lap_numbers):
    # Steering numbers for ONE driver, using only the laps in lap_numbers.
    # compare_style.py calls this function for every driver.

    # Racing line functions from racing_Line_Curvature.py
    data = calculate_curvature(session_key, driver_number)
    data = filter_pit_laps(data, session_key, driver_number)

    # Only keep the shared racing laps, so every driver is measured on the same laps
    data = data[data["lap_number"].isin(lap_numbers)].reset_index(drop=True)

    data = identify_corners(data, CORNER_THRESHOLD, MIN_CORNER_POINTS, MAX_GAP_POINTS)
    data = add_speed(data, session_key, driver_number)

    # Sideways force at each point:  a = v^2 * curvature
    # speed is km/h so divide by 3.6 to get m/s. Curvature is per 0.1 m so multiply by 10
    # to get per meter. Divide by 9.81 to get g.
    speed_ms = data["speed"] / 3.6
    data["lateral_g"] = speed_ms ** 2 * (data["curvature"] * 10) / 9.81

    corner_points = data[data["corner"]]
    corners = average_speed_by_corner(data)        # one row per corner

    return {
        "corners_per_lap": len(corners) / len(lap_numbers),
        "avg_corner_speed": corner_points["speed"].mean(),     # km/h
        "avg_lateral_g": corner_points["lateral_g"].mean(),    # how hard they load the car
    }


def add_steering_score(table, z_score):
    # Steering score = z-score of the average lateral g.
    # High = loads the car harder in corners, low = gentler.
    table = table.copy()
    table["steering"] = z_score(table["avg_lateral_g"])

    # Hardest cornering first
    table = table.sort_values("steering", ascending=False)
    return table.reset_index(drop=True)
