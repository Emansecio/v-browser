(() => {
  'use strict';

  const params = new URLSearchParams(window.location.search);
  const isScreenshot = params.get('screenshot') === '1';
  const forceReduced = params.get('reducedMotion') === '1';
  const queryP = params.has('p') ? Math.max(0, Math.min(1, Number(params.get('p')) || 0)) : null;

  const prefersReduced =
    forceReduced ||
    (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const isCoarsePointer =
    window.matchMedia && window.matchMedia('(pointer: coarse)').matches;

  if (isScreenshot) {
    document.body.classList.add('screenshot-mode');
  }

  const loader = document.getElementById('stage-loader');
  const header = document.getElementById('corner-header');
  const spacer = document.getElementById('scroll-spacer');

  const els = {
    s1: document.getElementById('scene-1'),
    s1Scene: document.getElementById('s1-scene'),
    s1Mid: document.getElementById('s1-mid'),
    s1Near: document.getElementById('s1-near'),
    coverWrap: document.getElementById('cover-title-wrap'),

    s2: document.getElementById('scene-2'),
    s2Scene: document.getElementById('s2-scene'),
    s2Mid: document.getElementById('s2-mid'),
    s2Near: document.getElementById('s2-near'),
    copy2: document.getElementById('copy-2'),

    s3: document.getElementById('scene-3'),
    s3Scene: document.getElementById('s3-scene'),
    s3Mid: document.getElementById('s3-mid'),
    s3Near: document.getElementById('s3-near'),
    copy3: document.getElementById('copy-3'),

    s4: document.getElementById('scene-4'),
    s4Scene: document.getElementById('s4-scene'),
    s4Mid: document.getElementById('s4-mid'),
    s4NearL: document.getElementById('s4-near-l'),
    s4NearR: document.getElementById('s4-near-r'),
    copy4: document.getElementById('copy-4'),

    s5: document.getElementById('scene-5'),
    s5Scene: document.getElementById('s5-scene'),
    s5Mid: document.getElementById('s5-mid'),
    s5Near: document.getElementById('s5-near'),
    copy5: document.getElementById('copy-5'),

    wipeCol: document.getElementById('wipe-col'),
    doorsLeft: document.getElementById('doors-left'),
    doorsRight: document.getElementById('doors-right'),
    wipeBar: document.getElementById('wipe-bar'),
  };

  // Chapter windows & strict one-way transition boundaries (zero pre-activation padding!)
  // Scene 1: 0.00 -> 0.16 | T12: 0.16 -> 0.22
  // Scene 2: 0.22 -> 0.40 | T23: 0.40 -> 0.46
  // Scene 3: 0.46 -> 0.64 | T34: 0.64 -> 0.70 (symmetrical parting doors)
  // Scene 4: 0.70 -> 0.86 | T45: 0.86 -> 0.91 (bottom-to-top horizontal beam)
  // Scene 5: 0.91 -> 1.00
  const CHAPTER_STOPS = [0.0, 0.28, 0.54, 0.78, 0.97];

  const clamp01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
  const invLerp = (a, b, v) => clamp01((v - a) / (b - a));
  const smooth = (t) => t * t * (3 - 2 * t);
  const lerp = (a, b, t) => a + (b - a) * t;

  let targetP = queryP !== null ? queryP : 0;
  let currentP = targetP;
  let px = 0;
  let py = 0;
  let targetPx = 0;
  let targetPy = 0;

  function setVisible(el, on) {
    el.style.visibility = on ? 'visible' : 'hidden';
  }

  function showScene(sceneEl, on, zIndex, clipPath = 'none') {
    sceneEl.style.visibility = on ? 'visible' : 'hidden';
    sceneEl.style.zIndex = on ? String(zIndex) : '0';
    sceneEl.style.clipPath = on ? clipPath : 'none';
  }

  function render(p) {
    const motion = prefersReduced ? 0 : 1;
    const mx = motion && !isCoarsePointer && !isScreenshot ? px : 0;
    const my = motion && !isCoarsePointer && !isScreenshot ? py : 0;

    // Corner header: strictly hidden at p = 0, visible once scrolled past 0.04
    const showHdr = p >= 0.04;
    if (showHdr) {
      header.classList.add('is-visible');
      header.removeAttribute('inert');
    } else {
      header.classList.remove('is-visible');
      header.setAttribute('inert', '');
    }

    // Reset all transition wipes first
    setVisible(els.wipeCol, false);
    setVisible(els.doorsLeft, false);
    setVisible(els.doorsRight, false);
    setVisible(els.wipeBar, false);

    // Determine active scenes strictly within their windows (no pre-wipe flashes)
    const s1Active = p < 0.22;
    const s2Active = p >= 0.16 && p < 0.46;
    const s3Active = p >= 0.40 && p < 0.67;
    const s4Active = p >= 0.67 && p < 0.91;
    const s5Active = p >= 0.86;

    // Default clips
    let s2Clip = 'none';
    let s3Clip = 'none';
    let s5Clip = 'none';

    // --- Transition 1 -> 2 (0.16 .. 0.22): Forward aperture push + right-to-left solid column wipe ---
    if (p >= 0.16 && p < 0.22) {
      const t = invLerp(0.16, 0.22, p);
      // Column solid core spans 35%..65% (center 50%). Move center from 118% to -18%.
      const colCenterPct = lerp(118, -18, t);
      const colTxPct = colCenterPct - 50;
      setVisible(els.wipeCol, true);
      els.wipeCol.style.transform = `translate3d(${colTxPct.toFixed(3)}%, 0, 0) scale(1.06)`;
      const leftInset = Math.max(0, Math.min(100, colCenterPct));
      s2Clip = `inset(0 0 0 ${leftInset.toFixed(3)}%)`;
    }

    // --- Transition 2 -> 3 (0.40 .. 0.46): Right-to-left solid column wipe ---
    if (p >= 0.40 && p < 0.46) {
      const t = invLerp(0.40, 0.46, p);
      const colCenterPct = lerp(118, -18, t);
      const colTxPct = colCenterPct - 50;
      setVisible(els.wipeCol, true);
      els.wipeCol.style.transform = `translate3d(${colTxPct.toFixed(3)}%, 0, 0) scale(1.06)`;
      const leftInset = Math.max(0, Math.min(100, colCenterPct));
      s3Clip = `inset(0 0 0 ${leftInset.toFixed(3)}%)`;
    }

    // --- Transition 3 -> 4 (0.64 .. 0.70): Symmetrical parting studio doors ---
    if (p >= 0.64 && p < 0.70) {
      const t = invLerp(0.64, 0.70, p);
      // Close from t=0..0.44, hold closed at 0.44..0.56 (swap at 0.50 -> p=0.67), open 0.56..1.0
      let closedAmt = 0;
      if (t < 0.44) {
        closedAmt = smooth(t / 0.44);
      } else if (t <= 0.56) {
        closedAmt = 1;
      } else {
        closedAmt = 1 - smooth((t - 0.56) / 0.44);
      }
      // doors-left solid band is 0..30.27%; with scaleX(1.75) from left edge it covers 53% (past center!).
      // Offscreen left = -55%, closed = 0%.
      const leftTx = lerp(-56, 0, closedAmt);
      const rightTx = lerp(56, 0, closedAmt);
      setVisible(els.doorsLeft, true);
      setVisible(els.doorsRight, true);
      els.doorsLeft.style.transformOrigin = 'left center';
      els.doorsRight.style.transformOrigin = 'right center';
      els.doorsLeft.style.transform = `translate3d(${leftTx.toFixed(3)}%, 0, 0) scaleX(1.78) scaleY(1.04)`;
      els.doorsRight.style.transform = `translate3d(${rightTx.toFixed(3)}%, 0, 0) scaleX(1.78) scaleY(1.04)`;
    }

    // --- Transition 4 -> 5 (0.86 .. 0.91): Bottom-to-top horizontal titanium beam tilt ---
    if (p >= 0.86 && p < 0.91) {
      const t = invLerp(0.86, 0.91, p);
      // Bar solid core spans Y 33.5%..66.6% (center 50%). Sweep center from 118% up to -18%.
      const barCenterPct = lerp(118, -18, t);
      const barTyPct = barCenterPct - 50;
      setVisible(els.wipeBar, true);
      els.wipeBar.style.transform = `translate3d(0, ${barTyPct.toFixed(3)}%, 0) scale(1.06)`;
      const topInset = Math.max(0, Math.min(100, barCenterPct));
      s5Clip = `inset(${topInset.toFixed(3)}% 0 0 0)`;
    }

    // Apply visibility & strict stacking order
    showScene(els.s1, s1Active, 10);
    showScene(els.s2, s2Active, 20, s2Clip);
    showScene(els.s3, s3Active, 30, s3Clip);
    showScene(els.s4, s4Active, 40);
    showScene(els.s5, s5Active, 50, s5Clip);

    // --- Chapter 1 Parallax (0.00 .. 0.22) ---
    if (s1Active) {
      const t = invLerp(0.0, 0.16, p);
      const tPush = invLerp(0.14, 0.21, p);
      const sceneScale = 1.07 + 0.05 * t * motion;
      const sceneTy = -1.8 * t * motion;
      els.s1Scene.style.transform = `translate3d(${(mx * 0.6).toFixed(2)}%, ${(sceneTy + my * 0.5).toFixed(2)}%, 0) scale(${sceneScale.toFixed(4)})`;

      // Monumental Z-sandwiched title drifts upward & fades gently once scrolling starts
      const titleTy = -11 * t * motion;
      const titleOp = 1 - invLerp(0.08, 0.155, p);
      els.coverWrap.style.opacity = titleOp.toFixed(3);
      els.coverWrap.style.transform = `translate3d(${(-mx * 0.4).toFixed(2)}%, ${titleTy.toFixed(2)}%, 0) scale(${(1 + 0.04 * t * motion).toFixed(4)})`;

      // Midground monolith anchored flush bottom: drifts downward/forward (+ty outward only!)
      const midTy = (2.8 * t + 7 * tPush) * motion;
      const midScale = 1.04 + 0.07 * t * motion;
      els.s1Mid.style.transform = `translate3d(${(-mx * 1.1).toFixed(2)}%, ${midTy.toFixed(2)}%, 0) scale(${midScale.toFixed(4)})`;

      // Near-lens pillars push outward & scale up cleanly
      const nearScale = 1.04 + (0.10 * t + 0.36 * tPush) * motion;
      const nearBlur = tPush > 0.05 && motion ? (tPush * 5).toFixed(1) : 0;
      els.s1Near.style.transform = `translate3d(${(-mx * 1.8).toFixed(2)}%, ${(my * 0.6).toFixed(2)}%, 0) scale(${nearScale.toFixed(4)})`;
      els.s1Near.style.filter = nearBlur > 0.2 ? `blur(${nearBlur}px)` : 'none';
    }

    // --- Chapter 2 Parallax (0.16 .. 0.46) ---
    if (s2Active) {
      const t = invLerp(0.20, 0.40, p);
      // Base scene slow pan
      els.s2Scene.style.transform = `translate3d(${(lerp(1.5, -2.0, t) * motion + mx * 0.6).toFixed(2)}%, ${(lerp(0.8, -1.2, t) * motion + my * 0.4).toFixed(2)}%, 0) scale(${(1.08 + 0.04 * t * motion).toFixed(4)})`;
      // Midground rail anchored bottom-right: outward tuck only (+tx >= 0, +ty >= 0)
      const midTx = lerp(3.5, 0.2, t) * motion - mx * 1.0;
      const midTy = lerp(4.0, 0.5, t) * motion;
      els.s2Mid.style.transform = `translate3d(${Math.max(0, midTx).toFixed(2)}%, ${Math.max(0, midTy).toFixed(2)}%, 0) scale(${(1.04 + 0.05 * t * motion).toFixed(4)})`;
      // Near-lens right edge tucked cleanly outward on far right
      const nearTx = lerp(5.5, 1.5, t) * motion - mx * 1.6;
      els.s2Near.style.transform = `translate3d(${Math.max(1.2, nearTx).toFixed(2)}%, 0, 0) scale(1.05)`;

      const cIn = invLerp(0.19, 0.24, p);
      const cOut = 1 - invLerp(0.38, 0.42, p);
      const cOp = Math.min(cIn, cOut);
      els.copy2.style.opacity = cOp.toFixed(3);
      els.copy2.style.transform = `translate3d(0, ${(lerp(16, -10, t) * motion).toFixed(1)}px, 0)`;
    }

    // --- Chapter 3 Parallax (0.40 .. 0.67) ---
    if (s3Active) {
      const t = invLerp(0.44, 0.64, p);
      els.s3Scene.style.transform = `translate3d(${(lerp(-1.8, 1.8, t) * motion + mx * 0.6).toFixed(2)}%, ${(lerp(0.5, -1.0, t) * motion + my * 0.4).toFixed(2)}%, 0) scale(${(1.08 + 0.04 * t * motion).toFixed(4)})`;
      // Midground titanium bezel anchored bottom-left: outward tuck only (-tx <= 0, +ty >= 0)
      const midTx = lerp(-3.2, -0.2, t) * motion - mx * 0.9;
      const midTy = lerp(3.5, 0.4, t) * motion;
      els.s3Mid.style.transform = `translate3d(${Math.min(0, midTx).toFixed(2)}%, ${Math.max(0, midTy).toFixed(2)}%, 0) scale(${(1.04 + 0.05 * t * motion).toFixed(4)})`;
      // Near-lens left edge tucked outward
      const nearTx = lerp(-5.5, -1.8, t) * motion - mx * 1.5;
      els.s3Near.style.transform = `translate3d(${Math.min(-1.4, nearTx).toFixed(2)}%, 0, 0) scale(1.05)`;

      const cIn = invLerp(0.43, 0.48, p);
      const cOut = 1 - invLerp(0.62, 0.655, p);
      const cOp = Math.min(cIn, cOut);
      els.copy3.style.opacity = cOp.toFixed(3);
      els.copy3.style.transform = `translate3d(0, ${(lerp(16, -10, t) * motion).toFixed(1)}px, 0)`;
    }

    // --- Chapter 4 Parallax (0.67 .. 0.91) ---
    if (s4Active) {
      const t = invLerp(0.69, 0.86, p);
      els.s4Scene.style.transform = `translate3d(${(mx * 0.5).toFixed(2)}%, ${(lerp(2.2, -1.6, t) * motion + my * 0.4).toFixed(2)}%, 0) scale(${(1.08 + 0.04 * t * motion).toFixed(4)})`;
      // Bottom heatsink fins drift outward downward (+ty >= 0)
      const midTy = lerp(5.0, 0.5, t) * motion;
      els.s4Mid.style.transform = `translate3d(${(-mx * 0.9).toFixed(2)}%, ${Math.max(0, midTy).toFixed(2)}%, 0) scale(${(1.04 + 0.05 * t * motion).toFixed(4)})`;
      // Outer flank near frames generously tucked outward so center stays wide open
      els.s4NearL.style.transform = `translate3d(${(-7.5 - 2.0 * t * motion - mx * 1.2).toFixed(2)}%, 0, 0) scale(1.04)`;
      els.s4NearR.style.transform = `translate3d(${(7.5 + 2.0 * t * motion - mx * 1.2).toFixed(2)}%, 0, 0) scale(1.04)`;

      const cIn = invLerp(0.69, 0.73, p);
      const cOut = 1 - invLerp(0.84, 0.87, p);
      const cOp = Math.min(cIn, cOut);
      els.copy4.style.opacity = cOp.toFixed(3);
      els.copy4.style.transform = `translate3d(-50%, ${(lerp(12, -8, t) * motion).toFixed(1)}px, 0)`;
    }

    // --- Chapter 5 Finale Parallax (0.86 .. 1.00) ---
    if (s5Active) {
      const t = invLerp(0.90, 1.0, p);
      els.s5Scene.style.transform = `translate3d(${(lerp(1.4, -0.8, t) * motion + mx * 0.5).toFixed(2)}%, ${(lerp(1.0, -0.8, t) * motion + my * 0.4).toFixed(2)}%, 0) scale(${(1.08 + 0.03 * t * motion).toFixed(4)})`;
      // Bottom-right aluminum desk edge: outward tuck only (+tx >= 0, +ty >= 0)
      const midTx = lerp(4.0, 0.6, t) * motion - mx * 0.9;
      const midTy = lerp(4.0, 0.5, t) * motion;
      els.s5Mid.style.transform = `translate3d(${Math.max(0, midTx).toFixed(2)}%, ${Math.max(0, midTy).toFixed(2)}%, 0) scale(${(1.04 + 0.04 * t * motion).toFixed(4)})`;
      els.s5Near.style.transform = `translate3d(${Math.max(3.5, lerp(8.0, 4.2, t) * motion - mx * 1.4).toFixed(2)}%, 0, 0) scale(1.05)`;

      const cIn = invLerp(0.895, 0.93, p);
      els.copy5.style.opacity = cIn.toFixed(3);
      els.copy5.style.transform = `translate3d(0, ${(lerp(14, 0, t) * motion).toFixed(1)}px, 0)`;
    }
  }

  function scrollProgressFromWindow() {
    const maxScroll = Math.max(1, spacer.offsetHeight - window.innerHeight);
    return clamp01(window.scrollY / maxScroll);
  }

  function jumpToP(p) {
    const maxScroll = Math.max(1, spacer.offsetHeight - window.innerHeight);
    window.scrollTo({
      top: Math.round(clamp01(p) * maxScroll),
      behavior: prefersReduced ? 'auto' : 'smooth',
    });
  }

  // Wordmark returns to top
  document.getElementById('wordmark-btn').addEventListener('click', (e) => {
    e.preventDefault();
    jumpToP(0);
  });

  // Wire native <dialog> modals
  for (const btn of document.querySelectorAll('[data-open-modal]')) {
    btn.addEventListener('click', () => {
      const id = btn.getAttribute('data-open-modal');
      const dlg = document.getElementById(id);
      if (dlg && typeof dlg.showModal === 'function') dlg.showModal();
    });
  }
  for (const btn of document.querySelectorAll('[data-close-modal]')) {
    btn.addEventListener('click', () => {
      const dlg = btn.closest('dialog');
      if (dlg) dlg.close();
    });
  }
  for (const dlg of document.querySelectorAll('dialog')) {
    dlg.addEventListener('click', (e) => {
      if (e.target === dlg) dlg.close();
    });
  }

  // Keyboard slide navigation (ArrowDown/Right/Space -> next chapter, ArrowUp/Left -> prev chapter)
  window.addEventListener('keydown', (e) => {
    if (document.querySelector('dialog[open]')) return;
    const pNow = scrollProgressFromWindow();
    if (e.key === 'ArrowRight' || e.key === 'PageDown') {
      e.preventDefault();
      const next = CHAPTER_STOPS.find((s) => s > pNow + 0.04);
      if (next !== undefined) jumpToP(next);
    } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
      e.preventDefault();
      const prevs = CHAPTER_STOPS.filter((s) => s < pNow - 0.04);
      if (prevs.length) jumpToP(prevs[prevs.length - 1]);
    }
  });

  // Subtle fine-pointer parallax
  if (!prefersReduced && !isCoarsePointer && !isScreenshot) {
    window.addEventListener(
      'pointermove',
      (e) => {
        targetPx = (e.clientX / window.innerWidth - 0.5) * 2;
        targetPy = (e.clientY / window.innerHeight - 0.5) * 2;
      },
      { passive: true }
    );
  }

  window.addEventListener(
    'scroll',
    () => {
      if (queryP === null) {
        targetP = scrollProgressFromWindow();
      }
    },
    { passive: true }
  );

  // Boot readiness: gate strictly on Beat-0 images + fonts + timeout
  function waitImg(img) {
    if (!img || (img.complete && img.naturalWidth > 0)) return Promise.resolve();
    return new Promise((resolve) => {
      const done = () => resolve();
      img.addEventListener('load', done, { once: true });
      img.addEventListener('error', done, { once: true });
      setTimeout(done, 4000);
    });
  }

  async function boot() {
    render(currentP);

    if (queryP !== null) {
      const maxScroll = Math.max(1, spacer.offsetHeight - window.innerHeight);
      window.scrollTo(0, Math.round(queryP * maxScroll));
      render(queryP);
    }

    const visibleImgs = Array.from(document.querySelectorAll('#stage img')).filter((img) => {
      const sec = img.closest('.scene');
      return !sec || sec.style.visibility === 'visible';
    });
    await Promise.all([
      ...visibleImgs.map(waitImg),
      document.fonts ? document.fonts.ready.catch(() => {}) : Promise.resolve(),
    ]);

    if (loader) loader.classList.add('is-ready');

    // Warm-decode remaining 4K/QHD layers asynchronously after Beat 0 boots
    if (!isScreenshot) {
      for (const img of document.querySelectorAll('#stage img')) {
        if (img.decode) img.decode().catch(() => {});
      }
    }

    if (isScreenshot) {
      render(currentP);
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          document.body.id = 'screenshot-ready';
        });
      });
      return;
    }

    function tick() {
      const smoothK = prefersReduced ? 1 : 0.16;
      currentP += (targetP - currentP) * smoothK;
      if (Math.abs(targetP - currentP) < 0.0002) currentP = targetP;
      px += (targetPx - px) * 0.08;
      py += (targetPy - py) * 0.08;
      render(currentP);
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  boot();
})();
