# Greenhouse AI Assistant (Text-to-SQL)

> Ask a question about greenhouse sensor data in plain Turkish. An LLM turns it into SQL, the API checks the query, runs it read-only on PostgreSQL and returns both the query and the result.

All data in this repository is **synthetic**: 5 greenhouses with hourly temperature, humidity and soil moisture readings for the last 60 days.

## Example

```bash
curl -X POST http://127.0.0.1:8000/sor \
  -H "Content-Type: application/json" \
  -d '{"soru": "Hangi seranın ortalama sıcaklığı en yüksek?"}'
```

*"Which greenhouse has the highest average temperature?"*

```json
{
  "soru": "Hangi seranın ortalama sıcaklığı en yüksek?",
  "sql": "SELECT g.name FROM greenhouses g JOIN sensor_readings sr ON g.id = sr.greenhouse_id GROUP BY g.id, g.name ORDER BY AVG(sr.temperature_c) DESC LIMIT 1;",
  "sonuc": [{"name": "Sera 4"}]
}
```

The SQL is always returned, so the answer can be checked.

## How it works

```
Question ─► Gemini (schema + rules) ─► SQL ─► safety check ─► read-only transaction ─► PostgreSQL ─► JSON
```

### Safety layers

The model's output is treated as untrusted input:

1. **Prompt rule:** the model answers `REDDET` (refuse) when a question asks to change data or does not fit the schema.
2. **Query check:** only a single `SELECT` or `WITH` statement passes. Keywords such as `DELETE`, `DROP` and `UPDATE` are blocked.
3. **Read-only transaction:** generated SQL runs in a transaction that rejects writes.
4. **Least-privilege user:** the API connects as `sera_okuyucu`, a PostgreSQL role that can only `SELECT`. Writes fail with `permission denied` even if the application code is bypassed.
5. **Limits:** 5-second statement timeout and at most 200 rows per answer.

## Evaluation

`evals/run_eval.py` measures execution accuracy: it runs the generated SQL and a hand-written reference query, then compares the results, not the SQL text.

| Run | Model | Score |
|---|---|---|
| 2026-12-13 | gemini-3.8-flash | 5/5 |

The full report is in [`evals/last_run.json`](evals/last_run.json). Five questions is a small set, so this is a smoke test rather than a benchmark.

## Run it locally

Requirements: Python 3.12, Docker and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/alpay-turgan/greenhouse-ai-assistant.git
cd greenhouse-ai-assistant

# 1. Database
docker run -d --name sera-db -e POSTGRES_PASSWORD=CHANGE_ME -e POSTGRES_DB=sera -p 5432:5432 postgres:16
docker exec -i sera-db psql -U postgres -d sera < seed.sql   # wait a few seconds after the first command
docker exec -i sera-db psql -U postgres -d sera < readonly_user.sql
docker exec -it sera-db psql -U postgres -d sera -c '\password sera_okuyucu'   # letters and digits only

# 2. Python environment
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Settings: put the sera_okuyucu password and your API key in .env
cp .env.example .env

# 4. API
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/docs to try the endpoints in the browser. To run the evaluation:

```bash
python evals/run_eval.py
```

The seed data is generated relative to the current time. Run `seed.sql` again if "last 7 days" questions start returning nothing.

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | API and database status |
| GET | `/greenhouses` | Greenhouses with average temperature and humidity |
| POST | `/sor` | Turkish question in, SQL and result out |

## Tech stack

Python · FastAPI · PostgreSQL · psycopg 3 · Docker · Gemini API

## Next steps

- [x] Separate read-only database user
- [ ] Larger evaluation set, including questions that must be refused
- [ ] Docker Compose setup
- [ ] Cloud deployment
