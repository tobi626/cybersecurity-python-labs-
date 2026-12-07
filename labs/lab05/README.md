# Лабораторна робота №5 — Парсинг HTML та аналіз даних (варіант 6)

Програма розбирає дві локальні HTML-сторінки, очищує записи, будує групові зведення,
обчислює середнє й стандартне відхилення та коефіцієнт кореляції Пірсона.

## Варіант 6 — туристичні пропозиції

| Параметр | Значення |
|---|---|
| Одиниця спостереження | тур |
| `x` | кількість ночей |
| `y` | вартість, грн |
| Поріг `T` | 20000 грн |
| Правило відбору | `y >= 20000` |

Дані синтетичні й не є реальними пропозиціями. Поріг — параметр вправи.

## Встановлення

Python 3.12+. Усі команди виконуються з кореня репозиторію в активованому
віртуальному середовищі.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Вхідні дані

`labs/lab05/data/variant_06/page_1.html` і `page_2.html` з архіву `lab5_data.zip`.
Записи — картки `main#measurements article.measurement`, по 20 на сторінці.

## Запуск

```bash
python -m labs.lab05.main --input-dir labs/lab05/data/variant_06 --output-dir labs/lab05/results/run_01
```

Каталог результатів має бути новим або порожнім: непорожній каталог не
перезаписується. Для наступного запуску виберіть інший каталог, наприклад
`labs/lab05/results/run_02`.

Приклад помилкового запуску (каталог `run_01` уже містить результати):

```bash
python -m labs.lab05.main --input-dir labs/lab05/data/variant_06 --output-dir labs/lab05/results/run_01
```

## Вихідні файли

| Файл | Зміст |
|---|---|
| `clean.csv` | придатні рядки без повторів; дата `YYYY-MM-DD`, пропущений `y` — порожня комірка |
| `rejected.csv` | непридатні рядки з первинними полями та колонкою `reason` |
| `group_summary.csv` | `group`, `rows`, `known_y`, `missing_y`, `mean_y`, `median_y`, `above_count` |
| `summary.json` | варіант, поріг, показники якості, середнє та std (`ddof=0`), кореляція |

Коди завершення: `0` — усі файли записано; `1` — помилка вхідних даних,
обчислення чи запису; `2` — неправильні аргументи.

## Перевірка

```bash
python -m pytest labs/lab05/tests -q
```

```bash
ruff check labs/lab05 && ruff format --check labs/lab05
```

## Структура

```
labs/lab05/
├── main.py
├── parsing.py
├── analysis.py
├── data/
│   └── variant_06/
│       ├── page_1.html
│       └── page_2.html
├── results/
│   └── run_01/
├── tests/
│   └── test_pipeline.py
└── README.md
```

`parsing.py` перетворює HTML на первинні записи, `analysis.py` очищує дані й
обчислює показники, `main.py` читає файли, обробляє помилки та записує результати.
