from shared.student import VARIANT_NUMBER

APP_TITLE = "Облік подій поштової безпеки"
APP_DESCRIPTION = (
    f"Варіант {VARIANT_NUMBER}. Сервіс обліку підсумків перевірки повідомлень. "
    "Категорія визначає тип події (phishing, malicious_attachment, spam), "
    "value — кількість виявлених подій у спостереженні (одиниця: events, "
    "ціле число не менше 0), status — стан опрацювання спостереження. "
    "Поріг реагування: 10 events."
)

UNIT = "events"
THRESHOLD = 10
VALUE_MIN = 0
SQLITE_INT_MAX = 2**63 - 1

STATUSES = ("new", "in_progress", "done")
BULK_MIN_ITEMS = 1
BULK_MAX_ITEMS = 100
LIST_DEFAULT_LIMIT = 20
LIST_MAX_LIMIT = 100
