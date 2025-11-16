# src/pipelines/weathers/etl.py
import os
import csv
import tempfile
import logging
from datetime import datetime

from pipelines.helpers import db_helpers, s3_helpers, log_helpers

SCHEMA = "light"

# Checkpoint codes
CK_STG_HCM = "stg.hcm"
CK_STG_DN  = "stg.dn"
CK_DW_HCM  = "dw.hcm"
CK_DW_DN   = "dw.dn"


# ======================================================
# 🧰 Helper DB functions
# ======================================================

def get_checkpoint(cur, code: str) -> datetime | None:
    cur.execute(
        f"""
        SELECT data_upto_ts
        FROM {SCHEMA}.controls_data_checkpoints
        WHERE code = %s
        """,
        (code,)
    )
    row = cur.fetchone()
    return row[0] if row and row[0] is not None else None


def update_checkpoint(cur, code: str, ts: datetime):
    cur.execute(
        f"""
        UPDATE {SCHEMA}.controls_data_checkpoints
        SET data_upto_ts = %s,
            updated_at = NOW()
        WHERE code = %s
        """,
        (ts, code)
    )
    if cur.rowcount == 0:
        # fallback: insert nếu chưa có
        cur.execute(
            f"""
            INSERT INTO {SCHEMA}.controls_data_checkpoints (code, data_upto_ts, updated_at)
            VALUES (%s, %s, NOW())
            ON CONFLICT (code) DO UPDATE
            SET data_upto_ts = EXCLUDED.data_upto_ts,
                updated_at   = EXCLUDED.updated_at
            """,
            (code, ts)
        )


# ======================================================
# 1️⃣ EXTRACT: files on S3 -> light.stg_weathers_raw
# ======================================================

