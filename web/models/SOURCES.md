# Откуда взяты детали в `web/models`

Всё скачано через GitHub API из открытых репозиториев. Ничего не придумано:
у каждого файла есть URL, коммит-источник и лицензия.

## 1. `before-after/` — настоящие пары «до → после» топологической оптимизации

Источник: **[Hongcheng-Gao/EngiWorld](https://github.com/Hongcheng-Gao/EngiWorld)**,
лицензия **MIT** (проверено через GitHub API: `license.spdx_id == "MIT"`).

Путь в репозитории:
`task/design-optimization/cli/openscad/task-NN/`

| Задача | Файл «до» | Файл «после» | Что за деталь |
|---|---|---|---|
| NN=01 | `init_file/baseline.stl` | `ground_truth/optimized.stl` | радиатор: основание 80×50×4 мм, 11 рёбер по 1.7 мм |
| NN=02 | `init_file/baseline.stl` | `ground_truth/optimized.stl` | крышка: панель 2.5 мм, стенки 3 мм, 3 ребра жёсткости |
| NN=03 | `init_file/baseline.stl` | `ground_truth/optimized.stl` | мост: основание + два двутавровых ребра + 4 поперечины |
| NN=04 | `init_file/baseline.stl` | `ground_truth/optimized.stl` | задняя стенка с 8 кабельными «пальцами» |
| NN=05 | `init_file/baseline.stl` | `ground_truth/optimized.stl` | плита с бортиками и низкими ламелями |

Скачивание (рабочая команда, проверена отсюда):

```bash
gh api "repos/Hongcheng-Gao/EngiWorld/contents/task/design-optimization/cli/openscad/task-01/ground_truth/optimized.stl?ref=main" \
  -H "Accept: application/vnd.github.raw" > optimized.stl
```

### Что реально показали замеры (trimesh, локально)

| Задача | Объём «до», мм³ | Объём «после», мм³ | Осталось | Граней до → после |
|---|---|---|---|---|
| 01 | 48 107 | 36 645 | 76 % | 68 → 188 |
| 02 | 44 812 | 32 598 | 73 % | 68 → 76 |
| 03 | 83 487 | 73 024 | 87 % | 68 → 236 |
| 04 | 66 954 | 64 300 | 96 % | 24 → 156 |
| 05 | 78 546 | 58 614 | 75 % | 24 → 156 |

**Важная оговорка, чтобы не соврать:** это пары «базовая форма → оптимизированная
форма» из набора задач по параметрическому дизайну. Это **не** результат SIMP-расчёта
и не «до/после одного и того же решателя». Метрики в `design_summary.json`
описывают геометрию «после» (объём, габарит, число рёбер), а не процент облегчения.

## 2. `mechanisms/` — настоящие механические детали

| Файл | Источник | Лицензия | Что это |
|---|---|---|---|
| `prusa-coupling.stl` | [prusa3d/Original-Prusa-i3](https://github.com/prusa3d/Original-Prusa-i3) → `Printed-Parts/stl/coupling.stl` | **GPL-2.0** | муфта привода, 424 грани |
| `prusa-idler.stl` | там же → `extruder-idler.stl` | **GPL-2.0** | натяжитель экструдера |
| `prusa-motor-mount.stl` | там же → `extruder-motor-side.stl` | **GPL-2.0** | кронштейн мотора экструдера |
| `prusa-x-carriage.stl` | там же → `x-carriage.stl` | **GPL-2.0** | каретка оси X |
| `nasa-thruster.stl` | [nasa/NASA-3D-Resources](https://github.com/nasa/NASA-3D-Resources) → `3D Printing/Laser Interferometer Space Antenna (LISA)/Thruster.stl` | **public domain** (README: «free and without copyright») | двигатель LISA |
| `nasa-zerog-tool.stl` | там же → `3D Printing/International Space Station Tools/011 - ZeroG1.stl` | **public domain** | инструмент для МКС |

Две Prusa-детали ужаты квадратичной декамацией (`fast-simplification`), чтобы
не раздувать размер приложения:

| Файл | Было | Стало |
|---|---|---|
| `prusa-motor-mount.stl` | 4 472 грани / 750 617 Б | 1 500 граней / 75 084 Б |
| `prusa-x-carriage.stl` | 2 742 грани / 436 300 Б | 1 200 граней / 60 084 Б |
| `prusa-idler.stl` | 3 314 граней / 531 020 Б | 2 820 граней / 141 084 Б |

## 3. `*.stl` / `*.obj` в корне — простые детали

| Файл | Источник | Лицензия |
|---|---|---|
| `round.stl` | [mikedh/trimesh](https://github.com/mikedh/trimesh) → `models/round.stl` | MIT |
| `wallhole.obj` | там же → `models/wallhole.obj` | MIT |
| `pocket.stl` | там же → `models/octagonal_pocket.stl` | MIT |
| `fuze.obj` | там же → `models/fuze.obj` | MIT |
| `colored.stl` | [mrdoob/three.js](https://github.com/mrdoob/three.js) → `examples/models/stl/binary/colored.stl` | MIT |

## Где взять кейсы «до/после» с цифрами (для README, не для кода)

Проверенные реальные проекты с опубликованными процентами облегчения:

- Airbus A320 bionic partition — −45 % массы
- GE jet engine bracket (GrabCAD challenge) — победитель −70 %, участники −60…−84 %
- Авиационный подшипниковый кронштейн (Sādhanā, open access) — −58.55 %
- Кронштейн-шарнир (Materials/MDPI, PMC10254533) — −28 %
- Bugatti Chiron тормозной суппорт — 4.9 → 2.9 кг

Это ссылки на кейсы и фото, **скачиваемых mesh там нет**. Не выдавать их за
модели в приложении.

## Чего скачать нельзя (проверено, не получилось)

| Источник | Что случилось |
|---|---|
| Zenodo / SELTO dataset | `curl` вернул `http=000` — домен заблокирован в песочнице |
| Thingiverse, Printables, GrabCAD | требуют логин/JS, прямых файлов нет; лицензии per-model |
| Сайты с «до/после» по авиации | только картинки и цифры, mesh не публикуются |

Если SELTO нужен (это эталонные пары «задача → SIMP-решение» под CC-BY-4.0),
его надо качать с машины, где Zenodo доступен:

```bash
curl -L -o disc_simple_test.tar.gz \
  "https://zenodo.org/records/7781392/files/disc_simple_test.tar.gz?download=1"
```
