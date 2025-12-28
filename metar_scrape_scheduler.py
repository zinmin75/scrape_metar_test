import csv
import time
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup
from apscheduler.schedulers.background import BackgroundScheduler

AIRPORTS = ["RKPC", "RKSI", "RKSS"]
BASE_URL = "https://en.allmetsat.com/metar-taf/asia.php?icao={}"
CSV_FILE = "metar_wind_visibility.csv"


def scrape_and_save():
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    # Create CSV with header if it doesn't exist
    try:
        open(CSV_FILE, "r", encoding="utf-8").close()
    except FileNotFoundError:
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["time_utc", "airport", "wind_speed_kt",
                            "wind_direction", "visibility_m"])

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept-Language": "en-US,en;q=0.9",
    }

    for icao in AIRPORTS:
        url = BASE_URL.format(icao)

        try:
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")

            wind_speed = "N/A"
            wind_direction = "N/A"
            visibility_m = "N/A"

            for div in soup.select("div.mt"):
                text = div.get_text(" ", strip=True)

                # WIND: <b>speed</b> ... <b>direction</b>
                if text.startswith("Wind"):
                    b_tags = div.find_all("b")
                    if len(b_tags) >= 2:
                        wind_speed = b_tags[0].get_text(strip=True)
                        wind_direction = b_tags[1].get_text(strip=True)

                # VISIBILITY: usually first <b> is the value; unit appears in text
                if "Visibility" in text:
                    b_tags = div.find_all("b")
                    if b_tags:
                        val = b_tags[0].get_text(strip=True)

                        if "km" in text:
                            # Example: "Visibility 10 km or more" -> 10000 m
                            try:
                                visibility_m = str(int(float(val) * 1000))
                            except ValueError:
                                visibility_m = "N/A"
                        elif "m" in text:
                            # Example: "Visibility: 6000 m" -> 6000
                            visibility_m = val

            print(now, icao, "| wind_speed:", wind_speed, "| wind_dir:",
                  wind_direction, "| vis_m:", visibility_m)

            with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(
                    [now, icao, wind_speed, wind_direction, visibility_m])

        except Exception as e:
            print(now, icao, "ERROR:", e)


if __name__ == "__main__":
    scrape_and_save()
    scheduler = BackgroundScheduler(timezone="UTC")

    # Run at 10 minutes past every hour
    scheduler.add_job(scrape_and_save, trigger="cron", minute=10)

    scheduler.start()
    print("Scheduler started (runs every hour at :10 UTC). Ctrl+C to stop.")

    # Keep program alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("Stopped.")
        scheduler.shutdown()
