import { topics as allTopics } from "./topics";

export function rotateSphere(sphere, items, isPaused, cube) {
  const controller = new AbortController();
  const listen = (node, type, fn, options) => node.addEventListener(type, fn, {...options, signal:controller.signal});
  let frame = 0, previous = 0, horizontal = 0.0024, vertical = 0.0012;
  let drag, suppressClick = false;
  let width = 0, height = 0, radius = 0;
  const minCount = Math.min(...allTopics.map(topic => topic.count));
  const maxCount = Math.max(...allTopics.map(topic => topic.count));
  let yaw = -0.38, pitch = -0.23;
  const clamp = (value, min, max) => Math.min(Math.max(value, min), Math.max(min, max));
  const points = (cube ? [] : items).map((topic, i) => {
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

  const priority = [...points].sort((a,b) => b.topic.count - a.topic.count);
  function draw() {
    if (!width || !height) return;
    if (cube) {
      cube.style.transform = `rotateX(${pitch}rad) rotateY(${yaw}rad)`;
      return;
    }
    const placed = [];
    // Keep each label on its projected orbit. Fade before its box touches a
    // higher priority label, using distance rather than a frame-by-frame slot.
    const active = points.find(p => p.el.matches(':focus-visible')) ||
      points.find(p => p.el.getAttribute('aria-pressed') === 'true');
    const ordered = active ? [active, ...priority.filter(p => p !== active)] : priority;
    for (const p of ordered) {
      const scale = 1 / (1 - p.z * 0.22);
      p.cx = clamp(width/2 + p.x*radius*scale, p.halfWidth+4, width-p.halfWidth-4);
      p.cy = clamp(height/2 + p.y*radius*scale, p.halfHeight+4, height-p.halfHeight-4);
      let clearance = Infinity;
      for (const other of placed) {
        const horizontalGap = Math.abs(p.cx-other.cx) - p.halfWidth-other.halfWidth;
        const verticalGap = Math.abs(p.cy-other.cy) - p.halfHeight-other.halfHeight;
        clearance = Math.min(clearance, Math.max(horizontalGap, verticalGap));
      }
      const fraction = clamp((clearance-2)/16, 0, 1);
      const visibility = fraction*fraction*(3-2*fraction);
      p.el.style.transform = `translate3d(${p.cx}px, ${p.cy}px, 0) translate(-50%, -50%)`;
      p.el.style.opacity = visibility.toFixed(3);
      p.el.style.pointerEvents = visibility >= 0.5 ? 'auto' : 'none';
      placed.push(p);
    }
  }

function rotate(a, b) {
  if (cube) {
    yaw += a;
    pitch = clamp(pitch + b, -1, 1);
    draw();
    return;
  }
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
  listen(sphere, 'focusin', () => { draw(); syncMotion(); });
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
    horizontal = ((event.clientX - box.left) / box.width - 0.5) * 0.009;
    vertical = -((event.clientY - box.top) / box.height - 0.5) * 0.009;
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
