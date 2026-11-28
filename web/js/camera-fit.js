// OpenLight — вписывание модели в свободную область кадра.
//
// Модуль вынесен отдельно, потому что это чистая математика: её можно
// проверить числами в Node (tests/test_camera_fit.py), а не «на глаз» по
// скриншоту. Именно «на глаз» и привело к двум подряд неудачным правкам.
//
// История ошибок, которые здесь исправлены:
//   1. Радиус сферы брался как половина МАКСИМАЛЬНОГО размера детали.
//      Для вытянутой детали (48×60×24) это 30 вместо 41 — модель резалась
//      краями кадра при любом ракурсе.
//   2. Расстояние считалось без учёта того, что панель справа и нижний док
//      занимают часть кадра: деталь уезжала под интерфейс.
//   3. Сдвиг камеры делался «на глаз», без проверки результата.
//
// Теперь: считаем ограничивающую сферу, вписываем её в СВОБОДНЫЙ
// прямоугольник (не в весь кадр), затем итеративно уточняем расстояние,
// пока реальные проекции восьми углов габарита не окажутся внутри него.

import * as THREE from 'three';

/**
 * Свободный прямоугольник кадра: минус панель справа и док снизу.
 * @param {number} width  ширина окна, px
 * @param {number} height высота окна, px
 * @param {{left:number,top:number,right:number,bottom:number}|null} occupied
 * @returns {{left:number,top:number,width:number,height:number}}
 */
export function freeRect(width, height, occupied) {
  const o = occupied || { left: 0, top: 0, right: 0, bottom: 0 };
  const left = Math.min(o.left, width * 0.3) + 8;
  const right = Math.max(left + 160, width - o.right - 8);
  const top = Math.min(o.top, height * 0.3) + 8;
  const bottom = Math.max(top + 160, height - o.bottom - 8);
  return { left, top, width: right - left, height: bottom - top };
}

/** Радиус ограничивающей сферы по габариту (не половина максимума!). */
export function boundingRadius(box) {
  const size = new THREE.Vector3();
  box.getSize(size);
  return size.length() / 2;
}

/** Проекция восьми углов габарита в пиксели экрана. */
export function projectBox(box, camera, width, height) {
  const pts = [];
  for (const x of [box.min.x, box.max.x]) {
    for (const y of [box.min.y, box.max.y]) {
      for (const z of [box.min.z, box.max.z]) {
        const v = new THREE.Vector3(x, y, z).project(camera);
        pts.push({ x: (v.x * 0.5 + 0.5) * width, y: (-v.y * 0.5 + 0.5) * height });
      }
    }
  }
  return pts;
}

/** Габарит проекции: нужен и для проверки, и для отладки. */
export function projectedBounds(box, camera, width, height) {
  const pts = projectBox(box, camera, width, height);
  return {
    xmin: Math.min(...pts.map((p) => p.x)),
    xmax: Math.max(...pts.map((p) => p.x)),
    ymin: Math.min(...pts.map((p) => p.y)),
    ymax: Math.max(...pts.map((p) => p.y)),
  };
}

/** Помещается ли деталь целиком в прямоугольник free. */
export function fitsInside(box, camera, width, height, free) {
  const b = projectedBounds(box, camera, width, height);
  return (
    b.xmin >= free.left &&
    b.xmax <= free.left + free.width &&
    b.ymin >= free.top &&
    b.ymax <= free.top + free.height
  );
}

/**
 * Подобрать положение камеры так, чтобы деталь целиком влезла в free.
 *
 * @param {{box: THREE.Box3, camera: THREE.PerspectiveCamera,
 *          width: number, height: number,
 *          free: {left:number,top:number,width:number,height:number},
 *          direction?: THREE.Vector3, padding?: number}} opts
 * @returns {{position: THREE.Vector3, target: THREE.Vector3, distance: number,
 *            fits: boolean, bounds: object, iterations: number}}
 */
