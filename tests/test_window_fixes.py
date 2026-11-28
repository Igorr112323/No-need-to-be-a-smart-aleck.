"""Доводка до идеала: баги, найденные владельцем на живом exe.

Каждый тест — конкретная жалоба со скриншота.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
MAIN = (ROOT / "main.py").read_text(encoding="utf-8")


# ——— «не могу двигать окно, нажимаю развернуть — оно разворачивается» ———
def test_window_starts_not_maximized():
    """Развёрнутое окно нельзя тащить за заголовок — это поведение Windows."""
    # проверяем именно КОД, а не упоминание в комментарии
    code = "\n".join(l for l in MAIN.splitlines() if not l.strip().startswith("#"))
    assert re.search(r"^\s*maximized=False,", code, re.M), "окно снова стартует развёрнутым"
    assert not re.search(r"^\s*maximized=True,", code, re.M), "maximized=True вернулся"


def test_drag_restores_before_gesture():
    """Если окно всё же развёрнуто, перетаскивание обязано сначала восстановить."""
    start = MAIN.index("def start_window_drag")
    seg = MAIN[start:MAIN.index("def move_window", start)]
    assert "IsZoomed" in seg, "не проверяется, развёрнуто ли окно"
    # берём только исполняемые строки: в docstring тоже встречаются имена
    body = "\n".join(l for l in seg.splitlines()
                     if not l.strip().startswith("#") and '"""' not in l)
    assert "SW_RESTORE" in body, "нет восстановления перед перетаскиванием"
    call = body.index("ShowWindow(hwnd, SW_RESTORE)")
    send = body.index("SendMessageW(hwnd, WM_NCLBUTTONDOWN")
    assert call < send, "восстановление должно идти ДО начала жеста"


def test_drag_has_manual_fallback():
    """Основной Win32-путь может не сработать — нужен резервный."""
    assert "def move_window" in MAIN, "нет резервного перемещения окна"
    assert "def get_window_position" in MAIN, "нет чтения позиции окна"
    seg = APP[APP.index("function beginWindowDrag"):]
    seg = seg[:seg.index("// изменение размера")]
    assert "goManual" in seg, "JS не переключается на резервный путь"
    assert "move_window" in seg, "резервный путь не двигает окно"


# ——— «вкладки перекрываются, могу открыть только одну» ———
def test_only_one_popover_at_a_time():
    """На скриншоте висели две панели сразу и перекрывали друг друга."""
    fn = APP[APP.index("function showPopover"):APP.index("function positionPopoverAt")]
    assert "hideAllPopovers(el)" in fn, "showPopover не закрывает остальные панели"
    # список панелей должен быть общим, а не перечисленным руками
    all_fn = APP[APP.index("const ALL_POPOVERS"):APP.index("function showPopover")]
    assert "querySelectorAll('.popover')" in all_fn, \
        "список панелей снова переписан руками — новые панели в него не попадут"


def test_new_popovers_registered():
    """Все панели, добавленные позже, должны закрываться вместе с остальными."""
    for pid in ("popParts", "popCompare", "popAccuracy"):
        idx = HTML.index(f'id="{pid}"')
        tag = HTML[HTML.rindex("<div", 0, idx):idx + 120]
        assert "popover" in tag, f"{pid} не имеет класса popover — общий механизм её не закроет"


# ——— «нет визуала что мы убрали, нет кнопки до и после» ———
def test_compare_reveals_before_and_after():
    seg = APP[APP.index("function renderCompare"):APP.index("function setupCompareUI")]
    # рабочие модели прячутся, чтобы пара не накладывалась на деталь
    assert "setWorkspaceVisible(false)" in seg, "рабочая деталь не скрывается"
    # и возвращаются при выходе
    assert "setWorkspaceVisible(true)" in APP, "рабочая деталь не возвращается"
    # режим показан явно
    assert "data-mode" in HTML, "у кнопок режима нет data-mode"
    assert "classList.toggle('active'" in APP, "активный режим не подсвечивается"


def test_compare_returns_workspace_on_exit():
    """Иначе после просмотра пары остаётся пустая сцена."""
    assert "function exitCompare" in APP
    assert "exitCompare()" in APP[APP.index("function setupCompareUI"):], \
        "выход из сравнения нигде не вызывается"


def test_compare_uses_shared_scale():
    """«До» и «после» должны масштабироваться одинаково, иначе разница врёт."""
    seg = APP[APP.index("function renderCompare"):APP.index("function setupCompareUI")]
    assert "applyScaleTo" in seg, "нет общей функции масштабирования"


def test_compare_adds_group_only_after_load():
    """Раньше группа попадала в сцену до загрузки геометрии."""
    seg = APP[APP.index("function renderCompare"):APP.index("function setupCompareUI")]
    finish = seg[seg.index("const finish ="):seg.index("const finish =") + 400]
    assert "scene.add(group)" in finish, "группа добавляется не в finish"


# ——— «нижнюю панель перекрывает» ———
def test_dock_accounts_for_taskbar_overlap():
    """Окно может заходить под панель задач — считаем перекрытие честно."""
    assert "--dock-bottom" in APP, "нет расчёта отступа для нижних панелей"
    assert "--dock-bottom" in CSS, "CSS не использует отступ"
    seg = APP[APP.index("const overlap"):APP.index("const overlap") + 300]
    assert "winBottomCss" in seg and "workBottomCss" in seg


def test_all_bottom_panels_use_dock_offset():
    """Все три нижних панели — не только центральная."""
    for cls in (".bottom-center", ".bottom-right", ".bottom-left"):
        block = CSS[CSS.index(cls + " {"):CSS.index(cls + " {") + 400]
        assert "var(--dock-bottom" in block, f"{cls} не учитывает отступ"


# ——— поповер не должен уезжать за экран ———
def test_parts_popover_has_max_width():
    assert "parts-popover" in CSS
    block = CSS[CSS.index(".popover.parts-popover"):CSS.index(".popover.parts-popover") + 200]
    assert "max-width" in block, "панель может уехать за край экрана"
