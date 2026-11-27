/**
 * 3D reactor: a core with one neon orbit per task.
 * createReactor(stage, canvas, tasks, getHover) → { update(fractions, progress), burst(index, win) }
 */
export function createReactor(stage, canvas, tasks, getHover) {
  const THREE = window.THREE;
  if (!THREE) return { update() {}, burst() {} };

  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const R = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  R.setPixelRatio(Math.min(devicePixelRatio, 2));
  const sc = new THREE.Scene();
  const cam = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
  cam.position.set(0, 0, 9.2);

  const ICE = new THREE.Color('#ff2bd6');
  const WIN = new THREE.Color('#29e7ff');
  const DIM = new THREE.Color('#33287a');
  const COL = tasks.map((t) => new THREE.Color(t.c));
  const add = THREE.AdditiveBlending;

  const root = new THREE.Group();
  sc.add(root);
  const ico = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(1.05, 1)),
    new THREE.LineBasicMaterial({ color: ICE, transparent: true, opacity: 0.7 }),
  );
  const core = new THREE.Mesh(
    new THREE.IcosahedronGeometry(0.78, 3),
    new THREE.MeshBasicMaterial({ color: DIM, transparent: true, opacity: 0.55, blending: add }),
  );
  const halo = new THREE.Mesh(
    new THREE.SphereGeometry(1.5, 32, 32),
    new THREE.MeshBasicMaterial({ color: ICE, transparent: true, opacity: 0.05, blending: add, side: THREE.BackSide }),
  );
  root.add(core, ico, halo);

  const step = tasks.length > 7 ? 2.4 / tasks.length : 0.34;
  const rings = tasks.map((t, i) => {
    const g = new THREE.Group();
    const r = 1.75 + i * step;
    g.rotation.set(Math.PI / 2 + (i % 2 ? 0.35 : -0.35) + i * 0.08, i * 0.45, i * 0.3);
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(r, t.opt ? 0.008 : 0.014, 8, 160),
      new THREE.MeshBasicMaterial({ color: DIM, transparent: true, opacity: 0.35, blending: add }),
    );
    const arc = new THREE.Mesh(
      new THREE.TorusGeometry(r, 0.03, 8, 160, 0.0001),
      new THREE.MeshBasicMaterial({ color: COL[i], transparent: true, opacity: 0.95, blending: add }),
    );
    const n = t.kind === 'count' ? Math.min(t.target, 12) : 1;
    const sats = [];
    for (let j = 0; j < n; j++) {
      const s = new THREE.Mesh(
        new THREE.SphereGeometry(0.07, 16, 16),
        new THREE.MeshBasicMaterial({ color: DIM, transparent: true, blending: add }),
      );
      s.userData.o = (j / n) * Math.PI * 2;
      g.add(s);
      sats.push(s);
    }
    g.add(ring, arc);
    root.add(g);
    return { g, ring, arc, sats, r, n, f: 0, ff: 0, lastArc: -1, sp: (0.25 + i * 0.04) * (i % 2 ? 1 : -1) };
  });

  // distant stars
  const N = 900;
  const pg = new THREE.BufferGeometry();
  const pp = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    const r = 6 + Math.random() * 14;
    const a = Math.random() * 6.283;
    const b = Math.acos(2 * Math.random() - 1);
    pp.set([r * Math.sin(b) * Math.cos(a), r * Math.sin(b) * Math.sin(a), r * Math.cos(b)], i * 3);
  }
  pg.setAttribute('position', new THREE.BufferAttribute(pp, 3));
  const stars = new THREE.Points(pg, new THREE.PointsMaterial({ color: '#b9a8ff', size: 0.045, transparent: true, opacity: 0.7 }));
  sc.add(stars);

  // rain
  const RN = 500;
  const rg = new THREE.BufferGeometry();
  const rp = new Float32Array(RN * 3);
  for (let i = 0; i < RN; i++) rp.set([(Math.random() - 0.5) * 26, (Math.random() - 0.5) * 18, -3 - Math.random() * 9], i * 3);
  rg.setAttribute('position', new THREE.BufferAttribute(rp, 3));
  sc.add(new THREE.Points(rg, new THREE.PointsMaterial({ color: '#7fe9ff', size: 0.04, transparent: true, opacity: 0.55, blending: add })));

  // bursts
  const BN = 260;
  const bg = new THREE.BufferGeometry();
  const bp = new Float32Array(BN * 3);
  const bv = new Float32Array(BN * 3);
  bg.setAttribute('position', new THREE.BufferAttribute(bp, 3));
  const bm = new THREE.PointsMaterial({ color: ICE, size: 0.09, transparent: true, opacity: 0, blending: add });
  root.add(new THREE.Points(bg, bm));
  let bl = 0;

  let P = 0, PP = 0, mx = 0, my = 0, pulse = 0;

  stage.addEventListener('pointermove', (e) => {
    const b = stage.getBoundingClientRect();
    mx = (e.clientX - b.left) / b.width - 0.5;
    my = (e.clientY - b.top) / b.height - 0.5;
  });
  stage.addEventListener('pointerleave', () => { mx = 0; my = 0; });

  const size = () => {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    R.setSize(w, h, false);
    cam.aspect = w / h;
    cam.position.z = w / h < 1 ? (9.2 / (w / h)) * 0.8 + 2 : 9.2;
    cam.updateProjectionMatrix();
  };
  const resizeObserver = new ResizeObserver(size);
  resizeObserver.observe(stage);
  size();

  const clock = new THREE.Clock();
  (function loop() {
    requestAnimationFrame(loop);
    const dt = Math.min(clock.getDelta(), 0.05);
    const t = clock.elapsedTime;
    const sp = reduce ? 0.15 : 1;
    const hover = getHover();
    const won = PP >= 0.999;

    PP += (P - PP) * 0.05;
    pulse *= 0.95;
    root.rotation.y += dt * 0.12 * sp;
    root.rotation.x += (my * 0.5 - root.rotation.x) * 0.04;
    root.rotation.z += (-mx * 0.3 - root.rotation.z) * 0.04;
    ico.rotation.x += dt * 0.3 * sp;
    ico.rotation.y -= dt * 0.2 * sp;
    core.scale.setScalar(1 + PP * 0.25 + Math.sin(t * 2.2) * 0.03 * PP + pulse * 0.15);
    ico.scale.setScalar(1 + PP * 0.15 + pulse * 0.1);
    core.material.color.copy(DIM).lerp(won ? WIN : ICE, PP);
    core.material.opacity = 0.4 + PP * 0.5;
    halo.material.opacity = 0.04 + PP * 0.14 + pulse * 0.1;
    halo.scale.setScalar(1 + PP * 0.5 + pulse * 0.3);
    ico.material.color.copy(won ? WIN : ICE);

    rings.forEach((o, i) => {
      o.ff += (o.f - o.ff) * 0.08;
      const hv = hover === i ? 1 : 0;
      o.g.rotation.z += dt * o.sp * sp * (1 + hv * 2);
      o.ring.material.color.copy(DIM).lerp(COL[i], o.ff * 0.6 + hv * 0.4);
      o.ring.material.opacity = 0.25 + o.ff * 0.4 + hv * 0.35;
      // rebuild the arc only when it visibly changes
      const arcKey = Math.round(o.ff * 200) + hv * 1000;
      if (arcKey !== o.lastArc) {
        o.lastArc = arcKey;
        o.arc.geometry.dispose();
        o.arc.geometry = new THREE.TorusGeometry(o.r, 0.03 + hv * 0.015, 6, 120, Math.max(o.ff, 0.0001) * Math.PI * 2);
      }
      o.sats.forEach((s, j) => {
        const a = s.userData.o + t * 0.6 * sp;
        s.position.set(Math.cos(a) * o.r, Math.sin(a) * o.r, 0);
        const lit = o.n > 1 ? o.ff * o.n > j + 0.5 : o.ff > 0.995;
        s.material.color.copy(lit ? COL[i] : DIM);
        s.scale.setScalar((lit ? 1.6 + Math.sin(t * 4 + j) * 0.25 : 1) + hv * 0.6);
      });
    });

    if (bl > 0) {
      bl -= dt * 0.55;
      bm.opacity = Math.max(bl, 0);
      for (let k = 0; k < BN * 3; k++) { bp[k] += bv[k]; bv[k] *= 0.985; }
      bg.attributes.position.needsUpdate = true;
    }
    stars.rotation.y += dt * 0.01;
    for (let k = 1; k < RN * 3; k += 3) {
      rp[k] -= dt * (3 + (k % 7)) * sp * 0.6;
      if (rp[k] < -9) rp[k] = 9;
    }
    rg.attributes.position.needsUpdate = true;
    R.render(sc, cam);
  })();

  return {
    update(fractions, progress) {
      fractions.forEach((f, i) => { if (rings[i]) rings[i].f = f; });
      P = progress;
    },
    burst(i, win) {
      const origin = new THREE.Vector3();
      if (i >= 0 && rings[i]) {
        rings[i].sats[0].getWorldPosition(origin);
        root.worldToLocal(origin);
      }
      for (let k = 0; k < BN; k++) {
        bp.set([origin.x, origin.y, origin.z], k * 3);
        const s = (win ? 0.12 : 0.06) * (0.4 + Math.random());
        const a = Math.random() * 6.283;
        const b = Math.acos(2 * Math.random() - 1);
        bv.set([s * Math.sin(b) * Math.cos(a), s * Math.sin(b) * Math.sin(a), s * Math.cos(b)], k * 3);
      }
      bg.attributes.position.needsUpdate = true;
      bm.color.copy(win ? WIN : i >= 0 && COL[i] ? COL[i] : ICE);
      bl = 1;
      pulse = win ? 1.6 : 0.8;
    },
  };
}
