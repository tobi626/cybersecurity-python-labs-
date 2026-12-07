# Лабораторна робота №4 — Інтеграція з NVD API та тестування (варіант 6)

Консольна утиліта шукає запис про вразливість у National Vulnerability Database
(NVD CVE API 2.0) за ідентифікатором CVE, перевіряє відповідь, вибирає оцінку
CVSS v3.1 і застосовує правило варіанта. Результат — один JSON-об'єкт у `stdout`.

## Варіант 6 — високий вплив на цілісність

Правило: `score >= 7.0` **і** `cvssData.integrityImpact == "HIGH"` у тій самій
вибраній оцінці.

`integrityImpact` — метрика CVSS v3.1, яка описує вплив успішної атаки на
цілісність даних (`NONE`, `LOW`, `HIGH`). `HIGH` означає, що зловмисник може
змінювати будь-які дані або зміни мають серйозні наслідки.

## Встановлення

Python 3.12+. Усі команди виконуються з кореня репозиторію в активованому
віртуальному середовищі.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Запуск

Локальний режим (без мережі, синтетичний запис `CVE-2099-10001`):

```bash
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
```

Мережевий режим (один ручний запит до NVD):

```bash
python -m labs.lab04.main --cve CVE-2021-44228
```

Необов'язковий ключ NVD передається через змінну середовища й надсилається лише
в заголовку `apiKey`:

```bash
export NVD_API_KEY="ваш-ключ"
```

Приклади помилкових запусків (код 2 — неправильний CVE, код 1 — відсутній файл):

```bash
python -m labs.lab04.main --cve cve-2021-44228
```

```bash
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/missing.json
```

## Формат звіту

| Ключ | Значення |
|---|---|
| `cve_id` | запитаний ідентифікатор |
| `variant` | номер варіанта (6) |
| `description` | англійський опис або `null` |
| `vuln_status` | статус NVD або `null` |
| `cvss_version` | `"3.1"` або `null` |
| `score` | вибрана оцінка або `null` |
| `score_source` | джерело оцінки або `null` |
| `vector` | вектор оцінки або `null` |
| `rule` | `{"threshold": 7.0, "field": "integrityImpact", "expected": "HIGH"}` |
| `observed` | значення `integrityImpact` або `null` |
| `decision` | `not_found`, `rejected`, `insufficient_data`, `review` або `other` |

Вибір оцінки: перший елемент `cvssMetricV31` з `type="Primary"`, інакше перший
елемент списку.

## Коди завершення

| Код | Значення |
|---|---|
| 0 | звіт сформовано (зокрема `not_found` чи `insufficient_data`) |
| 1 | помилка мережі, HTTP, читання файла, JSON або структури даних |
| 2 | неправильні аргументи або номер варіанта |

## Перевірка

```bash
python -m pytest labs/lab04/tests -q
```

```bash
ruff check labs/lab04 && ruff format --check labs/lab04
```

Тести не звертаються до мережі: `tests/conftest.py` перед кожним тестом видаляє
`NVD_API_KEY` і забороняє справжні запити Requests.

## Структура

```
labs/lab04/
├── main.py
├── api_client.py
├── analysis.py
├── data/
│   └── nvd_sample.json
└── tests/
    ├── conftest.py
    ├── factories.py
    ├── test_analysis.py
    ├── test_api_client.py
    └── test_main.py
```
