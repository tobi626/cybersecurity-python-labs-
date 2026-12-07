# Лабораторна робота №3 — Облік подій поштової безпеки (варіант 6)

Web API на FastAPI з базою SQLite для обліку підсумків перевірки повідомлень.

- **categories** — тип події: `phishing`, `malicious_attachment`, `spam`.
- **records** — спостереження: `code`, `title`, `category_id`, `value`, `status`.
- **value** — кількість виявлених подій у спостереженні, ціле число `>= 0`, одиниця `events`.
- **status** — стан опрацювання: `new`, `in_progress`, `done`.
- **Поріг:** 10 events.

## Встановлення

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Створення та заповнення бази

Команди виконуються з кореня репозиторію.

```bash
python -m labs.lab03.database
python -m labs.lab03.seed
```

Повторний запуск `seed` не змінює непорожню базу. Файл `labs/lab03/data/lab3.sqlite3` створюється програмою й не додається до Git.

## Запуск API

```bash
uvicorn labs.lab03.main:app --reload --host 127.0.0.1 --port 8000
```

- Swagger UI: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json

## Перевірка коду

```bash
ruff check labs/lab03 shared && ruff format --check labs/lab03 shared
```

## Маршрути

| Метод | Маршрут | Відповідь |
|---|---|---|
| GET | `/ping` | 200 |
| GET | `/student` | 200 |
| GET | `/categories` | 200 |
| POST | `/categories` | 201 / 409 / 422 |
| DELETE | `/categories/{category_id}` | 204 / 404 / 409 |
| GET | `/records` | 200 |
| GET | `/records/{record_id}` | 200 / 404 |
| POST | `/records` | 201 / 404 / 409 / 422 |
| PUT | `/records/{record_id}` | 200 / 404 / 409 / 422 |
| DELETE | `/records/{record_id}` | 204 / 404 |
| POST | `/records/bulk` | 201 / 404 / 409 / 422 |

Параметри `GET /records`: `category_id`, `status`, `min_value`, `q`, `limit` (1–100, типово 20), `offset` (типово 0).

## Приклади запитів

```bash
curl -i "http://127.0.0.1:8000/ping"
curl -i "http://127.0.0.1:8000/student"
curl -i "http://127.0.0.1:8000/categories"
curl -i "http://127.0.0.1:8000/records?category_id=1&status=new&limit=5&offset=0"
curl -i "http://127.0.0.1:8000/records?min_value=10"
```

Створення запису:

```bash
curl -i -X POST "http://127.0.0.1:8000/records" \
  -H "Content-Type: application/json" \
  -d '{"code":"V06-TEST","title":"Спостереження пошти тест","category_id":1,"value":11,"status":"new"}'
```

Повна заміна запису:

```bash
curl -i -X PUT "http://127.0.0.1:8000/records/9" \
  -H "Content-Type: application/json" \
  -d '{"code":"V06-TEST","title":"Спостереження пошти змінене","category_id":2,"value":3,"status":"done"}'
```

Видалення запису:

```bash
curl -i -X DELETE "http://127.0.0.1:8000/records/9"
```

Пакет, що скасовується через дублікат `code`:

```bash
curl -i -X POST "http://127.0.0.1:8000/records/bulk" \
  -H "Content-Type: application/json" \
  -d '[{"code":"V06-ROLLBACK","title":"Перший елемент","category_id":1,"value":4,"status":"new"},{"code":"V06-01","title":"Дублікат коду","category_id":2,"value":5,"status":"new"}]'
```