export function fitToFreeRect(opts) {
  const { box, camera, width, height, free } = opts;
  const direction = (opts.direction || new THREE.Vector3(0.62, 0.52, 0.78))
    .clone()
    .normalize();
  const padding = opts.padding || 1.06;

  const target = new THREE.Vector3();
  box.getCenter(target);
  const radius = boundingRadius(box);

  const vFov = THREE.MathUtils.degToRad(camera.fov);
  const aspect = width / Math.max(1, height);
  const hFov = 2 * Math.atan(Math.tan(vFov / 2) * aspect);

  // Стартовая оценка: сфера радиуса radius должна влезть в МЕНЬШИЙ из двух
  // углов обзора, да ещё и в урезанный прямоугольник.
  const fracW = Math.min(1, free.width / width);
  const fracH = Math.min(1, free.height / height);
  const effV = 2 * Math.atan(Math.tan(vFov / 2) * fracH);
  const effH = 2 * Math.atan(Math.tan(hFov / 2) * fracW);
  let distance = Math.max(radius / Math.tan(effV / 2), radius / Math.tan(effH / 2)) * padding;

  // Центр свободного прямоугольника — куда целимся.
  const freeCx = free.left + free.width / 2;
  const freeCy = free.top + free.height / 2;

  const place = (dist) => {
    camera.position.copy(target).addScaledVector(direction, dist);
    camera.near = Math.max(0.05, radius / 200);
    camera.far = Math.max(2000, dist * 20);
    camera.updateProjectionMatrix();
    camera.lookAt(target);
    camera.updateMatrixWorld(true);
  };

  // Сдвиг камеры считается ОДИН раз, после подбора расстояния. Если сдвигать
  // на каждой итерации, деталь уезжает вбок и проверка «не влезает» срабатывает
  // снова и снова — камера уходила в бесконечность (40 итераций, расстояние
  // 3.7e8). Это была реальная ошибка первой версии.
  const shiftIntoFree = () => {
    // Сдвигаем не по проекции центра модели, а по РЕАЛЬНОМУ габариту проекции:
    // из-за перспективы центр габарита не совпадает с проекцией центра модели,
    // и деталь оставалась смещённой на 20-25 px (низ вылезал за кадр).
    // Итерации сходятся за 2-3 прохода.
    for (let pass = 0; pass < 4; pass += 1) {
      const b = projectedBounds(box, camera, width, height);
      const bx = (b.xmin + b.xmax) / 2;
      const by = (b.ymin + b.ymax) / 2;
      const dxPx = freeCx - bx;
      const dyPx = freeCy - by;
      if (Math.abs(dxPx) <= 0.5 && Math.abs(dyPx) <= 0.5) break;

      const dist = camera.position.distanceTo(target);
      const worldPerPxV = (2 * dist * Math.tan(vFov / 2)) / height;
      const worldPerPxH = (2 * dist * Math.tan(hFov / 2)) / width;
      const right = new THREE.Vector3();
      const up = new THREE.Vector3();
      camera.matrixWorld.extractBasis(right, up, new THREE.Vector3());
      // Знак противоположный: сдвиг камеры вправо уводит деталь в кадре влево.
      const shift = right
        .multiplyScalar(-dxPx * worldPerPxH)
        .add(up.clone().multiplyScalar(dyPx * worldPerPxV));

      camera.position.add(shift);
      target.add(shift);
      camera.lookAt(target);
      camera.updateMatrixWorld(true);
    }
    return target.clone();
  };

  // Два шага подряд, потому что сдвиг камеры меняет проекцию: после переноса
  // детали в свободную область она может перестать влезать по высоте, и
  // расстояние приходится немного увеличить. Второй проход это учитывает.
  let iterations = 0;
  let finalTarget = target.clone();
  for (let pass = 0; pass < 2; pass += 1) {
    place(distance);
    // Подбор в ОБЕ стороны: если деталь занимает меньше свободной области —
    // приближаем, если больше — отдаляем. Первая версия только отдаляла
    // (выход при ratio<=1), поэтому после завышенной стартовой оценки деталь
    // оставалась мелкой — на 15-compare-panel занимала 54 % кадра.
    while (iterations < 24) {
      const b = projectedBounds(box, camera, width, height);
      const usedW = Math.max(1e-6, b.xmax - b.xmin);
      const usedH = Math.max(1e-6, b.ymax - b.ymin);
      const ratio = Math.max(usedW / free.width, usedH / free.height);
      if (Math.abs(ratio - 1) <= 0.01) break;
      distance *= ratio;
      iterations += 1;
      place(distance);
    }
    // запас, чтобы деталь не касалась панели и дока вплотную
    distance *= 1.01;
    place(distance);
    finalTarget = shiftIntoFree();
  }

  // Финальная страховка: сдвиг камеры слегка меняет проекцию из-за
  // перспективы, и деталь может вылезти на 10-15 px. Если так — чуть отдаляем.
  for (let guard = 0; guard < 5; guard += 1) {
    const b = projectedBounds(box, camera, width, height);
    const usedW = Math.max(1e-6, b.xmax - b.xmin);
    const usedH = Math.max(1e-6, b.ymax - b.ymin);
    const overflow =
      b.xmin < free.left || b.xmax > free.left + free.width ||
      b.ymin < free.top || b.ymax > free.top + free.height;
    if (!overflow) break;
    distance *= Math.max(usedW / free.width, usedH / free.height) * 1.02;
    place(distance);
    finalTarget = shiftIntoFree();
  }

  const bounds = projectedBounds(box, camera, width, height);
  const fits =
    bounds.xmin >= free.left - 0.5 &&
    bounds.xmax <= free.left + free.width + 0.5 &&
    bounds.ymin >= free.top - 0.5 &&
    bounds.ymax <= free.top + free.height + 0.5;

  return { position: camera.position.clone(), target: finalTarget, distance,
           fits, bounds, iterations };
}
