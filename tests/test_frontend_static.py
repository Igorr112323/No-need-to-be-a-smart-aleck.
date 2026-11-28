"""
Тест статики фронтенда: app.js обязан разбираться как ES-модуль.

Зачем: баг A-01 (дубли `let viewMode` / `let splitRatio` / `function _removeWithoutHistory`)
не ловился старой проверкой `node --check web/js/app.js`, потому что для файла с top-level
`import` node в этом режиме не разбирает содержимое вообще и возвращает 0 даже на явной
синтаксической ошибке (проверено экспериментом). В браузере такой файл падает целиком:
ни одна его строка не исполняется.

Тест намеренно НЕ требует node — он делает то же самое на чистом Python:
ловит повторные объявления верхнего уровня и проверяет, что файл вообще не пуст.
Плюс, если node доступен, дополнительно гоняет настоящий парсер в режиме модуля.
"""
import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = ROOT / "web" / "js" / "app.js"
STATE = ROOT / "web" / "js" / "state.js"

# объявления верхнего уровня, которые не должны повторяться
_DECL = re.compile(
    r"^(?:export\s+)?(?:let|const|var|function|class)\s+([A-Za-z_$][\w$]*)", re.MULTILINE
)


def _top_level_declarations(text: str):
    """Имена, объявленные на верхнем уровне (по началу строки без отступа)."""
    names = []
    for line in text.split("\n"):
        if not line or line[0].isspace():      # с отступом = внутри блока
            continue
        m = _DECL.match(line)
        if m:
            names.append(m.group(1))
    return names


def test_app_js_exists_and_not_empty():
    assert APP.exists(), f"нет файла {APP}"
    text = APP.read_text(encoding="utf-8")
    assert len(text) > 10_000, "app.js подозрительно мал — файл обрезан?"
    assert text.count("\n") > 500, "app.js подозрительно короткий"


def test_no_duplicate_top_level_declarations_app():
    """Главный регресс-тест на A-01."""
    text = APP.read_text(encoding="utf-8")
    names = _top_level_declarations(text)
    seen = {}
    dups = []
    for n in names:
        if n in seen:
            dups.append(n)
        seen[n] = seen.get(n, 0) + 1
    assert not dups, (
        "повторные объявления верхнего уровня в app.js: "
        f"{sorted(set(dups))} — именно это ломало ES-модуль (баг A-01)"
    )


def test_no_duplicate_top_level_declarations_state():
    text = STATE.read_text(encoding="utf-8")
    names = _top_level_declarations(text)
    dups = sorted({n for n in names if names.count(n) > 1})
    assert not dups, f"повторные объявления в state.js: {dups}"


def test_specific_known_duplicates_gone():
    """Именно те три идентификатора, из-за которых падал модуль."""
    text = APP.read_text(encoding="utf-8")
    for name in ("viewMode", "splitRatio", "_removeWithoutHistory"):
        decls = re.findall(
            rf"^(?:let|const|var|function)\s+{re.escape(name)}\b", text, re.MULTILINE
        )
        assert len(decls) == 1, (
            f"{name} объявлен {len(decls)} раз(а) на верхнем уровне, должен ровно 1"
        )


def test_module_parses_with_node_if_available():
    """Настоящая проверка парсером в режиме ES-модуля (если node есть)."""
    node = shutil.which("node")
    if not node:
        import pytest

        pytest.skip("node не установлен — проверка парсером пропущена")
    for f in (APP, STATE):
        with open(f, "rb") as fh:
            r = subprocess.run(
                [node, "--input-type=module", "--check"],
                stdin=fh,
                capture_output=True,
                text=True,
            )
        assert r.returncode == 0, f"{f.name} не разбирается как ES-модуль:\n{r.stderr}"
