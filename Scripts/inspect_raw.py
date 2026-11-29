import json, os

path = os.path.join("data", "raw", "open_meteo_rwanda_raw.json")
with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)

size_bytes = os.path.getsize(path)
total_rows = 0
null_precip = null_rain = null_hours = neg_vals = dupes = text_dates = 0
seen = set()

for entry in data:
    dist = entry["queried_district"]
    d = entry["api_response"]["daily"]
    for i, dt in enumerate(d["time"]):
        total_rows += 1
        if isinstance(dt, str):
            text_dates += 1
        if (dist, dt) in seen:
            dupes += 1
        seen.add((dist, dt))
        p, r, h = d["precipitation_sum"][i], d["rain_sum"][i], d["precipitation_hours"][i]
        if p is None: null_precip += 1
        elif p < 0: neg_vals += 1
        if r is None: null_rain += 1
        if h is None: null_hours += 1

print(f"File Size: {size_bytes:,} bytes ({size_bytes/1024:.2f} KB)")
print(f"Collected At: {data[0]['collected_at_utc']}")
print(f"Total Daily Records: {total_rows}")
print(f"Dates stored as text strings: {text_dates}")
print(f"Missing precipitation_sum: {null_precip}")
print(f"Missing rain_sum: {null_rain}")
print(f"Missing precipitation_hours: {null_hours}")
print(f"Negative values: {neg_vals}")
print(f"Duplicate (district, date): {dupes}")

# Print sample record for Rubavu on 2023-05-03 (May 2023 flood benchmark)
rubavu = next(x for x in data if x["queried_district"] == "Rubavu")
idx = rubavu["api_response"]["daily"]["time"].index("2023-05-03")
print("\n--- SAMPLE RECORD (Rubavu, 2023-05-03) ---")
print({
    "queried_district": rubavu["queried_district"],
    "queried_province": rubavu["queried_province"],
    "latitude": rubavu["api_response"]["latitude"],
    "longitude": rubavu["api_response"]["longitude"],
    "elevation": rubavu["api_response"]["elevation"],
    "time": rubavu["api_response"]["daily"]["time"][idx],
    "precipitation_sum": rubavu["api_response"]["daily"]["precipitation_sum"][idx],
    "rain_sum": rubavu["api_response"]["daily"]["rain_sum"][idx],
    "precipitation_hours": rubavu["api_response"]["daily"]["precipitation_hours"][idx]
})