DROP TABLE IF EXISTS sensor_readings;
DROP TABLE IF EXISTS greenhouses;

CREATE TABLE greenhouses (
    id   SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    crop TEXT NOT NULL
);

CREATE TABLE sensor_readings (
    id                BIGSERIAL PRIMARY KEY,
    greenhouse_id     INT NOT NULL REFERENCES greenhouses(id),
    measured_at       TIMESTAMPTZ NOT NULL,
    temperature_c     NUMERIC(4,1),
    humidity_pct      NUMERIC(4,1),
    soil_moisture_pct NUMERIC(4,1)
);

INSERT INTO greenhouses (name, crop) VALUES
    ('Sera 1', 'domates'),
    ('Sera 2', 'biber'),
    ('Sera 3', 'salatalık'),
    ('Sera 4', 'patlıcan'),
    ('Sera 5', 'çilek');

-- Each greenhouse gets its own baseline (crop-like differences).
-- Sera 3 has a humidity problem in the last 7 days (+8 points) on purpose.
INSERT INTO sensor_readings (greenhouse_id, measured_at, temperature_c, humidity_pct, soil_moisture_pct)
SELECT
    g.id,
    t,
    round((p.base_temp + 6 * sin(2 * pi() * extract(hour FROM t) / 24 - pi() / 2) + (random() * 3 - 1.5))::numeric, 1),
    round(least(99.0,
        p.base_hum - 15 * sin(2 * pi() * extract(hour FROM t) / 24 - pi() / 2) + (random() * 10 - 5)
        + CASE WHEN g.name = 'Sera 3' AND t >= now() - interval '7 days' THEN 8 ELSE 0 END
    )::numeric, 1),
    round((p.base_soil + random() * 20)::numeric, 1)
FROM greenhouses g
JOIN (VALUES
    (1, 24.0, 68.0, 35.0),
    (2, 25.0, 65.0, 38.0),
    (3, 23.0, 72.0, 42.0),
    (4, 26.0, 62.0, 33.0),
    (5, 18.0, 70.0, 40.0)
) AS p(id, base_temp, base_hum, base_soil) ON p.id = g.id
CROSS JOIN generate_series(now() - interval '60 days', now(), interval '1 hour') AS t;
