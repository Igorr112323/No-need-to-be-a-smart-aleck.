"""Регрессионные тесты на 6 замечаний владельца (раунд 3).

Каждый тест падает, если соответствующее исправление откатили.
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
MAIN = (ROOT / "main.py").read_text(encoding="utf-8")
QA = (ROOT / ".github" / "workflows" / "qa.yml").read_text(encoding="utf-8")


# ——— 1. Тень убрана полностью ———
def test_no_shadows_at_all():
    assert re.search(r"shadowMap\.enabled\s*=\s*false", APP), "тени снова включены"
    assert not re.search(r"castShadow\s*=\s*true", APP), "меш снова кастует тень"
    assert "new THREE.ShadowMaterial" not in APP, "вернулась плоскость-тень"
    assert "freezeShadows" in APP, "вызовы freezeShadows сломают совместимость"


# ——— 2. Кнопки окна в стиле Windows, не macOS ———
def test_window_buttons_are_windows_style():
    block = CSS[CSS.index(".traffic"):CSS.index(".traffic") + 2000]
    # кружки macOS = border-radius 50%; у Windows — прямоугольники
    assert "border-radius: 50%" not in block, "вернулись круглые кнопки macOS"
    assert "46px" in block and "32px" in block, "нет размеров кнопок Windows (46x32)"
    # красная подсветка закрытия
    assert "E81123" in block, "нет красной подсветки закрытия (#E81123)"
    # значки рисуются градиентами, без svg-картинок
    assert "linear-gradient" in block, "значки кнопок должны рисоваться CSS"


# ——— 3. Силы видно: подпись с величиной ———
def test_force_markers_have_value_labels():
    assert "makeForceLabel" in APP, "нет подписи к силе"
    assert "updateForceLabel" in APP, "нельзя обновить величину силы"
    # подпись создаётся как спрайт с текстурой из canvas
    assert "CanvasTexture" in APP and "SpriteMaterial" in APP
    # размер стрелки увеличен (было 14)
    m = re.search(r"const len = (\d+);\s*// было 14", APP)
    assert m and int(m.group(1)) > 14, "стрелка силы снова тонкая и короткая"


# ——— 4. Нижняя панель видна в максимизации ———
def test_window_metrics_wired_to_css():
    # Python отдаёт рабочую область
    assert "SPI_GETWORKAREA" in MAIN or "0x0030" in MAIN, "нет запроса рабочей области Windows"
    assert "def get_window_metrics" in MAIN, "нет API get_window_metrics"
    # окно стартует развёрнутым
    assert "maximized=True" in MAIN, "окно снова открывается неразвёрнутым"
    # JS прокидывает её в CSS-переменную
    assert "--work-h" in APP, "рабочая область не доходит до CSS"
    assert "get_window_metrics" in APP, "JS не спрашивает метрики окна"
    assert "--work-h" in CSS, "CSS не использует высоту рабочей области"


# ——— 5. Оптимизация объяснима и реально доходит до конца ———
def test_optimization_budget_fits_in_timeout():
    """Главная причина «ничего не происходило»: разрешение не влезало в таймаут.

    С тех пор разрешение перестало быть константой — оно выбирается по размеру
    детали (A2). Проверяем обе вещи: что ни один вариант не выходит за таймаут
    и что константа 64³ больше не вернулась.
    """
    t = re.search(r"timeout:\s*(\d+),", APP)
    assert t, "не найден timeout"
    timeout = int(t.group(1))

    # все возможные разрешения из pickResolution
    body = APP[APP.index("function pickResolution"):]
    body = body[:body.index("\n}\n") + 3]
    res_values = [int(x) for x in re.findall(r"return\s+(\d+);", body)]
    assert res_values, "pickResolution не возвращает разрешений"
    for res in res_values:
        # Замерено на реальном ядре: 16³=4.6c, 24³=20.5c, 32³=47.8c, 64³ — за минуту
        assert res <= 32, f"разрешение {res}³ не успевает за таймаут"
    assert max(res_values) * 2 <= timeout, (
        f"таймаут {timeout} c мал для худшего разрешения {max(res_values)}³"
    )
    assert "resolution: 64" not in APP, "вернулась константа 64³"


def test_stress_legend_shows_real_values():
    for el in ("legendMin", "legendMid", "legendMax"):
        assert el in HTML, f"в легенде нет {el}"
        assert el in APP, f"легенда {el} не заполняется из результата"
    # старые захардкоженные 120/240 больше не должны быть подписями легенды
    assert "legendMax\">240" not in HTML, "легенда снова с придуманными числами"


# ——— 6. Реальные детали, от простых к сложным ———
def test_real_parts_are_shipped():
    models = ROOT / "web" / "models"
    # только файлы моделей в корне (подпапки — отдельные наборы, у них свои тесты)
    parts = sorted(p.name for p in models.iterdir() if p.is_file() and p.suffix in (".stl", ".obj"))
    assert len(parts) >= 4, f"мало деталей: {parts}"
    assert any(p.endswith(".stl") for p in parts), "нет ни одной STL"
    assert any(p.endswith(".obj") for p in parts), "нет ни одной OBJ (проверка конвертации)"
    # каждая деталь непустая и валидный формат
    for name in parts:
        f = models / name
        assert f.stat().st_size > 5000, f"{name} подозрительно мал"
        head = f.read_bytes()[:80]
        if name.endswith(".obj"):
            assert b"v " in head or b"# " in head, f"{name} не похож на OBJ"
    # в коде все детали перечислены и загружаются локально
    for name in parts:
        assert name in APP, f"деталь {name} не подключена в PARTS"


def test_parts_load_without_network():
    """Детали читаются локально: ни одного внешнего адреса в fetch."""
    assert "fetch('models/' + file)" in APP, "детали должны читаться из web/models"
    assert not re.search(r"fetch\(\s*['\"]https?://", APP), "fetch ходит в интернет"
    assert not re.search(r"https?://", APP.replace("www.w3.org", "")), "в app.js появился внешний URL"
    # и гейт в CI это же проверяет
    assert "fetch" in QA, "гейт сети пропал из qa.yml"


def test_obj_is_converted_to_non_indexed():
    """OBJLoader отдаёт индексированный меш — расчёт ждёт неиндексированный."""
    assert "function geometryFromOBJ" in APP, "нет конвертации OBJ"
    fn = APP[APP.index("function geometryFromOBJ"):]
    fn = fn[:fn.index("\n}\n") + 3]
    assert "toNonIndexed" in fn, "OBJ не приводится к неиндексированной геометрии"


# ——— DPI: реальные пиксели Windows != CSS-пиксели ———
def test_dpi_scale_does_not_break_dock():
    """На масштабе 150/200 % SystemParametersInfoW отдаёт реальные пиксели.

    Если их не перевести в CSS-пиксели, --work-h окажется больше экрана и
    нижняя панель уедет за край. Именно это и надо было не допустить.
    """
    assert "dpiScale" in MAIN, "main.py не отдаёт коэффициент DPI"
    assert "GetDpiForWindow" in MAIN, "DPI не читается у окна"
    assert "dpiScale" in APP, "JS не использует коэффициент DPI"
    # JS обязан делить реальные пиксели на масштаб
    assert re.search(r"workArea\.height\s*/\s*scale", APP), "нет перевода в CSS-пиксели"
    # и обязан откатываться, если метрик нет (не Windows / нули)
    assert "supported" in MAIN, "main.py не сообщает, что метрики не поддерживаются"
    assert "supported === false" in APP, "JS не проверяет supported"


def test_work_area_has_sane_guard():
    """Нулевая или крошечная рабочая область не должна ломать раскладку."""
    assert re.search(r"cssH\s*>\s*100", APP), "нет проверки на нелепую высоту"
    assert re.search(r"cssW\s*>\s*100", APP), "нет проверки на нелепую ширину"
