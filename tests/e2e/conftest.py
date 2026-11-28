"""Фикстуры для headless-тестов интерфейса.

Найдено при разборе: в CI не был установлен pytest-playwright, поэтому все
тесты e2e падали на setup с «fixture 'page' not found». Шаг рапортовал success
из-за «| tee» без pipefail, и 13 прогонов подряд выглядели зелёными, хотя
ни один тест не выполнялся. Скриншоты при этом не создавались вообще.

Фикстура page объявлена здесь явно, чтобы не зависеть от плагина: tests/e2e
сможет работать и без pytest-playwright.
"""
import os

import pytest

playwright_api = pytest.importorskip(
    "playwright.sync_api", reason="playwright не установлен — e2e только в CI")


@pytest.fixture(scope="session")
def browser():
    """Один браузер на весь прогон: запуск Chromium стоит секунды."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        try:
            b = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
        except Exception as exc:  # noqa: BLE001
            pytest.skip(f"Chromium не запускается: {exc}")
        yield b
        b.close()


@pytest.fixture
def page(browser):
    """Свежая страница на каждый тест — как требует синхронный API."""
    context = browser.new_context(
        viewport={"width": 1280, "height": 800},
        device_scale_factor=1,
    )
    pg = context.new_page()
    pg.set_default_timeout(15000)
    yield pg
    context.close()
