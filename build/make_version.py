"""
make_version.py — версия приложения для окна «О программе» и --selftest.

Разделяем две вещи, как это делают нормальные приложения (и Apple в том числе):

  VERSION          — чистая маркетинговая версия: "1.0.1"
  BUILD_NUMBER     — номер сборки: номер коммита, коротко

Раньше сюда попадал сырой `git describe` вида "1.0.0-8-g167d1f7". Формально это
корректный ответ git, но в окне программы он выглядит как ошибка — ровно это
владелец и увидел на скриншоте ("0.9.3-test").

Источники VERSION по приоритету:
  1. GITHUB_REF, если это тег (refs/tags/v1.0.1)
  2. git describe -> отрезаем "-N-gSHA", оставляем "1.0.0"
  3. файл VERSION
  4. fallback "1.0.0"
"""
import pathlib
import re
import subprocess
import os

DEFAULT = "1.0.0"


def _clean(desc: str) -> str:
    """'v1.0.1-8-g167d1f7' -> '1.0.1'; 'v1.0.1' -> '1.0.1'."""
    desc = desc.strip().lstrip("v")
    # отрезаем суффикс git describe: -8-gabc1234 / -dirty
    desc = re.sub(r"-\d+-g[0-9a-f]+.*$", "", desc)
    desc = desc.replace("-dirty", "")
    return desc.strip() or DEFAULT


def _build_number() -> str:
    """Короткий номер сборки — по нему видно, из какого коммита собран exe."""
    for env in ("GITHUB_SHA", "GIT_COMMIT"):
        sha = os.environ.get(env, "")
        if sha:
            return sha[:7]
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short=7", "HEAD"],
            text=True, stderr=subprocess.DEVNULL,
        ).strip()
        if out:
            return out
    except Exception:
        pass
    return ""


def get_version() -> str:
    # 1. тег из CI
    ref = os.environ.get("GITHUB_REF", "")
    if ref.startswith("refs/tags/"):
        return _clean(ref.split("/")[-1])
    # 2. git describe (сам по себе уже чистим от -N-gSHA)
    try:
        out = subprocess.check_output(
            ["git", "describe", "--tags", "--always"],
            text=True, stderr=subprocess.DEVNULL,
        ).strip()
        if out:
            return _clean(out)
    except Exception:
        pass
    # 3. файл VERSION
    for p in (pathlib.Path("VERSION"), pathlib.Path("build/VERSION")):
        try:
            if p.exists():
                txt = _clean(p.read_text(encoding="utf-8"))
                if txt:
                    return txt
        except Exception:
            pass
    return DEFAULT


def main() -> str:
    ver = get_version()
    build = _build_number()
    pathlib.Path("VERSION").write_text(ver + "\n", encoding="utf-8")
    (pathlib.Path("build") / "VERSION").parent.mkdir(parents=True, exist_ok=True)
    (pathlib.Path("build") / "VERSION").write_text(ver + "\n", encoding="utf-8")
    if build:
        pathlib.Path("BUILD_NUMBER").write_text(build + "\n", encoding="utf-8")
    print(f"VERSION={ver} BUILD={build or '—'}")
    return ver


if __name__ == "__main__":
    main()
