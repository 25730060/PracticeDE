import os
import csv
import boto3
import logging
import requests
from datetime import datetime
import pg8000

logging.basicConfig(level=logging.INFO)

API_KEY = os.getenv("OPENWEATHER_API_KEY")
S3_BUCKET = os.getenv("S3_BUCKET")
S3_PREFIX = os.getenv("S3_PREFIX", "light-weathers/")

PG_HOST = os.getenv("PG_HOST")
PG_PORT = os.getenv("PG_PORT", 5432)
PG_USER = os.getenv("PG_USER")
PG_PASSWORD = os.getenv("PG_PASSWORD")
PG_DATABASE = os.getenv("PG_DATABASE")

CITIES = [
    {"name": "Ho Chi Minh", "lat": 10.8231, "lon": 106.6297},
    {"name": "Da Nang", "lat": 16.0471, "lon": 108.2068},
]

def get_db_connection():
    return pg8000.connect(
        host=PG_HOST,
        port=int(PG_PORT),
        user=PG_USER,
        password=PG_PASSWORD,
        database=PG_DATABASE
    )

def save_file_record(file_name, s3_path):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(f"SET search_path TO light;")
    sql = """
        INSERT INTO light.controls_data_files
        (file_name, path, status, logs, created_at, updated_at)
        VALUES (%s, %s, 'new', NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP);
    """
    cur.execute(sql, (file_name, s3_path))
    conn.commit()
    cur.close()
    conn.close()

    logging.info(f"💾 Inserted into light.controls_data_files → {file_name}")

def fetch_weather(lat, lon):
    url = (
        f"https://api.openweathermap.org/data/2.5/forecast?"
        f"lat={lat}&lon={lon}&appid={API_KEY}&units=metric&lang=vi"
    )
    res = requests.get(url)
    res.raise_for_status()
    return res.json()

def write_csv(city_name, records):
    safe_name = city_name.lower().replace(" ", "_")
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    file_name = f"weathers_{safe_name}_{ts}.csv"
    local_path = f"/tmp/{file_name}"
    headers = [
        "city_name", "dt", "datetime_utc",
        "temp", "temp_min", "temp_max",
        "feels_like", "pressure", "humidity",
        "wind_speed", "wind_deg",
        "weather_main", "weather_desc"
    ]

    with open(local_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()

        for item in records:
            writer.writerow({
                "city_name": city_name,
                "dt": item["dt"],
                "datetime_utc": item["dt_txt"],
                "temp": item["main"]["temp"],
                "temp_min": item["main"]["temp_min"],
                "temp_max": item["main"]["temp_max"],
                "feels_like": item["main"]["feels_like"],
                "pressure": item["main"]["pressure"],
                "humidity": item["main"]["humidity"],
                "wind_speed": item["wind"]["speed"],
                "wind_deg": item["wind"].get("deg"),
                "weather_main": item["weather"][0]["main"],
                "weather_desc": item["weather"][0]["description"],
            })
    return local_path, file_name

def upload_to_s3(local_path, file_name):
    s3 = boto3.client("s3")
    s3_key = f"{S3_PREFIX}{file_name}"
    s3.upload_file(local_path, S3_BUCKET, s3_key)
    logging.info(f"📤 Uploaded to s3://{S3_BUCKET}/{s3_key}")
    return f"s3://{S3_BUCKET}/{s3_key}"

def lambda_handler(event, context):
    try:
        for city in CITIES:

            api_data = fetch_weather(city["lat"], city["lon"])
            forecast_list = api_data.get("list", [])
            local_path, file_name = write_csv(city["name"], forecast_list)
            s3_path = upload_to_s3(local_path, file_name)
            save_file_record(file_name, s3_path)
        return {"statusCode": 200, "body": "OK"}

    except Exception as e:
        logging.error(str(e))
        return {"statusCode": 500, "body": str(e)}
