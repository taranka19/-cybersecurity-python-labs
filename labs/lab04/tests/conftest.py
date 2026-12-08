import pytest


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    # Без успадкованого ключа й без справжніх запитів Requests
    monkeypatch.delenv("NVD_API_KEY", raising=False)
    monkeypatch.delattr("requests.sessions.Session.request")