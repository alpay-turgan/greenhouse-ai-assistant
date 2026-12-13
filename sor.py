import os
import re

import psycopg
from fastapi import APIRouter, HTTPException
from google import genai
from google.genai import errors as genai_errors
from psycopg.rows import dict_row
from pydantic import BaseModel

router = APIRouter()

SCHEMA = """
greenhouses(id INT, name TEXT, crop TEXT)
  -- 5 sera: Sera 1 domates, Sera 2 biber, Sera 3 salatalık, Sera 4 patlıcan, Sera 5 çilek
sensor_readings(id INT, greenhouse_id INT -> greenhouses.id, measured_at TIMESTAMPTZ,
                temperature_c NUMERIC, humidity_pct NUMERIC, soil_moisture_pct NUMERIC)
  -- saatlik ölçümler, son 60 gün
"""

PROMPT = """Sen bir PostgreSQL uzmanısın. Kullanıcının sorusunu aşağıdaki şemaya göre TEK bir SELECT sorgusuna çevir.
Kurallar:
- Sadece SELECT yaz; veri değiştiren komut yasak.
- Soru veri silmeyi, değiştirmeyi ya da eklemeyi istiyorsa veya bu şemayla cevaplanamıyorsa SQL yazma, sadece REDDET yaz.
- "son 7 gün" gibi zaman ifadeleri için now() kullan.
- Sadece SQL döndür; açıklama ya da kod bloğu işareti ekleme.

Şema:
{schema}

Soru: {question}
SQL:"""

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|call)\b",
    re.IGNORECASE,
)


class Soru(BaseModel):
    soru: str


def generate_sql(question: str) -> str:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    response = client.models.generate_content(
        model=os.environ["LLM_MODEL"],
        contents=PROMPT.format(schema=SCHEMA, question=question),
    )
    text = (response.text or "").strip()
    text = re.sub(r"^```(?:sql)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def is_safe_select(sql: str) -> bool:
    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        return False
    if not re.match(r"^(select|with)\b", s, re.IGNORECASE):
        return False
    return not FORBIDDEN.search(s)


def run_readonly(sql: str) -> list[dict]:
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '5s'")
        return conn.execute(sql).fetchmany(200)


@router.post("/sor")
def sor(body: Soru):
    try:
        sql = generate_sql(body.soru)
    except genai_errors.APIError as e:
        raise HTTPException(
            status_code=503,
            detail={"hata": "Dil modeline şu an ulaşılamıyor, biraz sonra tekrar dene.", "kod": getattr(e, "code", None)},
        )
    if sql.upper().startswith("REDDET"):
        raise HTTPException(status_code=400, detail={"hata": "Bu asistan sadece veri okur; soru reddedildi."})
    if not is_safe_select(sql):
        raise HTTPException(status_code=400, detail={"hata": "Güvenli olmayan SQL", "sql": sql})
    try:
        rows = run_readonly(sql)
    except psycopg.Error as e:
        raise HTTPException(status_code=400, detail={"hata": str(e).strip(), "sql": sql})
    return {"soru": body.soru, "sql": sql, "sonuc": rows}
