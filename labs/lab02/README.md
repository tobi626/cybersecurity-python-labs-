# Лабораторна робота №2 — Розробка консольних утиліт для задач кібербезпеки

**Студент:** Гром Олексій Любомирович, група КБ-203
**Варіант 6:** Аудитор надійності та масок словників паролів

## Встановлення

Python 3.9 або новіший. Усі команди виконуються з кореня репозиторію.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Утиліта використовує лише стандартну бібліотеку Python; `ruff` у
`requirements.txt` потрібен для перевірки коду.

## Структура

```
labs/lab02/
├── __init__.py
├── main.py          # команди demo та analyze
├── task1.py         # Завдання 1: User, Admin, Session, AuditLog, UserAccount
├── task2.py         # Завдання 2: аудитор словника паролів
├── README.md
└── data/
    ├── data_v06/
    │   └── passwords.txt        # вхідний словник з lab2_data.zip
    └── mask_audit_report.json   # звіт, створюється командою analyze
```

## Вхідні дані

`data/data_v06/passwords.txt` з архіву `lab2_data.zip`: текстовий файл у
кодуванні UTF-8, один пароль на рядок (44 паролі). Порожні рядки
пропускаються, пробіли всередині пароля зберігаються.

## Завдання 1 — демонстрація класів

```bash
python -m labs.lab02.main demo
```

Показує успішний і невдалий вхід, зміну email із валідацією, права
адміністратора, завершення сеансу за таймаутом (900 с), вихід із системи,
вхід деактивованого користувача та записи `AuditLog`.

## Завдання 2 — аудит словника паролів

```bash
python -m labs.lab02.main analyze \
    --wordlist labs/lab02/data/data_v06/passwords.txt \
    --min-length 8 \
    --top-masks 5 \
    --output-stats labs/lab02/data/mask_audit_report.json
```

Без аргументів використовуються ці ж значення за замовчуванням:

```bash
python -m labs.lab02.main analyze
```

Утиліту також можна запустити напряму: `python -m labs.lab02.task2 ...`.

### Параметри CLI

| Аргумент | За замовчуванням | Опис |
|---|---|---|
| `--wordlist` | `labs/lab02/data/data_v06/passwords.txt` | шлях до словника паролів |
| `--min-length` | `8` | паролі, коротші за це значення, вважаються слабкими (ціле число > 0) |
| `--top-masks` | `5` | скільки найпоширеніших масок показати (ціле число > 0) |
| `--output-stats` | `labs/lab02/data/mask_audit_report.json` | куди зберегти JSON-звіт |
| `--progress-every` | `10000` | як часто логувати прогрес обробки |
| `--log-level` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |

### Маски паролів

Кожен символ замінюється класом: `u` — велика літера, `l` — мала, `d` — цифра,
`s` — спецсимвол (у тому числі пробіл). Латиниця і кирилиця враховуються.

- посимвольна маска: `Password1!` → `ulllllllds`;
- згорнута (структурна) маска, за якою рахується топ: `ulds`;
- категорія за складом класів: `Upper-Lower-Digit-Special`.

Словник читається генератором `read_wordlist()` рядок за рядком, тому великі
файли не завантажуються в пам'ять повністю. Підрахунок — через
`collections.Counter`.

### Приклад результату

```
[INFO] Processing dictionary file labs/lab02/data/data_v06/passwords.txt using generators...
[INFO] Analyzed 44 passwords.

=== Password Dictionary Audit Summary ===
Total Passwords      : 44
Weak Passwords (<8)  : 10 (22.7%)
Strong (all 4 classes): 16 (36.4%)
Average Length       : 10.0 characters
Length range         : 3..25

=== Top-5 Password Masks (u=Upper l=lower d=digit s=special) ===
1. All-Lower (l)                       : 10 (22.7%) [e.g. password]
2. Upper-Lower-Digit-Special (ulds)    : 7 (15.9%) [e.g. Password1!]
3. All-Digit (d)                       : 3 (6.8%) [e.g. 123456]
4. Lower-Digit (ld)                    : 2 (4.5%) [e.g. abc123]
5. Lower-Digit-Special (lds)           : 2 (4.5%) [e.g. short1!]
...
[INFO] Dictionary statistics saved to labs/lab02/data/mask_audit_report.json
```

JSON-звіт містить підсумок (`summary`), топ структурних масок
(`top_structure_masks`), топ категорій (`top_categories`) і розподіл
довжин (`length_distribution`).

### Поведінка при помилках

| Ситуація | Що відбувається | Код виходу |
|---|---|---|
| Нечисловий або непозитивний `--min-length` / `--top-masks` | argparse виводить помилку | 2 |
| Файл словника не існує або це директорія | `[ERROR] ...` у лог | 2 |
| Файл не в UTF-8 або помилка читання | `[ERROR] ...` у лог | 3 |
| Словник порожній | `[ERROR] ...` у лог | 4 |
| Не вдалося записати звіт | `[ERROR] ...` у лог | 5 |
| Слабких паролів ≥ 30% | `[WARNING]`, робота продовжується | 0 |

## Перевірка коду

```bash
ruff check .
ruff format --check .
```
