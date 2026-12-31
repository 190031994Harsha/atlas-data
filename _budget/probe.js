// Put into the page before anything else (tests/real/passes.mjs). Counts triangles, draw calls and memory of every picture by pass, and where the graphics
// (`dry`: nothing is drawn at all, only counted: a machine without a chip then runs at full speed) chip can tell the time (EXT_disjoint_timer_query_webgl2, real chips only) also its milliseconds. window.probe.start(), .stop() gives the report.
(() => {
  const G = WebGL2RenderingContext.prototype, own = {};
  for (const n of ['drawElements', 'drawArrays', 'drawElementsInstanced', 'drawArraysInstanced', 'texImage2D', 'texStorage2D', 'texImage3D', 'texStorage3D', 'bindTexture', 'deleteTexture', 'bufferData', 'bindBuffer', 'deleteBuffer', 'generateMipmap', 'clear', 'activeTexture']) own[n] = G[n];
  const P = window.probe = { on: false, frames: 0, rows: {}, ms: {}, timer: false, textures: 0, buffers: 0, dry: !!window.probeDry };
  let gl = null, ext = null, label = 'other', open = null; const stack = [], waiting = [], pool = [];
  const row = () => (P.rows[label] ??= { triangles: 0, draws: 0 });
  const count = (mode, n, times) => { if (!P.on) return; const r = row(); r.draws++; if (mode >= 4) r.triangles += (mode === 4 ? n / 3 : Math.max(0, n - 2)) * times; };
  G.drawElements = function (m, n, t, o) { count(m, n, 1); if (!P.dry) return own.drawElements.call(this, m, n, t, o); };
  G.drawArrays = function (m, f, n) { count(m, n, 1); if (!P.dry) return own.drawArrays.call(this, m, f, n); };
  G.drawElementsInstanced = function (m, n, t, o, k) { count(m, n, k); if (!P.dry) return own.drawElementsInstanced.call(this, m, n, t, o, k); };
  G.drawArraysInstanced = function (m, f, n, k) { count(m, n, k); if (!P.dry) return own.drawArraysInstanced.call(this, m, f, n, k); };

  // memory: textures by size and format, buffers by bytes
  const state = new WeakMap(), of = (g) => { let s = state.get(g); if (!s) state.set(g, (s = { unit: 0, tex: new Map(), buf: new Map(), size: new Map() })); return s; };
  G.activeTexture = function (u) { of(this).unit = u; return own.activeTexture.call(this, u); };
  G.bindTexture = function (k, t) { const s = of(this); s.tex.set(`${s.unit}/${k}`, t); return own.bindTexture.call(this, k, t); };
  const each = (g, f) => ({ [g.RGBA32F]: 16, [g.RGBA16F]: 8, [g.R8]: 1, [g.ALPHA]: 1, [g.LUMINANCE]: 1, [g.RG8]: 2, [g.DEPTH_COMPONENT16]: 2, [g.R32F]: 4, [g.R16F]: 2 })[f] ?? 4;
  const set = (g, k, bytes, more) => { const s = of(g), face = k >= 0x8515 && k <= 0x851a, t = s.tex.get(`${s.unit}/${face ? 0x8513 : k}`); if (!t) return; const old = s.size.get(t) ?? 0, now = more || face ? old + bytes : bytes; s.size.set(t, now); P.textures += now - old; };
  G.texImage2D = function (...a) { const [k, level, f] = a, b = a.length > 6 ? a : null, src = a[5]; if (level === 0) set(this, k, (b ? a[3] * a[4] : (src?.width ?? src?.videoWidth ?? 0) * (src?.height ?? 0)) * each(this, f), false); return own.texImage2D.apply(this, a); };
  G.texStorage2D = function (k, l, f, w, h) { set(this, k, w * h * each(this, f) * (l > 1 ? 1.33 : 1), false); return own.texStorage2D.call(this, k, l, f, w, h); };
  G.texImage3D = function (...a) { if (a[1] === 0) set(this, a[0], a[3] * a[4] * a[5] * each(this, a[2]), false); return own.texImage3D.apply(this, a); };
  G.texStorage3D = function (k, l, f, w, h, d) { set(this, k, w * h * d * each(this, f) * (l > 1 ? 1.33 : 1), false); return own.texStorage3D.call(this, k, l, f, w, h, d); };
  G.generateMipmap = function (k) { const s = of(this), t = s.tex.get(`${s.unit}/${k}`), b = s.size.get(t); if (b && !t.mips) { t.mips = true; s.size.set(t, b * 1.33); P.textures += b * 0.33; } if (P.on) (P.rows[label + ' (mips)'] ??= { triangles: 0, draws: 0 }).draws++; return own.generateMipmap.call(this, k); };
  G.deleteTexture = function (t) { const s = of(this); P.textures -= s.size.get(t) ?? 0; s.size.delete(t); return own.deleteTexture.call(this, t); };
  G.bindBuffer = function (k, b) { of(this).buf.set(k, b); return own.bindBuffer.call(this, k, b); };
  G.bufferData = function (...a) { const s = of(this), b = s.buf.get(a[0]) ?? (a[0] === this.ELEMENT_ARRAY_BUFFER ? this.getParameter(this.ELEMENT_ARRAY_BUFFER_BINDING) : null), n = typeof a[1] === 'number' ? a[1] : a[1]?.byteLength ?? 0; if (b) { P.buffers += n - (s.size.get(b) ?? 0); s.size.set(b, n); } return own.bufferData.apply(this, a); };
  G.deleteBuffer = function (b) { const s = of(this); P.buffers -= s.size.get(b) ?? 0; s.size.delete(b); return own.deleteBuffer.call(this, b); };

  // time of the chip: one question after the other, never two at once; the answers come some pictures later
  const ask = () => { if (!ext || !P.on) return; const q = pool.pop() ?? gl.createQuery(); gl.beginQuery(ext.TIME_ELAPSED_EXT, q); open = { q, label }; };
  const end = () => { if (!open) return; gl.endQuery(ext.TIME_ELAPSED_EXT); waiting.push(open); open = null; };
  const collect = () => { while (waiting.length && gl.getQueryParameter(waiting[0].q, gl.QUERY_RESULT_AVAILABLE)) { const { q, label: l } = waiting.shift(); if (!gl.getParameter(ext.GPU_DISJOINT_EXT)) P.ms[l] = (P.ms[l] ?? 0) + gl.getQueryParameter(q, gl.QUERY_RESULT) / 1e6; pool.push(q); } };
  const pass = P.pass = (name, f) => { if (!P.on) return f(); end(); stack.push(label); label = name; ask(); try { return f(); } finally { end(); label = stack.pop(); ask(); } };
  /** Parts inside our own layer: from now on until the next mark. */
  P.mark = (name) => { if (!P.on || label === name) return; end(); label = name; ask(); };

  let done = false;
  P.hook = () => {
    const map = window.atlas?.map; if (!map || done) return !!map; done = true;
    const painter = map.painter; gl = painter.context.gl; ext = gl.getExtension('EXT_disjoint_timer_query_webgl2'); P.timer = !!ext;
    const render = painter.render; painter.render = function (...a) { if (!P.on) return render.apply(this, a); P.frames++; label = 'other'; ask(); try { return render.apply(this, a); } finally { end(); if (ext) collect(); } };
    const one = painter.renderLayer; painter.renderLayer = function (p, tiles, layer, coords, c) { return pass(`${c.isRenderingToTexture ? 'ground picture: ' : c.currentPass === 'offscreen' ? 'before: ' : ''}${layer.id}`, () => one.call(this, p, tiles, layer, coords, c)); };
    const bind = painter.bindRTT; P.painted = 0; if (bind) painter.bindRTT = function (...a) { P.painted++; return bind.apply(this, a); }; // one ground picture painted again
    const rtt = Object.getPrototypeOf(painter.renderToTexture ?? {}), differs = rtt?._textureDifference;
    P.reasons = {}; if (differs) rtt._textureDifference = function (...a) { const d = differs.apply(this, a); if (P.on && d !== 'none') P.reasons[d] = (P.reasons[d] ?? 0) + 1; return d; };
    return true;
  };
  /** The parts of the living town, once it is there. Its methods are wrapped from outside, so any published build can be measured. */
  const parts = () => {
    const town = window.atlasTowns?.deep; if (!town || town.probed) return; town.probed = true;
    for (const [f, name] of Object.entries({ castShadows: 'shadow', meshes: 'houses', drawThings: 'trees and things', pack: 'sorting things' })) if (typeof town[f] === 'function') { const own = town[f]; town[f] = function (...a) { return pass(`${label.replace(/^(before: )?towns-deep$/, 'town')}: ${name}`, () => own.apply(this, a)); }; }
  };
  P.start = () => { P.hook(); parts(); P.frames = 0; P.rows = {}; P.ms = {}; P.reasons = {}; P.painted = 0; P.on = true; };
  P.stop = () => {
    P.on = false; const f = P.frames || 1, stacks = window.atlas.map.painter.renderToTexture;
    const list = Object.entries(P.rows).map(([name, r]) => ({ name, ms: P.ms[name] === undefined ? undefined : +(P.ms[name] / f).toFixed(2), triangles: Math.round(r.triangles / f), draws: +(r.draws / f).toFixed(1) }));
    for (const [name, ms] of Object.entries(P.ms)) if (!P.rows[name]) list.push({ name, ms: +(ms / f).toFixed(2), triangles: 0, draws: 0 });
    list.sort((a, b) => (b.ms ?? 0) - (a.ms ?? 0) || b.triangles - a.triangles);
    return { frames: P.frames, groundPictures: +((P.painted ?? 0) / f).toFixed(2), reasons: P.reasons, timer: P.timer, chipMs: P.timer ? +(Object.values(P.ms).reduce((a, b) => a + b, 0) / f).toFixed(1) : null, triangles: list.reduce((a, r) => a + r.triangles, 0), draws: Math.round(list.reduce((a, r) => a + r.draws, 0)), textureMB: Math.round(P.textures / 1e6), bufferMB: Math.round(P.buffers / 1e6), stacks: stacks?._stacks?.map((s) => s.join(' ')) ?? [], landTiles: stacks?._renderableTiles?.length ?? 0, passes: list };
  };
})();
