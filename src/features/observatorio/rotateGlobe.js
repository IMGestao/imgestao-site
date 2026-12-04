export function rotateGlobe(stage, canvas, isPaused) {
  const controller = new AbortController();
  const listen = (node, type, fn, options) =>
    node.addEventListener(type, fn, {...options, signal: controller.signal});
  let frame = 0, previous = 0;
  let yaw = -0.46, pitch = -0.22;
  let speed = 1;
  let drag, suppressClick = false;
  const ctx = canvas.getContext('2d');
  const tau = 2 * Math.PI;
  const buttons = [...stage.querySelectorAll('button')];
  function point(latitude, longitude, radius = 1) {
    const ring = radius * Math.cos(latitude);
    return [ring * Math.sin(longitude), radius * Math.sin(latitude), ring * Math.cos(longitude)];
  }
  const nodes = buttons.map((button, i) => ({
    button, point: point(Math.asin(1 - 2*(i+0.5)/buttons.length), i*Math.PI*(3-Math.sqrt(5)))
  }));
  const dots = [];
  for (let row=1; row<50; row++) {
    const lat = Math.PI*(row/50-0.5);
    const count = Math.round(102*Math.cos(lat));
    for (let i=0; i<count; i++) {
      const lon=tau*i/count + 0.16*Math.sin(3*lat);
      dots.push(point(lat + 0.015*Math.sin(lon*4+lat*2), lon));
    }
  }
  const threads = Array.from({length:24}, (_, k) => Array.from({length:121}, (_, i) => {
    const t = tau*i/120;
    const lat = 0.65*Math.sin(2*t + k*0.018) + (k-12)*0.014;
    return point(lat,t,1.04+0.10*Math.sin(3*t+k*0.04));
  }));
  let width, height, radius, markerSize;
  function draw() {
    const cy=Math.cos(yaw), sy=Math.sin(yaw), cp=Math.cos(pitch), sp=Math.sin(pitch);
    function project([x,y,z]) {
      const depth=z*cy-x*sy;
      return [width/2+radius*(x*cy+z*sy), height/2+radius*(y*cp-depth*sp), y*sp+depth*cp];
    }
    if (ctx) {
      ctx.clearRect(0,0,width,height);
      const glow=ctx.createRadialGradient(width/2,height/2,0,width/2,height/2,radius*1.25);
      glow.addColorStop(0,'rgba(30,60,107,.35)');
      glow.addColorStop(.77,'rgba(44,129,170,.2)');
      glow.addColorStop(.8,'rgba(109,224,255,.39)');
      glow.addColorStop(.83,'rgba(65,155,211,.09)');
      glow.addColorStop(1,'rgba(65,155,211,0)');
      ctx.fillStyle=glow;
      ctx.fillRect(0,0,width,height);
      ctx.fillStyle='#b4f3ff';
      for (const dot of dots) {
        const [x,y,z]=project(dot);
        ctx.globalAlpha=0.12+0.58*Math.max(0,z);
        const d=0.9+0.72*Math.max(0,z);
        ctx.fillRect(x,y,d,d);
      }
      ctx.globalAlpha=1;
      ctx.lineWidth=0.75;
      ctx.strokeStyle='rgba(120,224,255,.28)';
      for (const thread of threads) {
        ctx.beginPath();
        thread.forEach((p,i) => {
          const [x,y]=project(p);
          if (i===0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
        });
        ctx.stroke();
      }
    }
    const front=[];
    for (const node of nodes) {
      const [x,y,z]=project(node.point);
      node.x=x; node.y=y; node.z=z;
      node.button.style.transform=`translate3d(${x}px,${y}px,0) translate(-50%,-50%)`;
      if (z > -0.25) front.push(node);
      else { node.button.style.opacity='0'; node.button.style.pointerEvents='none'; }
    }
    front.sort((a,b)=>b.z-a.z);
    for (let i=0; i<front.length; i++) {
      const n=front[i];
      let opacity=Math.min(1, Math.max(0,(n.z+0.25)*3));
      for (let j=0;j<i;j++) {
        const d=Math.hypot(n.x-front[j].x,n.y-front[j].y);
        opacity=Math.min(opacity,Math.max(0,(d-markerSize)/12));
      }
      n.button.style.opacity=opacity.toFixed(3);
      n.button.style.pointerEvents=opacity>0.45?'auto':'none';
    }
  }
  function measure() {
    width=stage.clientWidth; height=stage.clientHeight;
    if (!width || !height) return;
    const scale=Math.min(window.devicePixelRatio || 1,2);
    canvas.width=Math.round(width*scale); canvas.height=Math.round(height*scale);
    ctx?.setTransform(scale,0,0,scale,0,0);
    radius=Math.min(width,height)*0.39;
    markerSize=buttons[0]?.offsetWidth || 40;
    draw();
  }
  function rotate(dx,dy) {
    yaw+=dx; pitch=Math.max(-Math.PI/2,Math.min(Math.PI/2,pitch+dy));
    if (radius) draw();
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
      const node=nodes.find(n=>n.button===event.target);
      if (node) {
        const [x,y,z]=node.point;
        yaw=-Math.atan2(x,z); pitch=Math.asin(y);
        draw();
      }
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
  const observer=new ResizeObserver(measure);
  observer.observe(stage);
  measure();
  syncMotion();
  return {syncMotion, dispose() {
    observer.disconnect();
    controller.abort();
    cancelAnimationFrame(frame);
    stage.classList.remove('dragging');
  }};
}