def extract(cur):
    """
    Phase extract:
    - Đọc controls_data_files status='new'
    - Download file từ S3
    - Parse CSV
    - Insert vào light.stg_weathers_raw
    - Update status -> extracted / extract_error
    """
    logging.info("🚀 Extract phase started...")

    cur.execute(
        f"""
        SELECT id, file_path
        FROM {SCHEMA}.controls_data_files
        WHERE status = 'new'
        ORDER BY id
        """
    )
    files = cur.fetchall()
    logging.info(f"Found {len(files)} NEW file(s) to process.")

    for file_id, s3_key in files:
        logging.info(f"Processing file_id={file_id}, s3_key={s3_key}")
        try:
            with tempfile.NamedTemporaryFile(delete=False) as tmp:
                local_path = tmp.name

            # 1) Download
            s3_helpers.download_to_tmp(s3_key, local_path)

            # 2) Read CSV & insert rows
            inserted = 0
            with open(local_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    # Giả sử các cột trong CSV:
                    # city_code, lat, lon, weather_ts, temp, humidity, pressure
                    cur.execute(
                        f"""
                        INSERT INTO {SCHEMA}.stg_weathers_raw (
                            file_id,
                            city_code,
                            lat,
                            lon,
                            weathers_ts,
                            temp,
                            humidity,
                            pressure
                        )
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                        """,
                        (
                            file_id,
                            row["city_code"],
                            float(row["lat"]),
                            float(row["lon"]),
                            row["weather_ts"],  # ISO string, PG tự cast
                            float(row["temp"]),
                            int(row["humidity"]),
                            int(row["pressure"]),
                        )
                    )
                    inserted += 1

            logging.info(f"✅ File {file_id} inserted {inserted} rows into stg_weathers_raw.")

            # 3) Update controls_data_files status -> extracted
            cur.execute(
                f"""
                UPDATE {SCHEMA}.controls_data_files
                SET status = 'extracted',
                    logs   = NULL,
                    updated_at = NOW()
                WHERE id = %s
                """,
                (file_id,)
            )
        except Exception as e:
            logging.error(f"❌ Extract error for file_id={file_id}: {e}")
            cur.execute(
                f"""
                UPDATE {SCHEMA}.controls_data_files
                SET status = 'extract_error',
                    logs   = %s,
                    updated_at = NOW()
                WHERE id = %s
                """,
                (str(e), file_id)
            )
            # không raise, để xử lý file khác

    logging.info("🏁 Extract phase finished.")


# ======================================================
# 2️⃣ TRANSFORM: stg_weathers_raw -> stg_weathers_daily
# ======================================================

def transform(cur):
    """
    Phase transform:
    - Cho từng khu vực (HCM, DN):
      + Đọc checkpoint stg.*
      + Lấy data > checkpoint từ stg_weathers_raw
      + Join dim_location
      + Aggregate theo ngày
      + Upsert vào stg_weathers_daily
      + Update checkpoint
    """
    logging.info("⚙️ Transform phase started...")

    transform_location(cur, location_code="HCM", ck_code=CK_STG_HCM)
    transform_location(cur, location_code="DN",  ck_code=CK_STG_DN)

    logging.info("🏁 Transform phase finished.")


def transform_location(cur, location_code: str, ck_code: str):
    logging.info(f"➡ Transform for location={location_code} (checkpoint={ck_code})")

    ck_ts = get_checkpoint(cur, ck_code)
    if ck_ts is None:
        ck_ts = datetime(1970, 1, 1)

    logging.info(f"Current checkpoint {ck_code} = {ck_ts}")

    # Lấy data cần transform: join dim_location, lọc theo city_code & weathers_ts > checkpoint
    cur.execute(
        f"""
        SELECT 
            d.location_id,
            date(r.weathers_ts) AS forecast_date,
            MIN(r.temp)        AS temp_min,
            MAX(r.temp)        AS temp_max,
            AVG(r.temp)        AS temp_avg,
            AVG(r.humidity)    AS humidity_avg,
            AVG(r.pressure)    AS pressure_avg,
            MAX(r.weathers_ts) AS max_ts  -- để cập nhật checkpoint
        FROM {SCHEMA}.stg_weathers_raw r
        JOIN {SCHEMA}.dw_dim_location d
          ON ROUND(r.lat, 4) = d.lat_round
         AND ROUND(r.lon, 4) = d.lon_round
        WHERE d.location_code = %s
          AND r.weathers_ts   > %s
        GROUP BY d.location_id, date(r.weathers_ts)
        ORDER BY forecast_date;
        """,
        (location_code, ck_ts)
    )
    rows = cur.fetchall()
    if not rows:
        logging.info(f"No new data to transform for {location_code}.")
        return

    logging.info(f"Transforming {len(rows)} daily rows for {location_code}.")

    max_ts_for_checkpoint = ck_ts
    for (
        location_id,
        forecast_date,
        temp_min,
        temp_max,
        temp_avg,
        humidity_avg,
        pressure_avg,
        max_ts,
    ) in rows:
        # Upsert vào stg_weathers_daily
        cur.execute(
            f"""
            INSERT INTO {SCHEMA}.stg_weathers_daily (
                location_id,
                forecast_date,
                temp_min,
                temp_max,
                temp_avg,
                humidity,
                pressure
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (location_id, forecast_date)
            DO UPDATE SET
                temp_min = EXCLUDED.temp_min,
                temp_max = EXCLUDED.temp_max,
                temp_avg = EXCLUDED.temp_avg,
                humidity = EXCLUDED.humidity,
                pressure = EXCLUDED.pressure
            """,
            (
                location_id,
                forecast_date,
                temp_min,
                temp_max,
                temp_avg,
                humidity_avg,
                pressure_avg,
            )
        )

        if max_ts and max_ts > max_ts_for_checkpoint:
            max_ts_for_checkpoint = max_ts

    # Update checkpoint cho location này
    update_checkpoint(cur, ck_code, max_ts_for_checkpoint)
    logging.info(f"✅ Updated checkpoint {ck_code} -> {max_ts_for_checkpoint}")


# ======================================================
# 3️⃣ LOAD: stg_weathers_daily -> dw_weathers
# ======================================================

def load(cur):
    """
    Phase load:
    - Cho từng location:
      + Đọc checkpoint dw.*
      + Lấy record ở stg_weathers_daily có forecast_date > checkpoint
      + Upsert vào dw_weathers
      + Update checkpoint
      + (optional) dọn staging theo checkpoint
    """
    logging.info("📦 Load phase started...")

    load_location(cur, location_code="HCM", ck_code=CK_DW_HCM)
    load_location(cur, location_code="DN",  ck_code=CK_DW_DN)

    # Optional: cleanup staging theo checkpoint
    cleanup_staging(cur)

    logging.info("🏁 Load phase finished.")


def load_location(cur, location_code: str, ck_code: str):
    logging.info(f"➡ Load for location={location_code} (checkpoint={ck_code})")

    ck_ts = get_checkpoint(cur, ck_code)
    if ck_ts is None:
        # Với daily thì dùng date, nhưng cột là TIMESTAMP vẫn ok
        ck_ts = datetime(1970, 1, 1)

    logging.info(f"Current DW checkpoint {ck_code} = {ck_ts}")

    # Lấy location_ids tương ứng location_code
    cur.execute(
        f"""
        SELECT location_id
        FROM {SCHEMA}.dw_dim_location
        WHERE location_code = %s
        """,
        (location_code,)
    )
    ids = [r[0] for r in cur.fetchall()]
    if not ids:
        logging.warning(f"No dim_location found for {location_code}, skip.")
        return

    cur.execute(
        f"""
        SELECT
            d.location_id,
            s.forecast_date,
            s.temp_min,
            s.temp_max,
            s.temp_avg,
            s.humidity,
            s.pressure
        FROM {SCHEMA}.stg_weathers_daily s
        JOIN {SCHEMA}.dw_dim_location d
          ON s.location_id = d.location_id
        WHERE d.location_code = %s
          AND s.forecast_date > %s
        ORDER BY s.forecast_date
        """,
        (location_code, ck_ts.date())
    )
    rows = cur.fetchall()
    if not rows:
        logging.info(f"No new daily data to load for {location_code}.")
        return

    logging.info(f"Loading {len(rows)} rows into dw_weathers for {location_code}.")
    max_forecast_date = ck_ts.date()

    for (
        location_id,
        forecast_date,
        temp_min,
        temp_max,
        temp_avg,
        humidity,
        pressure,
    ) in rows:
        cur.execute(
            f"""
            INSERT INTO {SCHEMA}.dw_weathers (
                location_id,
                forecast_date,
                temp_min,
                temp_max,
                temp_avg,
                humidity,
                pressure
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (location_id, forecast_date)
            DO UPDATE SET
                temp_min = EXCLUDED.temp_min,
                temp_max = EXCLUDED.temp_max,
                temp_avg = EXCLUDED.temp_avg,
                humidity = EXCLUDED.humidity,
                pressure = EXCLUDED.pressure
            """,
            (
                location_id,
                forecast_date,
                temp_min,
                temp_max,
                temp_avg,
                humidity,
                pressure,
            )
        )
        if forecast_date > max_forecast_date:
            max_forecast_date = forecast_date

    # Update checkpoint DW
    update_checkpoint(cur, ck_code, datetime.combine(max_forecast_date, datetime.min.time()))
    logging.info(f"✅ Updated DW checkpoint {ck_code} -> {max_forecast_date}")


def cleanup_staging(cur):
    """
    Dọn dữ liệu staging dựa trên checkpoint.
    - Xóa raw <= min(stg.hcm, stg.dn)
    - Xóa daily <= min(dw.hcm, dw.dn)
    """
    logging.info("🧹 Cleanup staging tables...")

    # min checkpoint transform
    cur.execute(
        f"""
        SELECT MIN(data_upto_ts)
        FROM {SCHEMA}.controls_data_checkpoints
        WHERE code IN (%s, %s)
        """,
        (CK_STG_HCM, CK_STG_DN)
    )
    row = cur.fetchone()
    min_stg_ts = row[0] if row and row[0] is not None else None

    if min_stg_ts:
        cur.execute(
            f"""
            DELETE FROM {SCHEMA}.stg_weathers_raw
            WHERE weathers_ts <= %s
            """,
            (min_stg_ts,)
        )
        logging.info(f"Deleted raw rows with weathers_ts <= {min_stg_ts}")

    # min checkpoint DW (dùng forecast_date)
    cur.execute(
        f"""
        SELECT MIN(data_upto_ts)
        FROM {SCHEMA}.controls_data_checkpoints
        WHERE code IN (%s, %s)
        """,
        (CK_DW_HCM, CK_DW_DN)
    )
    row = cur.fetchone()
    min_dw_ts = row[0] if row and row[0] is not None else None

    if min_dw_ts:
        cur.execute(
            f"""
            DELETE FROM {SCHEMA}.stg_weathers_daily
            WHERE forecast_date <= %s
            """,
            (min_dw_ts.date(),)
        )
        logging.info(f"Deleted daily rows with forecast_date <= {min_dw_ts.date()}")


# ======================================================
# 🏁 MAIN RUN
# ======================================================

def run():
    log_helpers.set_log_level()
    conn = db_helpers.get_db_connection()
    cur = conn.cursor()
    try:
        extract(cur)
        transform(cur)
        load(cur)
        conn.commit()
        logging.info("🎉 ETL Weather pipeline completed successfully.")
    except Exception as e:
        conn.rollback()
        logging.error(f"❌ ETL Weather pipeline failed: {e}")
        raise
    finally:
        cur.close()
        conn.close()
