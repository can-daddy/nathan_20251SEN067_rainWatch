import json
import os
import time
import urllib.request
import urllib.error
from datetime import datetime, timezone

DISTRICTS = [
    {"district_name": "Rubavu",     "province": "Western",  "latitude": -1.6761, "longitude": 29.3265},
    {"district_name": "Nyabihu",    "province": "Western",  "latitude": -1.6525, "longitude": 29.5067},
    {"district_name": "Ngororero",  "province": "Western",  "latitude": -1.8686, "longitude": 29.5322},
    {"district_name": "Karongi",    "province": "Western",  "latitude": -2.0742, "longitude": 29.3489},
    {"district_name": "Rutsiro",    "province": "Western",  "latitude": -1.9389, "longitude": 29.3256},
    {"district_name": "Nyamasheke", "province": "Western",  "latitude": -2.3167, "longitude": 29.1167},
    {"district_name": "Musanze",    "province": "Northern", "latitude": -1.4998, "longitude": 29.6350},
    {"district_name": "Gakenke",    "province": "Northern", "latitude": -1.6917, "longitude": 29.7897},
    {"district_name": "Burera",     "province": "Northern", "latitude": -1.4833, "longitude": 29.8333},
    {"district_name": "Nyarugenge", "province": "Kigali",   "latitude": -1.9706, "longitude": 30.0444},
    {"district_name": "Gasabo",     "province": "Kigali",   "latitude": -1.8947, "longitude": 30.1328},
    {"district_name": "Kicukiro",   "province": "Kigali",   "latitude": -2.0083, "longitude": 30.1028},
]

START_DATE = "2015-01-01"
END_DATE = "2024-12-31"
RAW_OUTPUT_PATH = os.path.join("data", "raw", "open_meteo_rwanda_raw.json")

os.makedirs(os.path.dirname(RAW_OUTPUT_PATH), exist_ok=True)

# 1. Load already-downloaded districts if resuming after a midway stop
if os.path.exists(RAW_OUTPUT_PATH):
    with open(RAW_OUTPUT_PATH, "r", encoding="utf-8") as f:
        raw_records = json.load(f)
    done_districts = {item["queried_district"] for item in raw_records}
    print(f"Resuming... {len(done_districts)}/12 districts already saved.")
else:
    raw_records = []
    done_districts = set()

collected_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

for d in DISTRICTS:
    name = d["district_name"]
    if name in done_districts:
        print(f"  [SKIP] {name} (already saved)")
        continue

    url = (
        f"https://archive-api.open-meteo.com/v1/archive?"
        f"latitude={d['latitude']}&longitude={d['longitude']}"
        f"&start_date={START_DATE}&end_date={END_DATE}"
        f"&daily=precipitation_sum,rain_sum,precipitation_hours"
        f"&timezone=Africa%2FKigali"
    )

    # 2. Retry up to 3 times if rate-limited or timed out
    for attempt in range(1, 4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "RainWatch-Rwanda-Academic/1.0"})
            with urllib.request.urlopen(req, timeout=45) as response:
                payload = json.loads(response.read().decode("utf-8"))

            raw_records.append({
                "queried_district": name,
                "queried_province": d["province"],
                "collected_at_utc": collected_at,
                "api_response": payload
            })

            # Save immediately after each district so progress is never lost
            with open(RAW_OUTPUT_PATH, "w", encoding="utf-8") as f:
                json.dump(raw_records, f, indent=2)

            print(f"  [OK] {name} ({len(raw_records)}/12 saved)")
            time.sleep(3)  # Safe 3-second pause to avoid rate limits
            break

        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
            print(f"  [WAIT] {name} attempt {attempt} failed ({e}). Waiting 15s...")
            time.sleep(15)
    else:
        print(f"  [STOP] Could not fetch {name}. Re-run script in 1 minute to resume.")
        break

# --- READ-ONLY DATA QUALITY PROFILE (RUNS ONCE ALL 12 ARE SAVED) ---
if len(raw_records) == len(DISTRICTS):
    file_size_kb = os.path.getsize(RAW_OUTPUT_PATH) / 1024
    total_daily_rows = 0
    null_precip_count = 0
    null_rain_count = 0
    null_hours_count = 0
    negative_values_count = 0
    seen_keys = set()
    duplicate_count = 0
    all_dates = []

    for entry in raw_records:
        district = entry["queried_district"]
        daily = entry["api_response"].get("daily", {})
        dates = daily.get("time", [])
        precip = daily.get("precipitation_sum", [])
        rain = daily.get("rain_sum", [])
        hours = daily.get("precipitation_hours", [])

        for i, dt in enumerate(dates):
            total_daily_rows += 1
            all_dates.append(dt)

            if (district, dt) in seen_keys:
                duplicate_count += 1
            seen_keys.add((district, dt))

            p_val = precip[i] if i < len(precip) else None
            r_val = rain[i] if i < len(rain) else None
            h_val = hours[i] if i < len(hours) else None

            if p_val is None:
                null_precip_count += 1
            elif p_val < 0:
                negative_values_count += 1

            if r_val is None:
                null_rain_count += 1
            if h_val is None:
                null_hours_count += 1

    print("\n=== RAW DATASET SUMMARY (COPY THESE NUMBERS FOR TASK 2) ===")
    print(f"File Path:             {RAW_OUTPUT_PATH}")
    print(f"Collection Date (UTC): {collected_at}")
    print(f"File Size:             {file_size_kb:.2f} KB ({file_size_kb/1024:.2f} MB)")
    print(f"District Objects:      {len(raw_records)}")
    print(f"Total Daily Records:   {total_daily_rows}")
    print(f"Date Range:            {min(all_dates)} to {max(all_dates)}")
    print(f"Missing precipitation: {null_precip_count}")
    print(f"Missing rain_sum:      {null_rain_count}")
    print(f"Missing precip_hours:  {null_hours_count}")
    print(f"Negative values:       {negative_values_count}")
    print(f"Duplicate (dist,date): {duplicate_count}")