"""Фикстуры для headless-тестов интерфейса.

История: в CI не устанавливался pytest-playwright, своего conftest с фикстурой
page не было, поэтому все e2e падали на setup с «fixture 'page' not found».
Шаг при этом рапортовал success из-за «| tee» без pipefail, и 13 прогонов
подряд выглядели зелёными, не выполнив ни одного теста.

Здесь фикстуры объявлены явно и НЕ зависят от версии плагина. Если playwright
не установлен — все тесты падают с внятным сообщением, а не пропускаются
тихо: молчание и было причиной того, что проблему не замечали 13 раз.
"""
import os

import pytest

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_ERROR = None
except Exception as exc:  # noqa: BLE001
    sync_playwright = None
    PLAYWRIGHT_ERROR = f"{type(exc).__name__}: {exc}"


def pytest_report_header(config):
    msg = ("playwright: " + ("OK" if PLAYWRIGHT_ERROR is None
                             else f"НЕДОСТУПЕН ({PLAYWRIGHT_ERROR})"))
    print(msg)
    return msg


@pytest.fixture(scope="session")
def browser():
    if sync_playwright is None:
        pytest.fail(f"playwright не установлен: {PLAYWRIGHT_ERROR}. "
                    "e2e-тесты интерфейса не могут выполняться без него.")
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(
                args=["--no-sandbox", "--disable-dev-shm-usage"])
        except Exception as exc:  # noqa: BLE001
            pytest.fail(f"Chromium не запускается: {exc}")
        yield b
        b.close()


@pytest.fixture
def page(browser):
    """Свежая страница на каждый тест."""
    context = browser.new_context(
        viewport={"width": 1280, "height": 800},
        device_scale_factor=1,
    )
    pg = context.new_page()
    pg.set_default_timeout(15000)
    yield pg
    context.close()
