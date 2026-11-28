"""
Регресс-тесты на конкретные найденные дефекты производительности и кнопок окна.

Каждый тест привязан к замеру/наблюдению из REVIEW_PERFORMANCE.md и падает, если
исправление откатят. Тесты статические (читают исходники) — им не нужен браузер,
GPU или Windows, поэтому они работают в CI.

Соответствие «дефект → тест»:
  · безусловный рендер 60 fps   → test_render_loop_is_on_demand
  · тень 2048x2048 каждый кадр  → test_shadow_map_frozen_and_smaller
  · размеры от окна, не canvas  → test_resize_uses_canvas_size
  · drag перехватывает кнопки   → test_window_buttons_protected_from_drag
  · синхронный лог до действия  → test_window_action_not_delayed_by_logging
  · console.* → запись файла    → test_console_logging_not_global
  · неминифицированный three    → test_three_uses_minified_build
  · exe собирался не из своего  → test_build_clones_exact_sha
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
INDEX = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
MAIN = (ROOT / "main.py").read_text(encoding="utf-8")
BUILD = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")


# ——— 1. рендер по требованию ———
def test_render_loop_is_on_demand():
    """Кадр рисуется только при изменении; нет безусловного requestAnimationFrame."""
    assert "_needsRender" in APP, "нет флага _needsRender — вернулся безусловный рендер"
    # в решении «рисовать ли» должны участвовать условия
    m = re.search(r"const want = ([^;]+);", APP)
    assert m, "не найдено решение «рисовать ли кадр»"
    cond = m.group(1)
    for token in ("_needsRender", "_interacting", "camMoved", "animating"):
        assert token in cond, f"условие рендера не учитывает {token}"

    # безусловная переподписка в начале кадра — это ровно тот дефект, что был
    assert "requestAnimationFrame(animate)" not in APP, (
        "вернулся безусловный requestAnimationFrame(animate) — цикл снова крутится всегда"
    )


def test_render_stops_when_window_hidden():
    """В фоне/свёрнутым не рисуем."""
    assert "document.hidden" in APP, "нет проверки document.hidden"
    assert "visibilitychange" in APP, "нет обработчика visibilitychange"
    assert "cancelAnimationFrame" in APP, "нет отмены цикла при уходе в фон"


# ——— 2. тень ———
def test_shadows_completely_off():
    """Тени убраны полностью (по требованию): конвейер выключен, нет кастеров и нет пола-тени."""
    assert "shadowMap.enabled = false" in APP, "тени снова включены"
    # ни один меш не должен кастовать/принимать тень
    assert "castShadow = true" not in APP, "вернулся castShadow = true"
    assert "receiveShadow = true" not in APP, "вернулся receiveShadow = true"
    # плоскость пола была ShadowMaterial — без теней это пустой проход рендера
    # (проверяем именно КОД, а не упоминание в комментарии)
    assert "new THREE.ShadowMaterial" not in APP, "вернулась плоскость-тень (ShadowMaterial)"
    assert "PlaneGeometry(400, 400)" not in APP, "вернулась плоскость пола"
    # и размер карты теней не должен вернуться
    assert "mapSize.set(2048" not in APP, "вернулся размер карты теней 2048²"


# ——— 3. размеры canvas ———
def test_resize_uses_canvas_size():
    """Буфер должен брать размер у canvas, а не у окна (иначе сцена сплющена)."""
    m = re.search(r"function onResize\(\)\s*\{(.*?)\n\}", APP, re.S)
    assert m, "не найдена onResize"
    body = m.group(1)
    assert "canvas.clientWidth" in body, "onResize не использует canvas.clientWidth"
    assert "canvas.clientHeight" in body, "onResize не использует canvas.clientHeight"
    assert "window.innerWidth" not in body.split("canvas.clientWidth")[0], (
        "onResize снова берёт ширину окна вместо canvas"
    )


# ——— 4. кнопки окна ———
def test_window_buttons_protected_from_drag():
    """mousedown по кнопкам окна не должен доходить до drag-обработчика pywebview."""
    assert "CTRL_SELECTOR" in APP or "win-dot" in APP, "нет защиты кнопок от перетаскивания"
    # перехват обязан быть в capture-фазе, иначе pywebview успеет раньше
    m = re.search(r"addEventListener\(\s*'mousedown'.*?\},\s*true\s*\)", APP, re.S)
    assert m, "нет mousedown-перехвата в capture-фазе (третий аргумент true)"
    assert "stopPropagation" in m.group(0), (
        "перехват не останавливает всплытие — drag-обработчик pywebview всё равно сработает"
    )
    # и на стороне Python: drag только по своему селектору
    assert "DRAG_REGION_DIRECT_TARGET_ONLY" in MAIN, (
        "main.py не выставляет DRAG_REGION_DIRECT_TARGET_ONLY — drag снова начинается "
        "от любого элемента, включая светофор"
    )
    assert "DRAG_REGION_SELECTOR" in MAIN


def test_window_action_not_delayed_by_logging():
    """Диагностика не должна стоять ПЕРЕД действием кнопки."""
    m = re.search(r"function callApi\(name\)\s*\{(.*?)\n\}", APP, re.S)
    assert m, "не найдена callApi"
    body = m.group(1)
    assert "window.pywebview.api[name]()" in body, "callApi не вызывает api-метод"
    # исходный дефект: нетерпеливый лог «clicked» ПЕРЕД действием
    assert "clicked" not in body, (
        "вернулся лог перед действием (старый дефект: клик сначала писал в файл, потом действовал)"
    )
    # оставшееся логирование должно быть отложенным
    assert "setTimeout(" in body, "логирование не отложено — оно снова задержит действие"
    call_pos = body.find("window.pywebview.api[name]()")
    defer_pos = body.find("setTimeout(")
    assert defer_pos > call_pos or "Promise.resolve" in body, (
        "лог ставится раньше вызова действия"
    )


# ——— 5. логирование ———
def test_console_logging_not_global():
    """console.log/info не должны уходить в файл на каждое сообщение."""
    block = re.search(r"перехват console\.\*.*?\}\);", INDEX, re.S)
    assert block, "не найден блок перехвата console"
    text = block.group(0)
    assert "'log'" not in text or "не трогаем" in text, (
        "перехват console.log вернулся — каждое сообщение снова пишется в файл через мост"
    )
    assert "_DIAG_ON" in INDEX, "нет условия «только в diag»"


# ——— 6. минифицированная three ———
def test_three_uses_minified_build():
    """Загружается min-сборка, а не 1.27 МБ исходника."""
    m = re.search(r'"three"\s*:\s*"([^"]+)"', INDEX)
    assert m, "не найден importmap для three"
    target = m.group(1)
    assert target.endswith(".min.js"), f"грузится неминифицированная сборка: {target}"
    assert (ROOT / "web" / target.lstrip("./")).exists(), f"файла {target} нет"


# ——— 7. сборка из нужного SHA ———
def test_build_clones_exact_sha():
    """B-01: сборка обязана брать ровно собираемый коммит и печатать SHA."""
    assert "github.sha" in BUILD, "build.yml не использует github.sha — соберёт default branch"
    assert "git checkout --detach" in BUILD, "нет явного checkout на нужный SHA"
    assert "BUILD PROVENANCE" in BUILD, "SHA не печатается в лог — сборку нельзя доказать"
    # и не должно остаться клонирования без ref
    assert not re.search(r"git clone --depth 1 \"https://github\.com/\$\{\{ github\.repository \}\}\" repo", BUILD), (
        "вернулся `git clone --depth 1` без ref — сборка снова берёт default branch"
    )
