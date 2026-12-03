export function rotateCube(stage, cube, isPaused) {
  const controller = new AbortController();
  const listen = (node, type, fn, options) =>
    node.addEventListener(type, fn, {...options, signal: controller.signal});
  let frame = 0, previous = 0;
  let yaw = -0.46, pitch = -0.22;
  let speed = 1;
  let drag, suppressClick = false;
  function rotate(dx, dy) {
    yaw += dx;
    pitch = Math.max(-Math.PI / 2, Math.min(Math.PI / 2, pitch + dy));
    cube.style.transform = `rotateX(${pitch}rad) rotateY(${yaw}rad)`;
  }
  function tick(time) {
    const elapsed = previous ? Math.min(time - previous, 40) : 0;
    previous = time;
    rotate(elapsed * 0.00016 * speed, 0);
    frame = requestAnimationFrame(tick);
  }
  function syncMotion() {
    cancelAnimationFrame(frame);
    previous = 0;
    if (!controller.signal.aborted && !isPaused() && !document.hidden && !drag && !stage.querySelector(':focus-visible')) frame = requestAnimationFrame(tick);
  }
  listen(document, 'visibilitychange', syncMotion);
  listen(stage, 'focusin', event => {
    if (event.target.matches(':focus-visible')) {
      const orientation = {front:[0,0], right:[-Math.PI/2,0], left:[Math.PI/2,0],
        back:[Math.PI,0], top:[0,-Math.PI/2], bottom:[0,Math.PI/2]};
      const face = orientation[event.target.dataset.face];
      if (face) { [yaw, pitch] = face; rotate(0, 0); }
    }
    syncMotion();
  });
  listen(stage, 'focusout', () => queueMicrotask(syncMotion));
  listen(stage, 'pointerdown', event => {
    if (event.button !== 0 || !event.isPrimary) return;
    suppressClick = false;
    event.target.setPointerCapture(event.pointerId);
    drag = {id: event.pointerId, x: event.clientX, y: event.clientY, moved: false};
    syncMotion();
  });
  listen(stage, 'pointermove', event => {
    if (drag && drag.id === event.pointerId) {
      const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 5) return;
      drag.moved = true;
      stage.classList.add('dragging');
      rotate(dx * 0.008, -dy * 0.008);
      drag.x = event.clientX;
      drag.y = event.clientY;
    } else if (event.pointerType === 'mouse') {
      const bounds = stage.getBoundingClientRect();
      speed = 0.6 + (event.clientX - bounds.left) / bounds.width;
    }
  });
  function endDrag(event) {
    if (drag?.id !== event.pointerId) return;
    suppressClick = drag.moved;
    stage.classList.remove('dragging');
    drag = undefined;
    syncMotion();
  }
  listen(stage, 'click', event => {
    if (suppressClick && event.detail > 0) {
      event.stopImmediatePropagation();
      event.preventDefault();
    }
    suppressClick = false;
  }, {capture:true});
  listen(stage, 'lostpointercapture', endDrag);
  listen(stage, 'pointerup', endDrag);
  listen(stage, 'pointercancel', endDrag);
  listen(stage, 'pointerleave', () => { speed = 1; });
  rotate(0, 0);
  syncMotion();
  return {syncMotion, dispose() {
    controller.abort();
    cancelAnimationFrame(frame);
    stage.classList.remove('dragging');
  }};
}
