# Compare drivers in one race on a driving-style metric.
#
# This file does not know anything about braking. A metric is a dictionary
# (see metrics.py) with four parts:
#   "label"   - name shown on the graph
#   "measure" - function that measures one driver and returns a dictionary of numbers
#   "score"   - function that adds a score column to the finished table
#   "plot"    - function that draws the graph
#
# We only compare laps where EVERY driver was really racing, so safety car
# laps, pit laps and lap 1 do not mess up the numbers.
import os
import unicodedata
import pandas as pd
import requests
from f1.fetch import get_cached, top_drivers, DATA_DIR


# ---------------------------------------------------------------------------
# Step 1: find the race and the drivers
# ---------------------------------------------------------------------------

def remove_accents(text):
    # 'Montreal' with an accent becomes plain 'Montreal' so typing it is easy
    text = unicodedata.normalize("NFKD", str(text))
    return text.encode("ascii", "ignore").decode()


def list_races(year):
    # Table of every race in a year (used by main.py to show the choices)
    races = get_cached(f"{year}_races", "sessions", year=year, session_name="Race")
    races = races[["circuit_short_name", "location", "country_name", "date_start"]].copy()
    for column in ["circuit_short_name", "location", "country_name"]:
        races[column] = races[column].map(remove_accents)
    return races


def find_race(year, race):
    # Look up a race by circuit, city or country name, like "Monza".
    # Returns (session_key, circuit name).
    races = get_cached(f"{year}_races", "sessions", year=year, session_name="Race")
    wanted = remove_accents(race).strip().lower()

    # Check the typed name against the circuit, city and country columns
    circuit = races["circuit_short_name"].map(remove_accents).str.lower()
    city = races["location"].map(remove_accents).str.lower()
    country = races["country_name"].map(remove_accents).str.lower()
    match = races[(circuit == wanted) | (city == wanted) | (country == wanted)]

    # Exactly one race must match (the USA has several races, for example)
    if len(match) != 1:
        raise ValueError(f"'{race}' matches {len(match)} races in {year}. Try the circuit name.")
    return int(match["session_key"].iloc[0]), match["circuit_short_name"].iloc[0]


def get_top_drivers(year, count):
    # Driver numbers of the top `count` drivers in the final championship standings.
    # The first time it downloads the list and saves it, after that it reads the file.
    path = os.path.join(DATA_DIR, f"{year}_top{count}.csv")
    if not os.path.exists(path):
        os.makedirs(DATA_DIR, exist_ok=True)
        top_drivers(year, count).to_csv(path, index=False)
    return pd.read_csv(path)["driver_number"].tolist()


# ---------------------------------------------------------------------------
# Step 2: choose which laps count
# ---------------------------------------------------------------------------

def get_laps(session_key, driver_number, prefix):
    # One driver's lap table (lap number, start time, lap time, pit out-lap or not)
    laps = get_cached(f"{prefix}_laps_driver{driver_number}", "laps",
                      session_key=session_key, driver_number=driver_number)
    laps["date_start"] = pd.to_datetime(laps["date_start"], format="ISO8601")
    return laps


def racing_laps(laps, max_lap_time):
    # The lap numbers that count as normal racing for one driver.
    # We throw out lap 1, pit out-laps, pit in-laps and very slow laps (safety car).
    is_out_lap = laps["is_pit_out_lap"]
    is_in_lap = is_out_lap.shift(-1, fill_value=False)    # the lap before an out-lap is an in-lap

    keep = ((laps["lap_number"] > 1)
            & ~is_out_lap
            & ~is_in_lap
            & (laps["lap_duration"] < max_lap_time))
    return set(laps.loc[keep, "lap_number"])


# ---------------------------------------------------------------------------
# Step 3: scoring helper
# ---------------------------------------------------------------------------

def z_score(values):
    # How many standard deviations each value is from the group average.
    # 0 = average, +1 = one standard deviation above average.
    return (values - values.mean()) / values.std()


def team_color_text(raw_color):
    # The data gives a color like 3671C6. All-digit colors get read from the CSV as
    # numbers (and lose leading zeros), so we turn it back into 6 characters.
    digits = str(raw_color).split(".")[0]
    return "#" + digits.zfill(6)


# ---------------------------------------------------------------------------
# Step 4: the comparison
# ---------------------------------------------------------------------------

def compare_drivers(session_key, driver_numbers, prefix, metric, slow_lap_factor=1.2, min_laps=10):
    # Measure and score several drivers in one race. Returns a table, one row per driver.
    #   prefix          - start of every cache file name, like "2025_monza"
    #   slow_lap_factor - laps slower than this times the fastest lap are ignored
    #   min_laps        - a driver with fewer racing laps stays in the table but gets empty numbers

    # Driver info (name, team color). Drivers not in this race are skipped.
    drivers = get_cached(f"{prefix}_drivers", "drivers", session_key=session_key)
    acronyms = dict(zip(drivers["driver_number"], drivers["name_acronym"]))
    full_names = dict(zip(drivers["driver_number"], drivers["full_name"].str.title()))
    colors = dict(zip(drivers["driver_number"], drivers["team_colour"]))
    entered = [num for num in driver_numbers if num in acronyms]

    # Get every driver's lap table
    lap_tables = {}
    for num in entered:
        try:
            lap_tables[num] = get_laps(session_key, num, prefix)
        except requests.HTTPError as error:
            if error.response.status_code != 404:    # 404 just means no laps (did not start)
                raise
    if len(lap_tables) == 0:
        raise ValueError("None of these drivers have lap data for this race")

    # Slow laps are anything much slower than the fastest lap of the race
    fastest_lap = min(laps["lap_duration"].min() for laps in lap_tables.values())
    max_lap_time = slow_lap_factor * fastest_lap

    # Each driver's own racing laps
    good_laps = {}
    for num in lap_tables:
        numbers = racing_laps(lap_tables[num], max_lap_time)
        if len(numbers) >= min_laps:
            good_laps[num] = numbers
    if len(good_laps) < 2:
        raise ValueError("Fewer than 2 drivers have enough racing laps to compare")

    # Only keep the laps that EVERY driver raced, so the comparison is fair
    shared_laps = sorted(set.intersection(*good_laps.values()))
    if len(shared_laps) < min_laps:
        raise ValueError(f"Only {len(shared_laps)} laps are shared by all drivers")

    # Build the table, one row per driver
    rows = []
    for num in entered:
        row = {
            "driver_number": num,
            "driver": acronyms[num],
            "full_name": full_names[num],
            "team_color": team_color_text(colors.get(num, "888888")),
            "laps_used": len(shared_laps),
        }
        if num in good_laps:
            row.update(metric["measure"](session_key, num, prefix, lap_tables[num], shared_laps))
        rows.append(row)

    table = pd.DataFrame(rows)
    return metric["score"](table, z_score)


def compare_race(year, race, count, metric):
    # Main entry point: compare the top `count` drivers at one race.
    # Returns (table, figure).
    session_key, circuit = find_race(year, race)
    prefix = f"{year}_{circuit.lower().replace(' ', '_')}"

    drivers = get_top_drivers(year, count)
    table = compare_drivers(session_key, drivers, prefix, metric)

    title = f"{year} {circuit}: {metric['label']} of the championship top {count}"
    figure = metric["plot"](table, title)
    return table, figure
