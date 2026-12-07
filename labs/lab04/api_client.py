import os
from typing import Any

import requests

NVD_API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
REQUEST_TIMEOUT = (3.05, 10)
API_KEY_ENV = "NVD_API_KEY"


class UnexpectedStatusError(Exception):
    """Сервер відповів без HTTP-помилки, але статус не дорівнює 200."""

    def __init__(self, status_code: int) -> None:
        super().__init__(f"Неочікуваний HTTP-статус {status_code}")
        self.status_code = status_code


def build_headers() -> dict[str, str]:
    """Повертає заголовки запиту; apiKey додається, лише якщо ключ задано.

    Ключ читається зі змінної середовища під час виклику. Порожнє значення або
    значення лише з пробілів означає запуск без ключа.
    """
    headers = {"Accept": "application/json"}
    api_key = os.getenv(API_KEY_ENV, "").strip()
    if api_key:
        headers["apiKey"] = api_key
    return headers


def fetch_response(cve_id: str) -> Any:
    """Виконує один GET-запит до NVD CVE API 2.0 і повертає декодований JSON.

    Винятки Requests (з'єднання, таймаут, HTTPError, JSONDecodeError) не
    перехоплюються: їх обробляє командний інтерфейс. Перевірку структури даних
    виконує модуль analysis.
    """
    response = requests.get(
        NVD_API_URL,
        params={"cveId": cve_id},
        headers=build_headers(),
        timeout=REQUEST_TIMEOUT,
        allow_redirects=False,
    )
    response.raise_for_status()
    if response.status_code != 200:
        raise UnexpectedStatusError(response.status_code)
    return response.json()
