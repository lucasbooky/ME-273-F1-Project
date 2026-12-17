# Put the braking score and the steering score for each driver in one table,
# then draw one dot per driver (braking on x, steering on y).
from f1.compare_style import find_race, get_top_drivers, compare_drivers
from f1.metrics import METRICS
from f1.plots import plot_style_dots


def compare_both(year, race, count):
    # Measure braking AND steering for the top `count` drivers at one race.
    # Returns (table, circuit) with one row per driver.
    session_key, circuit = find_race(year, race)
    prefix = f"{year}_{circuit.lower().replace(' ', '_')}"
    drivers = get_top_drivers(year, count)

    braking = compare_drivers(session_key, drivers, prefix, METRICS["braking"])
    steering = compare_drivers(session_key, drivers, prefix, METRICS["steering"])

    # Add the steering columns to the braking table, matching by driver number
    steering = steering[["driver_number", "avg_corner_speed", "avg_lateral_g", "steering"]]
    return braking.merge(steering, on="driver_number"), circuit


def style_map_race(year, race, count):
    # Returns (table, figure) for one race
    table, circuit = compare_both(year, race, count)
    title = f"{year} {circuit}: braking vs steering style"
    return table, plot_style_dots(table, title)
