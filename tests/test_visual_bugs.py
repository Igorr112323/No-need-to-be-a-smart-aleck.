"""Регрессия на баги, найденные по скриншотам 28.11.2026.

Каждый тест соответствует дефекту, который был виден на реальном снимке
интерфейса из CI, а не выдуман из кода.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP_JS = (ROOT / "web/js/app.js").read_text(encoding="utf-8")
APP_CSS = (ROOT / "web/css/app.css").read_text(encoding="utf-8")


def code_only(src: str) -> str:
    """Убирает комментарии, чтобы проверять код, а не текст о коде."""
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    out = []
    for line in src.split("\n"):
        stripped = line.strip()
        if stripped.startswith("//"):
            continue
        out.append(line)
    return "\n".join(out)


JS = code_only(APP_JS)


def test_no_call_to_undefined_loadOne():
    """loadOne вызывалась, но нигде не объявлена — панель «До/После» падала.

    На снимке 15-compare-panel консоль выдавала «loadOne is not defined»
    при каждом клике по паре.
    """
    assert "loadOne" not in JS, "снова появился вызов необъявленной loadOne"


def test_every_called_function_is_declared():
    """Дымовая проверка: ключевые функции существуют, а не только вызываются."""
    for name in ("fitCameraToObject", "frameCompareView", "renderCompare",
                 "syncTitlebar", "showPopover", "showToast"):
        assert re.search(rf"function {name}\s*\(", JS), f"{name} не объявлена"
        assert re.search(rf"\b{name}\s*\(", JS), f"{name} нигде не вызывается"


def test_titlebar_updates_after_model_load():
    """Заголовок вечно показывал «Полотно пусто»: syncTitlebar не вызывалась."""
    assert "syncTitlebar();" in JS, "syncTitlebar снова не вызывается"


FIT_JS = code_only((ROOT / "web/js/camera-fit.js").read_text(encoding="utf-8"))


def test_camera_fit_uses_fov_not_constant():
    """Модель обрезалась краями окна: камера ставилась по константам.

    Математика вписывания вынесена в web/js/camera-fit.js; числа проверяет
    tests/test_camera_fit.py, здесь — что приложение её использует.
    """
    assert "fitCameraToObject" in JS
    assert "camera.position.set(110, 90, 110)" not in JS, \
        "вернулась жёсткая установка камеры — деталь снова обрежется"
    assert "fitToFreeRect" in JS, "приложение не вписывает модель в свободную область"
    # вписывание обязано учитывать оба угла обзора
    assert "hFov" in FIT_JS and "vFov" in FIT_JS


def test_toast_does_not_cover_open_panel():
    """Тост «Выберите облегчение» ложился на панель и перечёркивал 40 %."""
    i = JS.index("function showToast")
    body = JS[i:i + 700]
    assert "popover.show" in body, "тост не учитывает открытую панель"


def test_popover_lifted_above_dock():
    """Попап «Облегчение» накрывал кнопки нижнего дока."""
    i = JS.index("function positionPopoverNearElement")
    body = JS[i:i + 1200]
    assert "bottom-center" in body, "панель снова может лечь на док"


def test_accuracy_pill_has_background():
    """Бейдж точности висел без подложки и перечёркивал заголовок окна."""
    i = APP_CSS.index(".accuracy-pill {")
    body = APP_CSS[i:i + 500]
    assert "background" in body, "у бейджа точности снова нет подложки"
    assert "opacity: 0.85" not in body, "бейдж снова полупрозрачный и нечитаемый"


def test_camera_fits_into_free_area():
    """Деталь уходила под панель справа и под док снизу.

    На 15-compare-panel правый край модели был за панелью «До/После», а низ —
    за нижним доком. Камера должна вписывать модель в свободную область.
    """
    assert "function occupiedInsets" in JS, "нет расчёта занятой интерфейсом области"
    body = JS[JS.index("function occupiedInsets"):JS.index("function frameCompareView")]
    assert "freeRect" in body, "вписывание не учитывает занятую область"
    assert "bottom-center" in body, "док не учитывается"
    assert "shiftIntoFree" in FIT_JS, "нет сдвига кадра в свободную область"


def test_titlebar_not_lying_about_empty_canvas():
    """Стартовая деталь видна, а заголовок писал «Полотно пусто»."""
    i = JS.index("function syncTitlebar")
    body = JS[i:i + 700]
    assert "Полотно пусто" not in body, "заголовок снова врёт про пустое полотно"
    assert "Демо-деталь" in body, "нет честного описания стартовой детали"


def test_startup_bracket_is_framed():
    """Стартовая деталь уходила за нижнюю границу окна."""
    assert "fitCameraToObject(bracket" in JS, "стартовая деталь не вписывается в кадр"


def test_accuracy_pill_counted_as_occupied():
    """Деталь заходила под бейдж точности сверху."""
    body = JS[JS.index("function occupiedInsets"):JS.index("function fitCameraToObject")]
    assert "accuracy-pill" in body, "бейдж точности не учитывается при вписывании"
