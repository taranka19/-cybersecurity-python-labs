"""Клієнт NVD CVE API 2.0: заголовки та один GET-запит."""

import os

import requests

NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
TIMEOUT = (3.05, 10)  # (з'єднання, читання)


class ApiError(Exception):
    """Помилка отримання даних. Повідомлення безпечне: без ключів і заголовків."""


def build_headers() -> dict[str, str]:
    """Повертає заголовки запиту; apiKey додається лише за непорожнього ключа."""
    headers = {"Accept": "application/json"}
    # Ключ читаємо під час виклику, а не при імпорті
    key = os.getenv("NVD_API_KEY")
    if key and key.strip():
        headers["apiKey"] = key.strip()
    return headers


def fetch_response(cve_id: str) -> object:
    """Виконує один GET-запит до NVD і повертає декодований JSON."""
    try:
        response = requests.get(
            NVD_URL,
            params={"cveId": cve_id},
            headers=build_headers(),
            timeout=TIMEOUT,
            allow_redirects=False,  # перенаправлення не приймаємо
        )
        response.raise_for_status()
        # Через allow_redirects=False 3xx не є винятком, тому статус перевіряємо окремо
        if response.status_code != 200:
            raise ApiError(f"Неочікуваний HTTP-статус: {response.status_code}")
        return response.json()
    except requests.exceptions.Timeout:  # раніше за ConnectionError (ConnectTimeout)
        raise ApiError("Перевищено час очікування відповіді NVD") from None
    except requests.exceptions.ConnectionError:
        raise ApiError("Не вдалося встановити з'єднання з NVD") from None
    except requests.exceptions.HTTPError as exc:
        status = getattr(exc.response, "status_code", "невідомий")
        raise ApiError(f"HTTP-помилка, статус {status}") from None
    except requests.exceptions.JSONDecodeError:  # раніше за RequestException
        raise ApiError("Відповідь NVD не є коректним JSON") from None
    except requests.exceptions.RequestException:
        raise ApiError("Помилка мережевого запиту до NVD") from None