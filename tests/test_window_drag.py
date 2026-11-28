"""Перетаскивание окна и поведение frameless-окна как обычного окна Windows.

Здесь была реальная поломка: pywebview 6.x при easy_drag=True вешает drag на всё
окно, поэтому окно ехало от нажатия на полотно модели и вращать деталь было
нельзя. Плюс easy_drag=True обнуляет DRAG_REGION_DIRECT_TARGET_ONLY, из-за чего
фильтр по селектору не работал.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
MAIN = (ROOT / "main.py").read_text(encoding="utf-8")


# ——— корень поломки: easy_drag вместе с фильтром селектора несовместим ———
def test_easy_drag_disabled():
    assert "easy_drag=False" in MAIN, (
        "easy_drag снова True: в pywebview 6.x окно начнёт ехать от любой точки, "
        "и модель нельзя будет вращать"
    )
    assert not re.search(r"easy_drag\s*=\s*True", MAIN), "easy_drag=True вернулся"


def test_drag_region_selector_kept():
    assert "DRAG_REGION_SELECTOR" in MAIN
    assert "DRAG_REGION_DIRECT_TARGET_ONLY" in MAIN
    assert re.search(r"DRAG_REGION_DIRECT_TARGET_ONLY'\]\s*=\s*True", MAIN), \
        "фильтр по селектору выключен"


# ——— дизайн-правка: из CSS убран призрачный app-region ———
def test_no_fake_app_region_drag():
    """-webkit-app-region в WebView2 не работает — он только путал."""
    tb = CSS[CSS.index(".titlebar{"):CSS.index(".titlebar{") + 900]
    assert "app-region: drag" not in tb, "вернулся app-region: drag в тайтлбар"


# ——— зона перетаскивания обязана существовать в разметке ———
def test_titlebar_is_drag_region():
    assert "pywebview-drag-region" in HTML, "нет класса drag-зоны"
    m = re.search(r'<div class="titlebar pywebview-drag-region"', HTML)
    assert m, "класс pywebview-drag-region не на тайтлбаре"
    # и селектор в JS должен совпадать с тем, что в main.py
    assert "'.pywebview-drag-region'" in APP, "JS не знает про drag-зону"
    assert "'.pywebview-drag-region'" in MAIN, "main.py и JS разошлись по селектору"


# ——— настоящее перетаскивание через Win32 ———
def test_window_drag_uses_win32_caption():
    assert "def start_window_drag" in MAIN
    fn = MAIN[MAIN.index("def start_window_drag"):]
    fn = fn[:fn.index("def resize_window")]
    # WM_NCLBUTTONDOWN = 0x00A1, HTCAPTION = 2 — штатный путь Windows
    assert "0x00A1" in fn, "нет WM_NCLBUTTONDOWN"
    assert "HTCAPTION" in fn, "нет HTCAPTION"
    # без ReleaseCapture жест не начнётся
    assert "ReleaseCapture" in fn, "нет ReleaseCapture"
    # и это не должно ломаться не на Windows
    assert "not windows" in fn or "os.name != 'nt'" in fn, "нет защиты для не-Windows"


def test_drag_called_on_mousedown_in_titlebar():
    assert "start_window_drag" in APP, "JS не вызывает перетаскивание"
    # вызывается по левой кнопке и только в drag-зоне
    assert re.search(r"e\.button === 0.*closest\(DRAG_SELECTOR\)", APP, re.S), \
        "перетаскивание не ограничено левой кнопкой и drag-зоной"


def test_drag_does_not_capture_controls():
    """Кнопки окна не должны запускать перетаскивание."""
    assert "CTRL_SELECTOR" in APP
    # в условии drag есть проверка «не кнопка»
    seg = APP[APP.index("const DRAG_SELECTOR"):APP.index("const DRAG_SELECTOR") + 1800]
    assert "!t.closest(CTRL_SELECTOR)" in seg, "кнопки не исключены из drag"


# ——— двойной клик по заголовку разворачивает окно ———
def test_double_click_maximizes():
    assert "'dblclick'" in APP, "нет обработчика двойного клика"
    seg = APP[APP.index("'dblclick'"):APP.index("'dblclick'") + 600]
    assert "maximize_window" in seg, "двойной клик не разворачивает окно"


# ——— изменение размера за края ———
def test_resize_zones_exist():
    for edge in ("top", "bottom", "left", "right", "topleft", "topright", "bottomleft", "bottomright"):
        assert f'data-edge="{edge}"' in HTML, f"нет зоны изменения размера: {edge}"
        assert f"'{edge}'" in MAIN or f'"{edge}"' in MAIN, f"main.py не знает край {edge}"
    assert "def resize_window" in MAIN
    assert "0x00A1" in MAIN[MAIN.index("def resize_window"):MAIN.index("def resize_window") + 1200]


def test_controls_above_resize_zones():
    """Верхняя полоса resize не должна перекрывать кнопки окна."""
    zones = int(re.search(r"\.resize-zone\s*\{[^}]*z-index:\s*(\d+)", CSS).group(1))
    traffic = int(re.search(r"\.traffic-right\s*\{\s*z-index:\s*(\d+)", CSS).group(1))
    assert traffic > zones, (
        f"кнопки окна (z-index {traffic}) под зонами resize ({zones}) — клики не дойдут"
    )
