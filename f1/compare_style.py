"""Compare drivers in one race on any driving-style metric.

The comparison only uses laps where every driver was really racing, so safety
car laps, pit laps and lap 1 do not distort the numbers.

The code here does not know anything about braking. Each metric is described by
a dictionary (see metrics.py) with these parts:

    "label"    - name shown on the graph, e.g. "braking style"
    "measure"  - function that measures one driver:
                     measure(session_key, driver_number, prefix, laps, lap_numbers)
                 It returns a dictionary of numbers, like {"avg_decel_rate": 4.2}.
                 Only use the laps in lap_numbers.
    "score"    - function that takes the finished table and adds the score
                 column(s). score(table, z_score) returns the new table.
    "plot"     - function that draws the graph: plot(table, title) returns a figure

To add a new metric (like understeer vs oversteer) write those three functions
and add one entry to METRICS in metrics.py. Nothing in this file has to change.
"""
import os
import pandas as pd
import unicodedata

import requests
from f1.fetch import get_cached, top_drivers, DATA_DIR


# ---------------------------------------------------------------------------
# Finding the race and the drivers
# ---------------------------------------------------------------------------

def _plain(text):
    """Remove accents, so 'Montréal' becomes 'Montreal'."""
    return unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()


def list_races(year):
    """A table of the races in a year. Any value from the first three columns works as a race name."""
    races = get_cached(f"{year}_races", "sessions", year=year, session_name="Race")
    races = races[["circuit_short_name", "location", "country_name", "date_start"]].copy()
    for column in ["circuit_short_name", "location", "country_name"]:
        races[column] = races[column].map(_plain)
    return races


def find_race(year, race):
    """Look up one race by circuit, city or country name, for example Monza.

    Returns (session_key, circuit name). Raises an error listing the choices
    if the name matches no race, or more than one (the USA hosts several).
    """
    races = get_cached(f"{year}_races", "sessions", year=year, session_name="Race")
    wanted = _plain(race).strip().lower()
    plain = lambda column: races[column].map(_plain).str.lower()
    match = races[(plain("circuit_short_name") == wanted)
                  | (plain("location") == wanted)
                  | (plain("country_name") == wanted)]

    if len(match) != 1:
        choices = ", ".join(f"{r.circuit_short_name} ({r.country_name})" for r in races.itertuples())
        raise ValueError(f"'{race}' matches {len(match)} races in {year}. Choose one of: {choices}")
    return int(match["session_key"].iloc[0]), match["circuit_short_name"].iloc[0]


def get_top_drivers(year, count):
    """Driver numbers of the top `count` drivers in the year's championship (cached after the first call)."""
    path = os.path.join(DATA_DIR, f"{year}_top{count}.csv")
    if not os.path.exists(path):
        os.makedirs(DATA_DIR, exist_ok=True)
        top_drivers(year, count).to_csv(path, index=False)
    return pd.read_csv(path)["driver_number"].tolist()


# ---------------------------------------------------------------------------
# Choosing which laps count
# ---------------------------------------------------------------------------

def get_laps(session_key, driver_number, prefix):
    """Download (or load from the cache) one driver's lap table."""
    laps = get_cached(f"{prefix}_laps_driver{driver_number}", "laps",
                      session_key=session_key, driver_number=driver_number)
    laps["date_start"] = pd.to_datetime(laps["date_start"], format="ISO8601")
    return laps


def racing_laps(laps, max_lap_time):
    """The set of lap numbers that count as normal racing for one driver.

    A lap is thrown out if it is:
      - lap 1
      - a pit out-lap
      - the lap before a pit out-lap (the in-lap)
      - slower than max_lap_time seconds (a safety car lap)
    """
    is_out_lap = laps["is_pit_out_lap"]
    is_in_lap = is_out_lap.shift(-1, fill_value=False)    # the next lap is an out-lap

    is_good = ((laps["lap_number"] > 1)
               & ~is_out_lap
               & ~is_in_lap
               & (laps["lap_duration"] < max_lap_time))
    return set(laps.loc[is_good, "lap_number"])


