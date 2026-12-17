# Link the two driving-style measurements into one picture:
#   braking style  (smooth vs aggressive)       from braking_style.py
#   handling style (oversteer vs understeer)    from handling_style.py
# Each driver ends up as one dot with braking on the x axis and handling on the y axis.
import pandas as pd
from f1.compare_style import find_race, get_top_drivers, compare_drivers
from f1.metrics import METRICS
from f1.plots import plot_style_dots


def compare_both(year, race, count):
    # Measure braking AND handling for the top `count` drivers at one race.
    # Returns (table, circuit). The table has one row per driver with both scores.
    session_key, circuit = find_race(year, race)
    prefix = f"{year}_{circuit.lower().replace(' ', '_')}"
    drivers = get_top_drivers(year, count)

    # Both runs use the same lap rules, so both use the same shared laps
    braking = compare_drivers(session_key, drivers, prefix, METRICS["braking"])
    handling = compare_drivers(session_key, drivers, prefix, METRICS["handling"])

    # Join the handling columns onto the braking table, matching by driver number
    handling_columns = ["driver_number", "apex_position", "speed_scrub", "exit_recovery", "handling"]
    both = braking.merge(handling[handling_columns], on="driver_number")
    return both, circuit


def compare_both_races(year, races, count):
    # Same as compare_both, but for a list of races stacked into one table
    # (one row per driver per race, with a "race" column).
    tables = []
    for race in races:
        try:
            table, circuit = compare_both(year, race, count)
        except ValueError as error:
            print(f"Skipping {race}: {error}")
            continue
        table.insert(0, "race", f"{year} {circuit}")
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


def style_map_race(year, race, count):
    # Main entry point for one race. Returns (table, figure).
    table, circuit = compare_both(year, race, count)
    title = f"{year} {circuit}: braking vs handling style of the championship top {count}"
    return table, plot_style_dots(table, title)
