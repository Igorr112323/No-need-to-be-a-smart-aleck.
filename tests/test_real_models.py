"""Проверки на реальные модели: пары «до/после», механические детали, лицензии.

Тесты статические + на самих файлах, без сети: всё уже скачано в web/models.
"""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODELS = ROOT / "web" / "models"
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
SOURCES = (MODELS / "SOURCES.md").read_text(encoding="utf-8")


def _stl_triangles(path: pathlib.Path) -> int:
    """Считаем треугольники в бинарном STL (или ASCII), не подключая trimesh."""
    data = path.read_bytes()
    if data[:5] == b"solid" and b"facet" in data[:2000]:
        return data.count(b"facet normal")
    return int.from_bytes(data[80:84], "little")


# ——— пары «до/после» реально лежат и различаются ———
def test_before_after_pairs_exist():
    pairs = sorted((MODELS / "before-after").glob("task*-baseline.stl"))
    assert len(pairs) >= 5, f"мало пар «до/после»: {len(pairs)}"
    for before in pairs:
        after = before.with_name(before.name.replace("-baseline", "-optimized"))
        assert after.exists(), f"нет пары «после» для {before.name}"
        # «после» не может быть побайтово равен «до» — иначе это не оптимизация
        assert before.read_bytes() != after.read_bytes(), f"{before.name}: «после» совпадает с «до»"
        # и «после» — валидный непустой STL
        assert _stl_triangles(after) > 0, f"{after.name}: пустая геометрия"


def test_before_after_shows_real_reduction():
    """В COMPARE_SETS заявлены объёмы; проверяем, что заявленное облегчение положительное."""
    sets = re.findall(
        r"beforeVol:\s*(\d+),\s*afterVol:\s*(\d+)", APP
    )
    assert len(sets) >= 5, f"в COMPARE_SETS мало пар: {len(sets)}"
    for before, after in sets:
        b, a = int(before), int(after)
        assert a < b, f"«после» не легче «до»: {b} -> {a}"
        saved = (1 - a / b) * 100
        assert 1 < saved < 60, f"подозрительное облегчение {saved:.1f}%"


def test_compare_sets_match_files_on_disk():
    paths = re.findall(r"(?:before|after):\s*'([^']+\.stl)'", APP)
    assert paths, "не найдены пути в COMPARE_SETS"
    for rel in paths:
        assert (MODELS / rel).exists(), f"в COMPARE_SETS путь без файла: {rel}"


# ——— механические детали ———
def test_mechanisms_present_and_wired():
    files = sorted(p.name for p in (MODELS / "mechanisms").glob("*.stl"))
    assert len(files) >= 5, f"мало реальных деталей: {files}"
    for name in files:
        rel = "mechanisms/" + name
        assert rel in APP, f"{rel} нет в PARTS"
        assert f'data-part="{rel}"' in HTML, f"{rel} нет в списке деталей в интерфейсе"
        assert _stl_triangles(MODELS / rel) > 100, f"{rel}: подозрительно мало треугольников"


# ——— лицензии и происхождение зафиксированы ———
def test_sources_documented():
    assert SOURCES, "нет SOURCES.md"
    # у каждой категории должен быть источник и лицензия
    for needle in ("EngiWorld", "MIT", "Original-Prusa-i3", "GPL-2.0",
                   "NASA-3D-Resources", "public domain"):
        assert needle in SOURCES, f"в SOURCES.md не указано: {needle}"
    # каждая деталь из mechanisms должна упоминаться в SOURCES
    for f in (MODELS / "mechanisms").glob("*.stl"):
        assert f.name in SOURCES, f"{f.name} не описан в SOURCES.md"


def test_no_noncommercial_license_sneaked_in():
    """CC BY-NC / ND брать нельзя — они несовместимы с распространением приложения."""
    lowered = SOURCES.lower()
    for banned in ("by-nc", "by-nd", "noncommercial"):
        # допускается только как явное предупреждение «не брать»
        for line in lowered.splitlines():
            if banned in line:
                assert any(w in line for w in ("не ", "нельзя", "запрещ", "риск", "несовмест")), (
                    f"похоже, в корпус попала лицензия {banned}: {line.strip()[:80]}"
                )


# ——— «до/после» в интерфейсе ———
def test_compare_ui_present():
    assert 'id="btnCompare"' in HTML, "нет кнопки «До/После»"
    assert 'id="popCompare"' in HTML, "нет панели «До/После»"
    assert "function setupCompareUI" in APP
    assert "function renderCompare" in APP
    # честная маркировка: пользователь должен видеть, что это чужие пары
    assert "не наш расчёт" in APP, "нет пометки, что пары не посчитаны OpenLight"


def test_featured_parts_are_marked_as_external():
    """Готовые детали грузятся локально, но происхождение подписано в интерфейсе."""
    assert "SOURCES.md" in HTML, "в интерфейсе нет отсылки к происхождению файлов"
