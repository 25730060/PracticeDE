CREATE TABLE IF NOT EXISTS light.controls_data_files (
    id SERIAL PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(512) NOT NULL,         -- S3 key đầy đủ
    status VARCHAR(50) NOT NULL CHECK (status IN ('new', 'extracted', 'extract_error')),
    logs TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS light.controls_data_checkpoints (
    code VARCHAR(50) PRIMARY KEY,             -- stg.hcm / dw.hcm / ...
    data_upto_ts TIMESTAMP,
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS light.stg_weathers_raw (
    id BIGSERIAL PRIMARY KEY,
    file_id INT NOT NULL REFERENCES light.controls_data_files(id),

    city_code VARCHAR(10) NOT NULL,           -- HCM / DN
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,

    weather_ts TIMESTAMP NOT NULL,           -- timestamp thực tế của bản ghi

    temp DOUBLE PRECISION,
    feels_like DOUBLE PRECISION,
    temp_min DOUBLE PRECISION,
    temp_max DOUBLE PRECISION,

    humidity INT,
    pressure INT,
    visibility INT,
    wind_speed DOUBLE PRECISION,
    wind_deg INT,
    clouds_percent INT,

    weather_main VARCHAR(50),
    weather_desc VARCHAR(255),

    created_at TIMESTAMP DEFAULT NOW()
);


CREATE TABLE IF NOT EXISTS light.dw_dim_location (
    location_id SERIAL PRIMARY KEY,
    city_code VARCHAR(10) NOT NULL,           -- HCM / DN
    city_name VARCHAR(255),

    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,

    lat_round DOUBLE PRECISION NOT NULL,
    lon_round DOUBLE PRECISION NOT NULL,

    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(lat_round, lon_round)
);


CREATE TABLE IF NOT EXISTS light.stg_weathers_daily (
    id BIGSERIAL PRIMARY KEY,

    location_id INT NOT NULL REFERENCES light.dw_dim_location(location_id),
    forecast_date DATE NOT NULL,

    temp_min DOUBLE PRECISION,
    temp_max DOUBLE PRECISION,
    temp_avg DOUBLE PRECISION,

    humidity_avg DOUBLE PRECISION,
    pressure_avg DOUBLE PRECISION,
    wind_speed_avg DOUBLE PRECISION,
    clouds_avg DOUBLE PRECISION,

    weather_main VARCHAR(50),
    weather_desc VARCHAR(255),

    latest_weather_ts TIMESTAMP NOT NULL,        -- để update checkpoint

    created_at TIMESTAMP DEFAULT NOW()
);


CREATE TABLE IF NOT EXISTS light.dw_weathers (
    id BIGSERIAL PRIMARY KEY,

    location_id INT NOT NULL REFERENCES light.dw_dim_location(location_id),
    forecast_date DATE NOT NULL,

    temp_min DOUBLE PRECISION,
    temp_max DOUBLE PRECISION,
    temp_avg DOUBLE PRECISION,

    humidity_avg DOUBLE PRECISION,
    pressure_avg DOUBLE PRECISION,
    wind_speed_avg DOUBLE PRECISION,
    clouds_avg DOUBLE PRECISION,

    weather_main VARCHAR(50),
    weather_desc VARCHAR(255),

    source_ts TIMESTAMP NOT NULL,

    created_at TIMESTAMP DEFAULT NOW(),

    UNIQUE(location_id, forecast_date)
);


INSERT INTO light.dw_dim_location (
    city_code, city_name, lat, lon, lat_round, lon_round
) VALUES
    ('HCM', 'Ho Chi Minh City', 10.8231, 106.6297, ROUND(10.8231, 4), ROUND(106.6297, 4)),
    ('DN',  'Da Nang City',     16.0471, 108.2068, ROUND(16.0471, 4), ROUND(108.2068, 4))
ON CONFLICT DO NOTHING;

INSERT INTO light.controls_data_checkpoints (code, data_upto_ts)
VALUES
    ('stg.hcm', '2000-01-01 00:00:00'),
    ('stg.dn',  '2000-01-01 00:00:00'),
    ('dw.hcm',  '2000-01-01 00:00:00'),
    ('dw.dn',   '2000-01-01 00:00:00')
ON CONFLICT (code) DO NOTHING;
