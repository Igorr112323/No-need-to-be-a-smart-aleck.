"""Проверка вписывания модели в кадр — числами, а не «на глаз».

Повод: две правки камеры подряд сделали кадр хуже, потому что проверялись
по скриншоту. На первом деталь ушла под панель, на втором уехала вбок и
обрезалась справа. Здесь та же математика прогоняется в Node и проверяет
габарит проекции в пикселях.
"""
import json
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
JS = ROOT / "web/js/camera-fit.js"

pytestmark = pytest.mark.skipif(
    shutil.which("node") is None, reason="нет node — проверка JS-математики невозможна")


def run_cases(cases):
    """Гоняет fitToFreeRect в Node и возвращает результат по каждому случаю."""
    script = f"""
import * as THREE from {json.dumps(str(ROOT / 'web/vendor/three.module.js'))};
import {{ fitToFreeRect, freeRect }} from {json.dumps(str(JS))};

const W = 1280, H = 800;
const cases = {json.dumps(cases)};
const out = [];
for (const c of cases) {{
  const box = new THREE.Box3(new THREE.Vector3(...c.min), new THREE.Vector3(...c.max));
  const cam = new THREE.PerspectiveCamera(45, W / H, 0.1, 5000);
  const free = freeRect(W, H, c.occupied);
  const r = fitToFreeRect({{ box, camera: cam, width: W, height: H, free }});
  out.push({{
    name: c.name, fits: r.fits, iterations: r.iterations,
    distance: r.distance,
    xmin: r.bounds.xmin, xmax: r.bounds.xmax,
    ymin: r.bounds.ymin, ymax: r.bounds.ymax,
    freeLeft: free.left, freeTop: free.top,
    freeRight: free.left + free.width, freeBottom: free.top + free.height,
  }});
}}
console.log(JSON.stringify(out));
"""
    # модуль импортирует 'three' — подменяем на локальный файл во временной копии
    tmp = ROOT / "tests" / "_camera_fit_tmp.mjs"
    src = JS.read_text(encoding="utf-8").replace(
        "from 'three'", f"from {json.dumps(str(ROOT / 'web/vendor/three.module.js'))}")
    tmp.write_text(src, encoding="utf-8")
    script_path = ROOT / "tests" / "_camera_fit_run.mjs"
    script_path.write_text(
        script.replace(f"from {json.dumps(str(JS))}",
                       f"from {json.dumps(str(tmp))}"), encoding="utf-8")
    try:
        proc = subprocess.run(["node", str(script_path)], capture_output=True,
                              text=True, cwd=str(ROOT), timeout=120)
        assert proc.returncode == 0, proc.stderr[:2000]
        return json.loads(proc.stdout.strip().split("\n")[-1])
    finally:
        tmp.unlink(missing_ok=True)
        script_path.unlink(missing_ok=True)


NO_UI = {"left": 0, "top": 0, "right": 0, "bottom": 0}
# панель справа (440 px) + нижний док (120 px) — как на снимке 15-compare-panel
WITH_UI = {"left": 0, "top": 0, "right": 440, "bottom": 120}

SHAPES = [
    ("рама 48x60x24", [-24, -30, -12], [24, 30, 12]),
    ("куб 100", [-50, -50, -50], [50, 50, 50]),
    ("плита 200x200x5", [-100, -100, -2.5], [100, 100, 2.5]),
    ("стержень 300x10x10", [-150, -5, -5], [150, 5, 5]),
]


@pytest.mark.parametrize("name,min_v,max_v", SHAPES)
def test_fits_without_ui(name, min_v, max_v):
    res = run_cases([{"name": name, "min": min_v, "max": max_v,
                      "occupied": NO_UI}])[0]
    assert res["fits"], f"{name}: не влезает даже в полный кадр"


@pytest.mark.parametrize("name,min_v,max_v", SHAPES)
def test_fits_next_to_panel_and_dock(name, min_v, max_v):
    """Главный регресс: деталь не должна уходить под панель и под док."""
    res = run_cases([{"name": name, "min": min_v, "max": max_v,
                      "occupied": WITH_UI}])[0]
    assert res["fits"], (
        f"{name}: деталь выходит за свободную область "
        f"x=[{res['xmin']:.0f},{res['xmax']:.0f}] внутри "
        f"[{res['freeLeft']:.0f},{res['freeRight']:.0f}], "
        f"y=[{res['ymin']:.0f},{res['ymax']:.0f}] внутри "
        f"[{res['freeTop']:.0f},{res['freeBottom']:.0f}]")


def test_does_not_run_away():
    """Первая версия уводила камеру в бесконечность: 40 итераций, 3.7e8."""
    res = run_cases([{"name": "рама", "min": [-24, -30, -12],
                      "max": [24, 30, 12], "occupied": WITH_UI}])[0]
    assert res["iterations"] < 10, f"слишком много итераций: {res['iterations']}"
    assert res["distance"] < 1000, f"камера улетела: {res['distance']:.0f}"


def test_model_occupies_most_of_free_area():
    """Обратная ошибка: «вписали», но деталь стала микроскопической."""
    res = run_cases([{"name": "рама", "min": [-24, -30, -12],
                      "max": [24, 30, 12], "occupied": WITH_UI}])[0]
    used_w = res["xmax"] - res["xmin"]
    used_h = res["ymax"] - res["ymin"]
    free_w = res["freeRight"] - res["freeLeft"]
    free_h = res["freeBottom"] - res["freeTop"]
    # Деталь не обязана заполнять обе стороны: пропорции сохраняются, поэтому
    # ограничивает что-то одно. Требуем, чтобы хотя бы одна сторона была
    # заполнена почти полностью, а вторая — не проваливалась в ноль.
    fill_w = used_w / free_w
    fill_h = used_h / free_h
    assert max(fill_w, fill_h) > 0.85, f"деталь мелкая: {fill_w:.0%} x {fill_h:.0%}"
    assert min(fill_w, fill_h) > 0.35, f"деталь сильно вытянута: {fill_w:.0%} x {fill_h:.0%}"
    assert fill_w <= 1.02 and fill_h <= 1.02, f"деталь не влезла: {fill_w:.0%} x {fill_h:.0%}"
