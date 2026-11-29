import { topics as allTopics } from "./topics";

export function rotateSphere(sphere, items, isPaused) {
  const controller = new AbortController();
  const listen = (node, type, fn, options) => node.addEventListener(type, fn, {...options, signal:controller.signal});
  let frame = 0, previous = 0, horizontal = 0.003, vertical = 0.002;
  let drag, suppressClick = false;
  let width = 0, height = 0, radius = 0;
  const minCount = Math.min(...allTopics.map(topic => topic.count));
  const maxCount = Math.max(...allTopics.map(topic => topic.count));
  const offsets = [[0, 0]];
  for (const distance of [12, 24, 40, 60, 84]) {
    for (let i = 0; i < 8; i++) {
      const angle = i * Math.PI / 4;
      offsets.push([Math.cos(angle) * distance, Math.sin(angle) * distance]);
    }
  }
  const clamp = (value, min, max) => Math.min(Math.max(value, min), Math.max(min, max));
  const points = items.map((topic, i) => {
    const y = 1 - 2 * (i + 0.5) / items.length;
    const r = Math.sqrt(1 - y*y), a = i * Math.PI * (3 - Math.sqrt(5));
    return {topic, el:sphere.children[i], x:r*Math.cos(a), y, z:r*Math.sin(a)};
  });
  // Measure only when the container or font metrics change, not on each frame.
  function measure() {
    if (controller.signal.aborted) return;
    width = sphere.clientWidth;
    height = sphere.clientHeight;
    if (!width || !height) return;
    radius = Math.min(width * 0.32, height * 0.40);
    const maxFont = width < 420 ? 18 : 22;
    for (const p of points) {
      const fraction = maxCount === minCount ? 0.5 : clamp((p.topic.count - minCount) / (maxCount - minCount), 0, 1);
      p.el.style.fontSize = (13 + (maxFont - 13) * fraction).toFixed(2) + 'px';
    }
    for (const p of points) {
      p.halfWidth = p.el.offsetWidth / 2;
      p.halfHeight = p.el.offsetHeight / 2;
    }
    draw();
  }

  function overlap(box, other, gap = 3) {
    const x = Math.max(0, Math.min(box.right + gap, other.right + gap) - Math.max(box.left, other.left));
    const y = Math.max(0, Math.min(box.bottom + gap, other.bottom + gap) - Math.max(box.top, other.top));
    return x * y;
  }

  function draw() {
    if (!width || !height) return;
    const placed = [];
    // Stable priority prevents depth crossings from reshuffling every label.
    // The selected label receives first choice of position, even when paused.
    const ordered = [...points].sort((a, b) =>
      Number(b.el.getAttribute('aria-pressed') === 'true') - Number(a.el.getAttribute('aria-pressed') === 'true') ||
      b.topic.count - a.topic.count);
    for (const p of ordered) {
      const {x, y, z, el, halfWidth, halfHeight} = p;
      const scale = 1 / (1 - z * 0.22);
      const projectedX = width / 2 + x * radius * scale;
      const projectedY = height / 2 + y * radius * scale;
      let best, bestScore = Infinity;
      for (const [dx, dy] of offsets) {
        const cx = clamp(projectedX + dx, halfWidth + 4, width - halfWidth - 4);
        const cy = clamp(projectedY + dy, halfHeight + 4, height - halfHeight - 4);
        const box = {cx, cy, left:cx-halfWidth, right:cx+halfWidth, top:cy-halfHeight, bottom:cy+halfHeight};
        let score = 0;
        for (const other of placed) score += overlap(box, other) * (other.selected ? 8 : 1);
        if (score < bestScore) { best = box; bestScore = score; }
        if (score === 0) break;
      }
      // Dense layouts retain the least-overlapping candidate rather than hiding topics.
      best.selected = el.getAttribute('aria-pressed') === 'true';
      placed.push(best);
      el.style.left = best.cx.toFixed(2) + 'px';
      el.style.top = best.cy.toFixed(2) + 'px';
      el.style.zIndex = Math.round(100 + z * 90);
    }
  }

function rotate(a, b) {
  const ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b);
  for (const p of points) {
    const x = p.x * ca + p.z * sa;
    const z = -p.x * sa + p.z * ca;
    p.z = p.y * sb + z * cb;
    p.y = p.y * cb - z * sb;
    p.x = x;
  }
  draw();
}

function tick(time) {
  const delta = previous ? Math.min(2, (time - previous) / 16.67) : 1;
  previous = time;
  rotate(horizontal * delta, vertical * delta);
  frame = requestAnimationFrame(tick);
}


  function syncMotion() {
    cancelAnimationFrame(frame);
    previous = 0;
    if (!controller.signal.aborted && !isPaused() && !document.hidden && !drag && !sphere.querySelector(':focus-visible')) frame = requestAnimationFrame(tick);
  }
  listen(document, 'visibilitychange', syncMotion);
  listen(sphere, 'focusin', syncMotion);
  listen(sphere, 'focusout', () => queueMicrotask(syncMotion));
listen(sphere, 'pointerdown', event => {
  if (event.button !== 0 || !event.isPrimary) return;
  suppressClick = false;
  event.target.setPointerCapture(event.pointerId);
  drag = {id: event.pointerId, x: event.clientX, y: event.clientY, moved: false};
  syncMotion();
});
listen(sphere, 'pointermove', event => {
  if (drag && drag.id === event.pointerId) {
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 5) return;
    drag.moved = true;
    sphere.classList.add('dragging');
    rotate(dx * 0.008, -dy * 0.008);
    drag.x = event.clientX;
    drag.y = event.clientY;
  } else if (event.pointerType === 'mouse') {
    const box = sphere.getBoundingClientRect();
    horizontal = ((event.clientX - box.left) / box.width - 0.5) * 0.018;
    vertical = -((event.clientY - box.top) / box.height - 0.5) * 0.018;
  }
});
function endDrag(event) {
  if (drag?.id !== event.pointerId) return;
  suppressClick = drag.moved;
  sphere.classList.remove('dragging');
  horizontal = 0.003;
  vertical = 0.002;
  drag = undefined;
  syncMotion();
}
listen(sphere, 'click', event => {
  if (suppressClick && event.detail > 0) {
    event.stopImmediatePropagation();
    event.preventDefault();
  }
  suppressClick = false;
}, {capture:true});
listen(sphere, 'lostpointercapture', endDrag);
listen(sphere, 'pointerup', endDrag);
listen(sphere, 'pointercancel', endDrag);
listen(sphere, 'pointerleave', () => { horizontal = 0.003; vertical = 0.002; });


  const observer = new ResizeObserver(measure);
  observer.observe(sphere);
  measure();
  document.fonts?.ready.then(measure);
  syncMotion();
  return {syncMotion, refresh: draw, dispose() {
    controller.abort();
    observer.disconnect();
    cancelAnimationFrame(frame);
    sphere.classList.remove('dragging');
  }};
}
