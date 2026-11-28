"""Проверки фич раунда 5 — делались по возрастанию сложности, стиль Apple.

Каждый тест падает, если фичу откатили или сделали «на глазок».
"""
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
MAIN = (ROOT / "main.py").read_text(encoding="utf-8")
SOLVER = (ROOT / "solver.py").read_text(encoding="utf-8")
QA = (ROOT / ".github" / "workflows" / "qa.yml").read_text(encoding="utf-8")


# ——— шаг 1: чистая версия ———
def test_version_is_clean_not_git_describe():
    """В окне не должно быть '1.0.0-8-g167d1f7' — это выглядит как ошибка."""
    src = (ROOT / "build" / "make_version.py").read_text(encoding="utf-8")
    assert "_clean" in src, "нет очистки git describe"
    # функция обязана отрезать суффикс -N-gSHA
    assert re.search(r"-\\\\d\+-g|\\d\+-g\[0-9a-f\]", src), "не отрезается суффикс -8-gabc1234"
    # и версия отделена от номера сборки
    assert "BUILD_NUMBER" in src, "нет отдельного номера сборки"
    assert "def version_display" in MAIN, "нет человекочитаемого вида версии"


def test_version_display_has_build():
    assert "version_display()" in MAIN
    seg = MAIN[MAIN.index("def version_display"):MAIN.index("def version_display") + 300]
    assert "BUILD_NUMBER" in seg


# ——— шаг 2: честный баннер точности ———
def test_accuracy_banner_present():
    assert 'id="accuracyPill"' in HTML, "нет баннера точности"
    assert 'id="popAccuracy"' in HTML, "нет подробностей точности"
    assert "setupAccuracyUI" in APP, "баннер не подключён"
    # числа должны быть настоящими из docs/VERIFICATION.md, а не «~»
    assert "±2,5 %" in HTML or "2,5 %" in HTML
    for val in ("1,8 %", "2,5 %", "6,6 %", "4,2 %"):
        assert val in HTML, f"в баннере нет измеренного значения {val}"


def test_accuracy_values_match_verification_doc():
    """Числа в интерфейсе обязаны совпадать с документами замеров."""
    doc = (ROOT / "docs" / "VERIFICATION.md").read_text(encoding="utf-8")
    for needle in ("1.8%", "2.5%", "6.6%", "4.2%"):
        assert needle in doc, f"в VERIFICATION.md нет {needle} — а в интерфейсе оно показано"


def test_no_tilde_in_ui_numbers():
    """Правило проекта: никаких «примерно» вместо измеренных чисел."""
    pill = HTML[HTML.index('id="accuracyPill"'):HTML.index('id="accuracyPill"') + 500]
    assert "~" not in pill.replace("≈", ""), "в баннере появилось '~' вместо измеренного числа"


# ——— шаг 3: авто-разрешение ———
def test_auto_resolution_by_size():
    assert "function pickResolution" in APP, "нет выбора разрешения"
    assert "function modelDiagonalMm" in APP, "не считается размер детали"
    body = APP[APP.index("function pickResolution"):]
    body = body[:body.index("\n}\n") + 3]
    vals = [int(x) for x in re.findall(r"return\s+(\d+);", body)]
    assert vals == sorted(vals), "разрешение не растёт с размером"
    assert len(set(vals)) >= 2, "разрешение всё ещё константа"
    # константа 24 убрана
    assert not re.search(r"resolution:\s*\d+,", APP), "разрешение снова захардкожено"


def test_resolution_estimate_is_honest():
    """Пользователь видит время ДО запуска, и предупреждение про быстрый режим."""
    assert "describeResolutionEstimate" in APP
    seg = APP[APP.index("function describeResolutionEstimate"):APP.index("function describeResolutionEstimate") + 900]
    assert "оценочный" in seg, "нет честной пометки про 16³"
    assert "res === 16" in seg


# ——— шаг 4: «не печатай это» ———
def test_wall_thickness_measured_not_guessed():
    """Толщину нельзя выводить из габарита — замерено, что габарит её не предсказывает."""
    assert "def measure_wall_thickness" in SOLVER, "нет измерения толщины"
    start = SOLVER.index("def measure_wall_thickness")
    rest = SOLVER[start + 10:]
    end = rest.index("\ndef ") + start + 10   # до следующей функции
    fn = SOLVER[start:end]
    assert "intersects_location" in fn, "толщина не меряется лучом"
    assert "face_normals" in fn, "луч идёт не по нормали"
    # в результате расчёта должны быть измеренные значения
    assert '"wall_min_mm"' in SOLVER and '"wall_median_mm"' in SOLVER


def test_printability_uses_measured_value():
    seg = APP[APP.index("function estimateMinWallMm"):APP.index("function estimateMinWallMm") + 700]
    assert "result.wall_min_mm" in seg, "JS не использует измеренную толщину"
    # старая выдуманная формула не должна вернуться
    assert "Math.cbrt" not in seg, "вернулась оценка толщины из объёма"


def test_printability_threshold_is_sane():
    assert "MIN_PRINTABLE_WALL_MM" in APP
    m = re.search(r"MIN_PRINTABLE_WALL_MM\s*=\s*([\d.]+)", APP)
    assert m, "нет порога печатаемости"
    val = float(m.group(1))
    # 2 периметра соплом 0.4 мм = 0.8 мм; порог должен быть в разумных пределах
    assert 0.8 <= val <= 2.0, f"порог {val} мм не соответствует двум периметрам"


# ——— шаг 5: дельта ———
def test_delta_metrics_prominent():
    assert 'class="delta-line"' in HTML, "дельта не выделена"
    assert 'id="weightBefore"' in HTML and 'id="weightAfter"' in HTML
    assert "сэкономлено" in APP, "не показывается экономия в граммах"
    # крупный шрифт именно у «после»
    block = CSS[CSS.index(".delta-after"):CSS.index(".delta-after") + 200]
    size = int(re.search(r"font-size:\s*(\d+)px", block).group(1))
    before = CSS[CSS.index(".delta-before"):CSS.index(".delta-before") + 200]
    bsize = int(re.search(r"font-size:\s*(\d+)px", before).group(1))
    assert size > bsize, "«после» не крупнее «до»"


# ——— шаг 6: network audit ———
def test_network_audit_in_ci():
    assert "Network audit report" in QA, "нет шага аудита сети"
    assert "network-audit" in QA, "отчёт не выгружается артефактом"
    assert "NETWORK_AUDIT.md" in QA
    # жёсткий гейт на внешний адрес остался
    assert "https" in QA, "гейт на внешний адрес пропал из аудита"


def test_app_still_offline():
    """Аудит бессмысленен, если приложение всё-таки ходит в сеть."""
    assert not re.search(r"fetch\(\s*['\"]https?://", APP)
    assert not re.search(r"https?://", APP.replace("www.w3.org", ""))


# ——— стиль: минимализм, без визуального мусора ———
def test_apple_style_minimal():
    """Баннер — без рамки и тени, только воздух и приглушённый текст."""
    block = CSS[CSS.index(".accuracy-pill {"):CSS.index(".accuracy-pill {") + 700]
    assert "border: 0" in block, "у баннера появилась рамка"
    assert "box-shadow" not in block, "у баннера появилась тень"
    assert "background: transparent" in block, "у баннера появился фон"