# ---------------------------------------------------------------------------
# Scoring helper (metrics can use this in their score function)
# ---------------------------------------------------------------------------

def z_score(values):
    """How far each value is from the group average, in standard deviations.

    This puts numbers with different units on one scale so they can be
    averaged together. 0 = average, +1 = one standard deviation above.
    """
    return (values - values.mean()) / values.std()


# ---------------------------------------------------------------------------
# The comparison itself
# ---------------------------------------------------------------------------

def team_color_text(raw_color):
    """Turn a team color from the data into text like #3671C6.

    Colors made only of digits get read from the CSV cache as numbers,
    so the number is turned back into 6 characters here.
    """
    digits = str(raw_color).split(".")[0]
    return "#" + digits.zfill(6)


def compare_drivers(session_key, driver_numbers, prefix, metric, slow_lap_factor=1.2, min_laps=10):
    """Measure and score several drivers in one race. Returns one table, one row per driver.

    prefix           - starts every cache file name, e.g. "2025_melbourne"
    metric           - a metric dictionary from metrics.py
    slow_lap_factor  - laps slower than this times the fastest lap are ignored
    min_laps         - a driver with fewer racing laps (early retirement) stays
                       in the table, but with empty numbers

    Drivers who did not take part in this race are left out.
    """
    drivers = get_cached(f"{prefix}_drivers", "drivers", session_key=session_key)
    names = dict(zip(drivers["driver_number"], drivers["name_acronym"]))
    full_names = dict(zip(drivers["driver_number"], drivers["full_name"].str.title()))
    team_colors = dict(zip(drivers["driver_number"], drivers["team_colour"]))
    entered = [num for num in driver_numbers if num in names]

    # Lap tables for everyone
    lap_tables = {}
    for num in entered:
        try:
            lap_tables[num] = get_laps(session_key, num, prefix)
        except requests.HTTPError as error:
            if error.response.status_code != 404:         # 404 means no laps (did not start)
                raise
    if not lap_tables:
        raise ValueError("None of these drivers have lap data for this race")
    fastest_lap = min(laps["lap_duration"].min() for laps in lap_tables.values())
    max_lap_time = slow_lap_factor * fastest_lap

    # Each driver's racing laps, then the laps that every driver raced
    good_laps = {}
    for num, laps in lap_tables.items():
        numbers = racing_laps(laps, max_lap_time)
        if len(numbers) >= min_laps:
            good_laps[num] = numbers
    if len(good_laps) < 2:
        raise ValueError("Fewer than 2 drivers have enough racing laps to compare")

    shared_laps = sorted(set.intersection(*good_laps.values()))
    if len(shared_laps) < min_laps:
        raise ValueError(f"Only {len(shared_laps)} laps are shared by all drivers")

    # One row per driver
    rows = []
    for num in entered:
        row = {
            "driver_number": num,
            "driver": names[num],
            "full_name": full_names[num],
            "team_color": team_color_text(team_colors.get(num, "888888")),
            "laps_used": len(shared_laps),
        }
        if num in good_laps:
            row.update(metric["measure"](session_key, num, prefix, lap_tables[num], shared_laps))
        rows.append(row)

    return metric["score"](pd.DataFrame(rows), z_score)


def compare_race(year, race, count, metric):
    """Compare the top `count` championship drivers at one race and draw the graph.

    Returns (table, figure).
    """
    session_key, circuit = find_race(year, race)
    prefix = f"{year}_{circuit.lower().replace(' ', '_')}"

    table = compare_drivers(session_key, get_top_drivers(year, count), prefix, metric)
    title = f"{year} {circuit}: {metric['label']} of the championship top {count}"
    return table, metric["plot"](table, title)
