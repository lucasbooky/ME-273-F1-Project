# Braking style: how often, how long, and how hard a driver brakes.
# We use the car_data telemetry (speed and brake) from OpenF1.
import pandas as pd
from f1.fetch import get_cached


def get_car_data(session_key, driver_number, name):
    # Download (or load from the cache) the speed/brake telemetry for one driver
    car = get_cached(name, "car_data", session_key=session_key, driver_number=driver_number)
    car["date"] = pd.to_datetime(car["date"], format="ISO8601")   # text -> real timestamps
    car = car.sort_values("date").reset_index(drop=True)          # put rows in time order
    return car


def find_braking_zones(car_data):
    # A braking zone is a stretch of rows in a row where the brake is pressed.
    # The brake column is 0 when off and 100 when on.
    # Returns a list of (start_row, end_row) pairs, one per zone.
    brake = car_data["brake"].to_numpy()

    zones = []
    start = None                           # None means we are not braking right now
    for i in range(len(brake)):
        if brake[i] > 0 and start is None:
            start = i                      # the brake just went on, a zone starts
        elif brake[i] == 0 and start is not None:
            zones.append((start, i - 1))   # the brake just went off, the zone ended on the row before
            start = None

    if start is not None:                  # still braking when the data ended
        zones.append((start, len(brake) - 1))
    return zones


def zone_metrics(car_data, zones):
    # Measure every braking zone. Returns a table with one row per zone:
    #   duration   - seconds spent braking
    #   speed_drop - km/h lost from the start to the end of the zone
    #   decel_rate - speed_drop / duration, so bigger means harder braking
    rows = []
    for start, end in zones:
        duration = (car_data.loc[end, "date"] - car_data.loc[start, "date"]).total_seconds()
        if duration <= 0:
            continue                       # a one-sample zone has no length to measure

        speed_drop = car_data.loc[start, "speed"] - car_data.loc[end, "speed"]
        rows.append({
            "duration": duration,
            "speed_drop": speed_drop,
            "decel_rate": speed_drop / duration,
        })
    return pd.DataFrame(rows)


def measure_braking(session_key, driver_number, prefix, laps, lap_numbers):
    # Braking numbers for ONE driver, using only the laps in lap_numbers.
    # compare_style.py calls this function for every driver.
    car = get_car_data(session_key, driver_number, f"{prefix}_car_{driver_number}")
    laps = laps[laps["lap_number"].isin(lap_numbers)]

    # Look at one lap at a time so a zone never runs across the start/finish line
    all_zones = []
    for lap in laps.itertuples():
        lap_end = lap.date_start + pd.Timedelta(seconds=lap.lap_duration)
        in_lap = (car["date"] >= lap.date_start) & (car["date"] < lap_end)
        lap_car = car[in_lap].reset_index(drop=True)

        zones = find_braking_zones(lap_car)
        all_zones.append(zone_metrics(lap_car, zones))
    zones = pd.concat(all_zones, ignore_index=True)

    return {
        "zones_per_lap": len(zones) / len(laps),           # how often they brake
        "avg_duration": zones["duration"].mean(),          # how long they brake (s)
        "avg_decel_rate": zones["decel_rate"].mean(),      # how hard they brake (km/h per s)
        "decel_consistency": zones["decel_rate"].std(),    # how much the hardness varies
    }


def add_aggression_score(table, z_score):
    # Combine three numbers into one aggression score (high = aggressive).
    #   harder braking   -> more aggressive (+)
    #   shorter braking  -> more aggressive (-, because a LONGER time is smoother)
    #   more variation   -> more aggressive (+)
    # z_score puts each number on the same scale so they can be averaged.
    table = table.copy()
    hard = z_score(table["avg_decel_rate"])
    short = -z_score(table["avg_duration"])
    varied = z_score(table["decel_consistency"])
    table["aggression"] = (hard + short + varied) / 3

    # Most aggressive driver first
    table = table.sort_values("aggression", ascending=False)
    return table.reset_index(drop=True)
