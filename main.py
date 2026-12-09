"""Compare F1 driving styles. Run from the project folder with:  python main.py

The program asks for a year, a race and how many drivers, then shows a graph.
"""
import os
import sys

# Make "import f1" work no matter where the program is launched from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import matplotlib.pyplot as plt
import requests
from f1.compare_style import compare_race, list_races
from f1.metrics import METRICS

FIRST_YEAR = 2023            # OpenF1 does not have data before this
DRIVER_COUNTS = [5, 10, 25]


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
        metric = ask_metric()

        print("\nWorking... downloading and measuring each driver.")
        try:
            table, _ = compare_race(year, race, count, metric)
        except (ValueError, requests.RequestException) as error:
            print(f"\nCould not make the graph: {error}")
        else:
            if len(table) < count:
                print(f"\nNote: only {len(table)} of the top {count} drivers took part in this race.")
            print()
            print(table.round(2).to_string(index=False))
            print("\nShowing the graph. Close the window to continue.")
            plt.show()

        if input("\nCompare another race? (y/n): ").strip().lower() != "y":
            break
    print("Done.")


if __name__ == "__main__":
    main()
