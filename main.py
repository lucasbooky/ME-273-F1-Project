"""Compare F1 driving styles. Run from the project folder with:  python main.py

The program asks for a year, a race and how many drivers, then shows a graph.
"""
import os
import sys

# Make "import f1" work no matter where the program is launched from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import matplotlib.pyplot as plt
import pandas as pd
import requests
from f1.compare_style import (
    compare_race,
    list_races,
    find_race,
    get_top_drivers,
)
from f1.fetch import get_cached
from f1.metrics import METRICS
from f1.racing_Line_Curvature import analyze_corner_speeds
from f1.racing_Line_Graph import plot_corners
from f1.style_map import style_map_race

FIRST_YEAR = 2023            # OpenF1 does not have data before this
DRIVER_COUNTS = [5, 10, 25]
CORNER_THRESHOLD = 0.0007
MIN_CORNER_POINTS = 5
MAX_GAP_POINTS = 1


def ask_year():
    """Keep asking until the user types a valid year."""
    while True:
        text = input(f"\nRace year ({FIRST_YEAR} or later): ").strip()
        if text.isdigit() and int(text) >= FIRST_YEAR:
            return int(text)
        print(f"Please type a year like {FIRST_YEAR}.")


def ask_race(year):
    """Show the races in that year and return the one the user types."""
    races = list_races(year)
    if races.empty:
        return None

    print(f"\nRaces in {year}:")
    for race in races.itertuples():
        print(f"  {race.circuit_short_name:<18} {race.location}, {race.country_name}")
    return input("\nType a city, circuit or country from the list: ").strip()


def ask_driver_count():
    """Ask for 5, 10 or 25 drivers."""
    while True:
        text = input(f"\nHow many top drivers? {DRIVER_COUNTS}: ").strip()
        if text.isdigit() and int(text) in DRIVER_COUNTS:
            return int(text)
        print("Please type one of:", ", ".join(str(n) for n in DRIVER_COUNTS))


def ask_metric():
    """Ask which driving style to look at. Skips the question if there is only one."""
    names = list(METRICS)
    if len(names) == 1:
        print(f"\nDriving style: {METRICS[names[0]]['label']}")
        return METRICS[names[0]]

    print("\nDriving styles:")
    for number, name in enumerate(names, start=1):
        print(f"  {number}. {METRICS[name]['label']}")
    while True:
        text = input("Choose a number: ").strip()
        if text.isdigit() and 1 <= int(text) <= len(names):
            return METRICS[names[int(text) - 1]]
        print("Please type one of the numbers above.")


def ask_analysis():
    """Ask whether to compare braking or cornering analytics."""
    print("\nAnalyses:")
    print("  1. driving style (braking or steering)")
    print("  2. cornering analytics")
    print("  3. style map (braking + steering together)")
    while True:
        choice = input("Choose a number: ").strip()
        if choice == "1":
            return "braking"
        if choice == "2":
            return "cornering"
        if choice == "3":
            return "map"
        print("Please type 1, 2 or 3.")


def compare_cornering(year, race, count):
    """Return cornering averages with driver names and graph top drivers."""
    session_key, circuit = find_race(year, race)
    prefix = f"{year}_{circuit.lower().replace(' ', '_')}"
    driver_numbers = get_top_drivers(year, count)

    drivers = get_cached(
        f"{prefix}_drivers",
        "drivers",
        session_key=session_key,
    )
    results = get_cached(
        f"{prefix}_session_result",
        "session_result",
        session_key=session_key,
    )
    names = dict(zip(drivers["driver_number"], drivers["name_acronym"]))
    full_names = dict(zip(drivers["driver_number"], drivers["full_name"].str.title()))
    placements = dict(zip(results["driver_number"], results["position"]))
    entered = [num for num in driver_numbers if num in names]

    if not entered:
        raise ValueError("None of the top drivers took part in this race")

    rows = []
    for driver_number in entered:
        summary = analyze_corner_speeds(
            session_key,
            driver_number,
            curvature_threshold=CORNER_THRESHOLD,
            min_corner_points=MIN_CORNER_POINTS,
            max_gap_points=MAX_GAP_POINTS,
        )
        row = summary.iloc[0].to_dict()
        row.update({
            "driver_number": driver_number,
            "driver": names[driver_number],
            "full_name": full_names[driver_number],
            "race_placement": placements[driver_number],
        })
        rows.append(row)

    table = pd.DataFrame(rows)
    columns = [
        "driver_number",
        "driver",
        "full_name",
        "race_placement",
        "average_corner_speed",
        "average_entry_speed",
        "average_exit_speed",
        "average_speed_change",
    ]
    table = table[columns].set_index("full_name")
    table = table.drop(columns=["driver_number", "driver"])

    top_driver = entered[0]
    plot_corners(
        session_key,
        top_driver,
        curvature_threshold=CORNER_THRESHOLD,
        min_corner_points=MIN_CORNER_POINTS,
        max_gap_points=MAX_GAP_POINTS,
        title=(
            f"{year} {circuit} - {full_names[top_driver]} Racing Line "
            "and Cornering Speed"
        ),
    )

    return circuit, table


def main():
    print("F1 DRIVING STYLE COMPARISON")
    print("(The first time you run a race it downloads data, which can take a few minutes.)")

    while True:
        year = ask_year()
        
        race = ask_race(year)
        if race is None:
            print(f"No race data found for {year}.")
            continue
        count = ask_driver_count()
        analysis = ask_analysis()

        print("\nWorking... downloading and measuring each driver.")
        try:
            if analysis == "braking":
                metric = ask_metric()
                table, _ = compare_race(year, race, count, metric)
            elif analysis == "map":
                table, _ = style_map_race(year, race, count)
            else:
                circuit, table = compare_cornering(year, race, count)
        except (ValueError, requests.RequestException) as error:
            print(f"\nCould not make the graph: {error}")
        else:
            if analysis == "braking" and len(table) < count:
                print(f"\nNote: only {len(table)} of the top {count} drivers took part in this race.")
            print()
            if analysis == "cornering":
                print(f"\n{year} {circuit} - Top {count} Cornering Analytics")
                print(table.round(2).to_string())
            else:
                print(table.round(2).to_string(index=False))
            if analysis != "cornering":
                print("\nShowing the graph. Close the window to continue.")
                plt.show()

        if input("\nCompare another race? (y/n): ").strip().lower() != "y":
            break
    print("Done.")


if __name__ == "__main__":
    main()
