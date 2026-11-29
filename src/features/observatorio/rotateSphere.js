export function rotateSphere(sphere, items, isPaused) {
  const controller = new AbortController();
  const listen = (node, type, fn, options) => node.addEventListener(type, fn, {...options, signal:controller.signal});
  let frame = 0, previous = 0, horizontal = 0.003, vertical = 0.002;
  let drag, suppressClick = false;
  const points = items.map((topic, i) => {
    const y = 1 - 2 * (i + 0.5) / items.length;
    const r = Math.sqrt(1 - y*y), a = i * Math.PI * (3 - Math.sqrt(5));
    return {topic, el:sphere.children[i], x:r*Math.cos(a), y, z:r*Math.sin(a)};
  });
function draw() {
  const w = sphere.clientWidth, h = sphere.clientHeight;
  const radius = Math.min(w * 0.27, h * 0.38);
  for (const {x, y, z, el, topic} of points) {
    const scale = 1 / (1 - z * 0.22);
    el.style.left = w / 2 + x * radius * scale + 'px';
    el.style.top = h / 2 + y * radius * scale + 'px';
    el.style.fontSize = 13 + (topic.count - 490) / 80 + 'px';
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


  const observer = new ResizeObserver(draw);
  observer.observe(sphere);
  draw();
  syncMotion();
  return {syncMotion, dispose() {
    controller.abort();
    observer.disconnect();
    cancelAnimationFrame(frame);
    sphere.classList.remove('dragging');
  }};
}
