import os

import psycopg
from dotenv import load_dotenv
from fastapi import FastAPI
from psycopg.rows import dict_row

load_dotenv()
DB_URL = os.environ["DATABASE_URL"]

app = FastAPI(title="Greenhouse AI Assistant")


def query(sql: str, params: tuple | None = None) -> list[dict]:
    with psycopg.connect(DB_URL, row_factory=dict_row) as conn:
        return conn.execute(sql, params).fetchall()


@app.get("/health")
def health():
    version = query("SELECT version() AS v")[0]["v"]
    return {"status": "ok", "database": version.split(",")[0]}


@app.get("/greenhouses")
def greenhouses():
    return query(
        """
        SELECT g.id, g.name, g.crop,
               round(avg(r.temperature_c), 1) AS avg_temp_c,
               round(avg(r.humidity_pct), 1)  AS avg_humidity_pct,
               count(*)                       AS readings
        FROM greenhouses g
        JOIN sensor_readings r ON r.greenhouse_id = g.id
        GROUP BY g.id
        ORDER BY g.id
        """
    )

from sor import router as sor_router
app.include_router(sor_router)
