/* 2AM LOGIC // pdks - Precision Web Instrument Controller
 * Zero external runtime dependencies. Consumes site/data/pdk_instrument.json.
 */

(function () {
  "use strict";

  const COLORS = {
    night950: "#0b0e13",
    night900: "#10141b",
    night800: "#161b24",
    night700: "#232a36",
    fog400: "#8d97a5",
    fog200: "#c6cdd6",
    white: "#ffffff",
    orange: "#ffa028",
    orangeDim: "#cc7d1a",
    cyan: "#3ee0e8",
    cyanDim: "#2aa8b0",
    red: "#ff4d4d",
  };

  const state = {
    data: null,
    mode: "tracer", // 'tracer' | 'matrix' | 'beol'
    subMode: "idvg", // 'idvg' | 'idvd' | 'gmid' | 'hbt'
    chA: "asap7:nmos_rvt",
    chB: "sky130:nfet_01v8",
    xNorm: false, // false = Volts, true = V / VDD
    yNorm: true, // true = Id / Weff (or per fin), false = raw A
    vdsRegime: "sat", // 'sat' | 'lin' | 'both'
    gmidRightPlot: "gain", // 'gain' (gm/gds) | 'jd' (Id/W)
    hbtRightPlot: "ft", // 'ft' | 'icvce'
    // gm/Id Sizing Workbench state
    sizeChan: "A",
    targetGmId: 15.0,
    sizeBy: "gm", // 'gm' (mS) | 'id' (uA)
    targetGmMs: 2.0,
    targetIdUa: 120.0,
    targetMult: 1,
    // Mode 02 Audit Matrix state
    matrixTab: "domain", // 'domain' | 'receipts' | 'ledger'
    auditPdk: "all",
    auditKind: "all",
    auditQuery: "",
    devFilter: "all", // 'all' | 'upstream' | pdk_id
    // Mode 03 BEOL & Rosetta state
    beolPdk: "ihp-sg13g2",
    beolLayerIdx: 1,
    beolScale: "inst", // 'inst' | 'phys'
    wireLenUm: 250,
    wireWidthUm: 0.20,
    wireSegs: 16,
    wireRsOhm: 100,
    wireClFf: 5.0,
    wireCplPfm: 180,
    wireRshOverride: 50.0,
    rosettaPdk: "sky130",
    rosettaDeckKind: "inverter", // 'inverter' | 'mismatch' | 'noise'
  };

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/\u2014/g, "-")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function fmtEng(v, unit, digits = 3) {
    if (v == null || Number.isNaN(v)) return "GAP";
    if (v === 0) return "0 " + unit;
    const abs = Math.abs(v);
    const prefixes = [
      [1e12, "T"],
      [1e9, "G"],
      [1e6, "M"],
      [1e3, "k"],
      [1, ""],
      [1e-3, "m"],
      [1e-6, "µ"],
      [1e-9, "n"],
      [1e-12, "p"],
      [1e-15, "f"],
      [1e-18, "a"],
    ];
    for (const [scale, pfx] of prefixes) {
      if (abs >= scale * 0.999) {
        const mantissa = Number((v / scale).toPrecision(digits));
        return mantissa + " " + pfx + unit;
      }
    }
    return v.toExponential(2) + " " + unit;
  }

  function fmtNum(v, digits = 4) {
    if (v == null || Number.isNaN(v)) return "--";
    if (v === 0) return "0";
    const a = Math.abs(v);
    if (a >= 1e4 || a < 1e-3) return v.toExponential(2);
    return Number(v.toPrecision(digits)).toString();
  }

  function interp(xs, ys, x) {
    if (!xs || !xs.length) return null;
    if (x <= xs[0]) return ys[0];
    if (x >= xs[xs.length - 1]) return ys[ys.length - 1];
    for (let i = 1; i < xs.length; i++) {
      if (xs[i] >= x) {
        const dx = xs[i] - xs[i - 1];
        const t = dx === 0 ? 0 : (x - xs[i - 1]) / dx;
        return ys[i - 1] + t * (ys[i] - ys[i - 1]);
      }
    }
    return ys[ys.length - 1];
  }

  function interpByMonotonicKey(keys, vals, target) {
    // keys may be descending (like gm/Id vs Vg) - sort ascending copy
    const pairs = [];
    for (let i = 0; i < keys.length; i++) {
      if (keys[i] != null && vals[i] != null) pairs.push([keys[i], vals[i]]);
    }
    if (!pairs.length) return null;
    pairs.sort((a, b) => a[0] - b[0]);
    const xs = pairs.map((p) => p[0]);
    const ys = pairs.map((p) => p[1]);
    return interp(xs, ys, target);
  }

  function getDevice(id) {
    return state.data.devices.find((d) => d.id === id) || state.data.devices[0];
  }

  function getPdk(id) {
    return state.data.pdks.find((p) => p.id === id) || state.data.pdks[0];
  }

  function pillHtml(kind, label) {
    const k = (kind || "").toLowerCase();
    const text = label || (k === "known-deviation" ? "DEV" : k.toUpperCase());
    if (k === "known-deviation" || k === "dev") {
      return `<span class="pill pill-dev">${esc(text)}</span>`;
    }
    if (k === "published") return `<span class="pill pill-published">${esc(text)}</span>`;
    if (k === "measured") return `<span class="pill pill-measured">${esc(text)}</span>`;
    if (k === "bound") return `<span class="pill pill-bound">${esc(text)}</span>`;
    if (k === "gap") return `<span class="pill pill-gap">${esc(text)}</span>`;
    return `<span class="pill pill-derived">${esc(text)}</span>`;
  }

  function copyText(text, btn) {
    navigator.clipboard.writeText(text).then(() => {
      const orig = btn.textContent;
      btn.textContent = "COPIED";
      setTimeout(() => {
        btn.textContent = orig;
      }, 1100);
    });
  }

  /* ------------------------------------------------------------------------
   * Tektronix 576 SVG Oscilloscope Graticule Renderer
   * ---------------------------------------------------------------------- */
  function isMobileScope() {
    return typeof window !== "undefined" && window.innerWidth <= 680;
  }

  function buildGraticuleSvg(opts) {
    const W = opts.width || 620;
    const H = opts.height || 360;
    const narrow = W <= 480;
    const pad = {
      l: opts.padL != null ? opts.padL : narrow ? 76 : 94,
      r: opts.rightAxis ? (narrow ? 86 : 108) : narrow ? 16 : 22,
      t: narrow ? 18 : 22,
      b: narrow ? 38 : 44,
    };
    const tickFs = narrow ? 8.5 : 10;
    const titleFs = narrow ? 9 : 10.5;
    const pw = W - pad.l - pad.r;
    const ph = H - pad.t - pad.b;
    const xMin = opts.xMin;
    const xMax = opts.xMax;
    const yMin = opts.yMin;
    const yMax = opts.yMax;

    const mapX = (x) => pad.l + ((x - xMin) / (xMax - xMin || 1)) * pw;
    const mapY = (y) => pad.t + ph - ((y - yMin) / (yMax - yMin || 1)) * ph;

    const parts = [
      `<svg class="scope-svg" viewBox="0 0 ${W} ${H}" data-xmin="${xMin}" data-xmax="${xMax}" data-padl="${pad.l}" data-pw="${pw}" data-padt="${pad.t}" data-ph="${ph}">`,
      `<defs>
        <filter id="glowA" x="-15%" y="-15%" width="130%" height="130%">
          <feGaussianBlur stdDeviation="1.8" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
        <filter id="glowB" x="-15%" y="-15%" width="130%" height="130%">
          <feGaussianBlur stdDeviation="1.8" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
        <clipPath id="${opts.clipId || "clipScope"}">
          <rect x="${pad.l}" y="${pad.t}" width="${pw}" height="${ph}"/>
        </clipPath>
      </defs>`,
      `<rect x="${pad.l}" y="${pad.t}" width="${pw}" height="${ph}" fill="${COLORS.night900}" stroke="${COLORS.night700}" stroke-width="1"/>`,
    ];

    // X grid & ticks
    const xTickY = pad.t + ph + (narrow ? 15 : 17);
    for (const xt of opts.xTicks) {
      const px = mapX(xt.v);
      if (px < pad.l - 1 || px > pad.l + pw + 1) continue;
      parts.push(
        `<line x1="${px.toFixed(1)}" y1="${pad.t}" x2="${px.toFixed(1)}" y2="${pad.t + ph}" stroke="${COLORS.night700}" stroke-width="0.75" stroke-dasharray="2,3"/>`,
        `<text x="${px.toFixed(1)}" y="${xTickY.toFixed(1)}" text-anchor="middle" fill="${COLORS.fog400}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="${tickFs}">${esc(xt.label)}</text>`
      );
    }

    // Y grid & ticks
    const yTickX = pad.l - (narrow ? 7 : 8);
    for (const yt of opts.yTicks) {
      const py = mapY(yt.v);
      if (py < pad.t - 1 || py > pad.t + ph + 1) continue;
      const stroke = yt.highlight ? COLORS.cyanDim : COLORS.night700;
      parts.push(
        `<line x1="${pad.l}" y1="${py.toFixed(1)}" x2="${pad.l + pw}" y2="${py.toFixed(1)}" stroke="${stroke}" stroke-width="0.75" stroke-dasharray="2,3"/>`,
        `<text x="${yTickX.toFixed(1)}" y="${(py + 3.2).toFixed(1)}" text-anchor="end" fill="${COLORS.fog400}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="${tickFs}">${esc(yt.label)}</text>`
      );
    }

    // Tektronix 576 center graticule minor ticks
    const cx = pad.l + pw / 2;
    const cy = pad.t + ph / 2;
    parts.push(
      `<line x1="${cx.toFixed(1)}" y1="${pad.t}" x2="${cx.toFixed(1)}" y2="${pad.t + ph}" stroke="${COLORS.night700}" stroke-width="0.9"/>`,
      `<line x1="${pad.l}" y1="${cy.toFixed(1)}" x2="${pad.l + pw}" y2="${cy.toFixed(1)}" stroke="${COLORS.night700}" stroke-width="0.9"/>`
    );
    for (let i = 1; i < 40; i++) {
      const tx = pad.l + (pw * i) / 40;
      parts.push(`<line x1="${tx.toFixed(1)}" y1="${(cy - 2.5).toFixed(1)}" x2="${tx.toFixed(1)}" y2="${(cy + 2.5).toFixed(1)}" stroke="${COLORS.night700}" stroke-width="0.7"/>`);
    }
    for (let i = 1; i < 32; i++) {
      const ty = pad.t + (ph * i) / 32;
      parts.push(`<line x1="${(cx - 2.5).toFixed(1)}" y1="${ty.toFixed(1)}" x2="${(cx + 2.5).toFixed(1)}" y2="${ty.toFixed(1)}" stroke="${COLORS.night700}" stroke-width="0.7"/>`);
    }

    // Right Y-axis ticks (if dual-axis)
    if (opts.rightAxis) {
      const rMin = opts.rightAxis.yMin;
      const rMax = opts.rightAxis.yMax;
      const mapRY = (y) => pad.t + ph - ((y - rMin) / (rMax - rMin || 1)) * ph;
      const rTickFs = narrow ? 8 : 9.5;
      const rTickX = pad.l + pw + (narrow ? 6 : 8);
      for (const rt of opts.rightAxis.ticks) {
        const py = mapRY(rt.v);
        parts.push(
          `<text x="${rTickX.toFixed(1)}" y="${(py + 2.4).toFixed(1)}" text-anchor="start" fill="${COLORS.fog400}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="${rTickFs}">${esc(rt.label)}</text>`
        );
      }
      const rxTitle = narrow ? W - 6 : W - 9;
      parts.push(
        `<text x="${rxTitle}" y="${(pad.t + ph / 2).toFixed(1)}" text-anchor="middle" transform="rotate(90 ${rxTitle} ${(pad.t + ph / 2).toFixed(1)})" fill="${COLORS.fog400}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="${narrow ? 8.5 : 10}">${esc(opts.rightAxis.title)}</text>`
      );
    }

    // Axis titles
    const lxTitle = narrow ? 11 : 14;
    parts.push(
      `<text x="${(pad.l + pw / 2).toFixed(1)}" y="${H - 4}" text-anchor="middle" fill="${COLORS.fog200}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="${titleFs}">${esc(opts.xTitle)}</text>`,
      `<text x="${lxTitle}" y="${(pad.t + ph / 2).toFixed(1)}" text-anchor="middle" transform="rotate(-90 ${lxTitle} ${(pad.t + ph / 2).toFixed(1)})" fill="${COLORS.fog200}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="${titleFs}">${esc(opts.yTitle)}</text>`
    );

    // Clipped traces & markers
    parts.push(`<g clip-path="url(#${opts.clipId || "clipScope"})">`);
    for (const tr of opts.traces || []) {
      const useRight = tr.rightAxis && opts.rightAxis;
      const rMin = useRight ? opts.rightAxis.yMin : yMin;
      const rMax = useRight ? opts.rightAxis.yMax : yMax;
      const my = (y) => pad.t + ph - ((y - rMin) / (rMax - rMin || 1)) * ph;

      const pts = [];
      for (let i = 0; i < tr.xs.length; i++) {
        const xv = tr.xs[i];
        const yv = tr.ys[i];
        if (xv == null || yv == null || Number.isNaN(xv) || Number.isNaN(yv) || !Number.isFinite(yv)) continue;
        pts.push(`${mapX(xv).toFixed(1)},${my(yv).toFixed(1)}`);
      }
      if (pts.length > 1) {
        const dash = tr.dash ? ` stroke-dasharray="${tr.dash}"` : "";
        const filt = tr.glow ? ` filter="url(#${tr.glow})"` : "";
        const op = tr.opacity ? ` stroke-opacity="${tr.opacity}"` : "";
        parts.push(
          `<polyline fill="none" stroke="${tr.color}" stroke-width="${tr.width || 2}"${dash}${filt}${op} points="${pts.join(" ")}"/>`
        );
      }
    }

    // Vertical reference lines (e.g., Vt or target gm/Id cursor)
    for (const vl of opts.vLines || []) {
      const px = mapX(vl.x);
      if (px >= pad.l && px <= pad.l + pw) {
        parts.push(
          `<line x1="${px.toFixed(1)}" y1="${pad.t}" x2="${px.toFixed(1)}" y2="${pad.t + ph}" stroke="${vl.color}" stroke-width="${vl.width || 1.2}" stroke-dasharray="${vl.dash || "3,3"}"/>`
        );
        if (vl.label) {
          const alignLeft = vl.anchor === "end" || px > pad.l + pw * 0.72;
          const lx = alignLeft ? px - 5 : px + 5;
          const anchor = alignLeft ? "end" : "start";
          parts.push(
            `<text x="${lx.toFixed(1)}" y="${pad.t + (vl.yOffset || 13)}" text-anchor="${anchor}" paint-order="stroke" stroke="${COLORS.night900}" stroke-width="2.5" stroke-linejoin="round" fill="${vl.color}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5" font-weight="700">${esc(vl.label)}</text>`
          );
        }
      }
    }

    // Discrete silicon / spec reference markers
    for (const mk of opts.markers || []) {
      const px = mapX(mk.x);
      const py = mapY(mk.y);
      parts.push(
        `<rect x="${(px - 3).toFixed(1)}" y="${(py - 3).toFixed(1)}" width="6" height="6" transform="rotate(45 ${px.toFixed(1)} ${py.toFixed(1)})" fill="${COLORS.night950}" stroke="${mk.color}" stroke-width="1.6"/>`
      );
      if (mk.label) {
        const alignLeft = mk.anchor === "end" || px > pad.l + pw * 0.65;
        const lx = alignLeft ? px - 8 : px + 8;
        const ly = py + (mk.dy != null ? mk.dy : -5);
        const anchor = alignLeft ? "end" : "start";
        parts.push(
          `<text x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="${anchor}" paint-order="stroke" stroke="${COLORS.night900}" stroke-width="2.5" stroke-linejoin="round" fill="${mk.color}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9.5" font-weight="700">${esc(mk.label)}</text>`
        );
      }
    }
    parts.push(`</g>`);

    // Interactive cursor crosshair overlay
    parts.push(
      `<line class="cursor-vline" x1="${cx}" y1="${pad.t}" x2="${cx}" y2="${pad.t + ph}" stroke="${COLORS.fog200}" stroke-width="0.9" stroke-opacity="0" pointer-events="none"/>`,
      `</svg>`
    );
    return parts.join("");
  }

  function attachScopeCrosshair(svgEl, readoutEl, onSample) {
    if (!svgEl || !readoutEl) return;
    const vline = svgEl.querySelector(".cursor-vline");
    const xMin = parseFloat(svgEl.dataset.xmin);
    const xMax = parseFloat(svgEl.dataset.xmax);
    const padL = parseFloat(svgEl.dataset.padl);
    const pw = parseFloat(svgEl.dataset.pw);

    function handleMove(clientX) {
      const rect = svgEl.getBoundingClientRect();
      const scaleX = svgEl.viewBox.baseVal.width / rect.width;
      const svgX = (clientX - rect.left) * scaleX;
      const clampedPx = Math.max(padL, Math.min(padL + pw, svgX));
      const xVal = xMin + ((clampedPx - padL) / pw) * (xMax - xMin);
      if (vline) {
        vline.setAttribute("x1", clampedPx.toFixed(1));
        vline.setAttribute("x2", clampedPx.toFixed(1));
        vline.setAttribute("stroke-opacity", "0.55");
      }
      readoutEl.innerHTML = onSample(xVal);
    }

    svgEl.addEventListener("mousemove", (e) => handleMove(e.clientX));
    svgEl.addEventListener(
      "touchmove",
      (e) => {
        if (e.touches && e.touches[0]) handleMove(e.touches[0].clientX);
      },
      { passive: true }
    );
    svgEl.addEventListener("mouseleave", () => {
      if (vline) vline.setAttribute("stroke-opacity", "0");
    });
  }

  function attachScopeClick(svgEl, onPickX) {
    if (!svgEl) return;
    const xMin = parseFloat(svgEl.dataset.xmin);
    const xMax = parseFloat(svgEl.dataset.xmax);
    const padL = parseFloat(svgEl.dataset.padl);
    const pw = parseFloat(svgEl.dataset.pw);
    svgEl.addEventListener("click", (e) => {
      const rect = svgEl.getBoundingClientRect();
      const scaleX = svgEl.viewBox.baseVal.width / rect.width;
      const svgX = (e.clientX - rect.left) * scaleX;
      if (svgX < padL || svgX > padL + pw) return;
      const xVal = xMin + ((svgX - padL) / pw) * (xMax - xMin);
      onPickX(xVal);
    });
  }

  /* ------------------------------------------------------------------------
   * MODE 01: CURVE TRACER & gm/Id WORKBENCH
   * ---------------------------------------------------------------------- */
  function buildDeviceOptionsHtml(selectedId) {
    return state.data.pdks
      .map((p) => {
        const devs = state.data.devices.filter((d) => d.pdk === p.id);
        const opts = devs
          .map(
            (d) =>
              `<option value="${esc(d.id)}"${d.id === selectedId ? " selected" : ""}>${esc(d.label)} · ${esc(d.geom_label)} (VDD=${d.vdd}V)</option>`
          )
          .join("");
        return `<optgroup label="${esc(p.label)} · ${esc(p.models)}">${opts}</optgroup>`;
      })
      .join("");
  }

  function renderChannelMetrics(dev) {
    const m = dev.metrics;
    return `
      <div class="metric-cell"><span class="metric-k">|Vt|</span><span class="metric-v">${fmtNum(m.vt_lin_v, 3)} V</span></div>
      <div class="metric-cell"><span class="metric-k">SS</span><span class="metric-v">${fmtNum(m.ss_mv_dec, 3)} mV/d</span></div>
      <div class="metric-cell"><span class="metric-k">Idsat</span><span class="metric-v">${fmtNum(m.idsat_norm, 3)} ${esc(dev.norm_unit)}</span></div>
      <div class="metric-cell"><span class="metric-k">Ioff</span><span class="metric-v">${fmtEng(m.ioff_pA_norm * 1e-12, "A/" + dev.norm_kind, 3)}</span></div>
      <div class="metric-cell"><span class="metric-k">Peak fT</span><span class="metric-v">${fmtNum(m.peak_ft_ghz, 3)} GHz</span></div>
    `;
  }

  function linearTicks(min, max, count = 6, unit = "") {
    const out = [];
    for (let i = 0; i <= count; i++) {
      const v = min + ((max - min) * i) / count;
      out.push({ v, label: Number(v.toPrecision(3)) + unit });
    }
    return out;
  }

  function renderIdVgSubmode(container) {
    const devA = getDevice(state.chA);
    const devB = getDevice(state.chB);
    const xMax = state.xNorm ? 1.0 : Math.max(devA.vdd, devB.vdd);
    const scaleA = state.yNorm ? devA.w_eff_um : 1.0;
    const scaleB = state.yNorm ? devB.w_eff_um : 1.0;
    const yUnit = state.yNorm ? "A/µm" : "A";

    const logMin = state.yNorm ? -13 : -14;
    const logMax = state.yNorm ? -2 : -2;

    const mapXs = (dev) => dev.id_vg.vg.map((v) => (state.xNorm ? v / dev.vdd : v));
    const mapLogY = (arr, sc) => arr.map((i) => (i > 0 ? Math.log10(i / sc) : logMin));

    const linMax = Math.max(
      ...devA.id_vg.id_sat_a.map((i) => i / scaleA),
      ...devB.id_vg.id_sat_a.map((i) => i / scaleB)
    ) * 1.08;

    const traces = [];
    const pushDevTraces = (dev, sc, color, glow) => {
      const xs = mapXs(dev);
      if (state.vdsRegime === "sat" || state.vdsRegime === "both") {
        traces.push({ xs, ys: mapLogY(dev.id_vg.id_sat_a, sc), color, width: 2.3, glow });
        traces.push({
          xs,
          ys: dev.id_vg.id_sat_a.map((i) => i / sc),
          color,
          width: 1.5,
          dash: "5,3",
          rightAxis: true,
        });
      }
      if (state.vdsRegime === "lin" || state.vdsRegime === "both") {
        traces.push({
          xs,
          ys: mapLogY(dev.id_vg.id_lin_a, sc),
          color,
          width: state.vdsRegime === "both" ? 1.3 : 2.2,
          dash: state.vdsRegime === "both" ? "2,2" : "",
          opacity: state.vdsRegime === "both" ? "0.8" : "1",
        });
        if (state.vdsRegime === "lin") {
          traces.push({
            xs,
            ys: dev.id_vg.id_lin_a.map((i) => i / sc),
            color,
            width: 1.5,
            dash: "5,3",
            rightAxis: true,
          });
        }
      }
    };

    pushDevTraces(devA, scaleA, COLORS.orange, "glowA");
    pushDevTraces(devB, scaleB, COLORS.cyan, "glowB");

    // Silicon wafer reference markers when IHP SG13G2 or TR-1um is selected
    const markers = [];
    for (const [dev, sc, col] of [
      [devA, scaleA, COLORS.orange],
      [devB, scaleB, COLORS.cyan],
    ]) {
      if (dev.silicon_ref && dev.silicon_ref.vg) {
        const r = dev.silicon_ref;
        const arr = state.vdsRegime === "lin" ? r.id_lin_a : r.id_sat_a;
        for (let i = 0; i < r.vg.length; i += 2) {
          if (arr[i] > 0) {
            markers.push({
              x: state.xNorm ? r.vg[i] / dev.vdd : r.vg[i],
              y: Math.log10(arr[i] / sc),
              color: col,
              label: i === Math.floor(r.vg.length / 2) ? "IC-CAP 300K Si" : "",
            });
          }
        }
      } else if (dev.silicon_ref && dev.silicon_ref.points) {
        dev.silicon_ref.points.forEach((pt, idx) => {
          markers.push({
            x: state.xNorm ? pt.vg / dev.vdd : pt.vg,
            y: Math.log10(pt.silicon_a / sc),
            color: col,
            label: idx === 0 ? "Table I-2-7 Si" : "",
          });
        });
      }
    }

    const vtA = state.xNorm ? devA.metrics.vt_lin_v / devA.vdd : devA.metrics.vt_lin_v;
    const vtB = state.xNorm ? devB.metrics.vt_lin_v / devB.vdd : devB.metrics.vt_lin_v;

    const yTicks = [];
    for (let e = logMin + 1; e <= logMax; e += 2) {
      yTicks.push({ v: e, label: `10^${e}` });
    }

    const rTicks = [];
    for (let i = 0; i <= 4; i++) {
      const v = (linMax * i) / 4;
      rTicks.push({ v, label: fmtEng(v, yUnit, 2) });
    }

    const mob = isMobileScope();
    const svgHtml = buildGraticuleSvg({
      width: mob ? 380 : 1160,
      height: mob ? 255 : 350,
      clipId: "clipIdVg",
      xMin: 0,
      xMax,
      yMin: logMin,
      yMax: logMax,
      xTicks: linearTicks(0, xMax, mob ? 4 : 5, state.xNorm ? "" : " V"),
      yTicks,
      rightAxis: {
        yMin: 0,
        yMax: linMax,
        ticks: rTicks,
        title: mob ? `Lin Id (${yUnit})` : `Linear Id (${yUnit}, dashed)`,
      },
      xTitle: state.xNorm ? "Normalized Gate Drive |Vgs| / VDD" : "Gate-Source Voltage |Vgs| (V)",
      yTitle: mob ? `log10 Id (${yUnit})` : `Subthreshold log10 Id (${yUnit}, solid)`,
      traces,
      markers,
      vLines: [
        { x: vtA, color: COLORS.orangeDim, label: `Vt(A) ${fmtNum(devA.metrics.vt_lin_v, 3)}V`, yOffset: 14 },
        { x: vtB, color: COLORS.cyanDim, label: `Vt(B) ${fmtNum(devB.metrics.vt_lin_v, 3)}V`, yOffset: 27 },
      ],
    });

    container.innerHTML = `
      <div class="crt-bezel">
        <div class="crt-topline">
          <div class="seg-group">
            <button type="button" class="seg-btn ${state.vdsRegime === "sat" ? "is-active" : ""}" data-act="vds" data-val="sat">|Vds| = VDD (SAT)</button>
            <button type="button" class="seg-btn ${state.vdsRegime === "lin" ? "is-active" : ""}" data-act="vds" data-val="lin">|Vds| = Vlin (50–100mV)</button>
            <button type="button" class="seg-btn ${state.vdsRegime === "both" ? "is-active" : ""}" data-act="vds" data-val="both">DIBL OVERLAY (SAT + LIN)</button>
            <button type="button" class="seg-btn is-cyan ${state.xNorm ? "is-active" : ""}" data-act="xnorm">${state.xNorm ? "X: |Vgs|/VDD" : "X: |Vgs| (V)"}</button>
            <button type="button" class="seg-btn is-cyan ${state.yNorm ? "is-active" : ""}" data-act="ynorm">${state.yNorm ? "Y: Id/Weff (A/µm)" : "Y: Raw Id (A)"}</button>
          </div>
          <div class="crt-readout" id="idvg-readout">
            SOLID log10(Id) · DASHED linear Id · ◇ Wafer Si · Hover graticule
          </div>
        </div>
        ${svgHtml}
      </div>
    `;

    const svgEl = container.querySelector(".scope-svg");
    const readoutEl = container.querySelector("#idvg-readout");
    attachScopeCrosshair(svgEl, readoutEl, (xv) => {
      const vgA = state.xNorm ? xv * devA.vdd : xv;
      const vgB = state.xNorm ? xv * devB.vdd : xv;
      const arrA = state.vdsRegime === "lin" ? devA.id_vg.id_lin_a : devA.id_vg.id_sat_a;
      const arrB = state.vdsRegime === "lin" ? devB.id_vg.id_lin_a : devB.id_vg.id_sat_a;
      const idA = vgA <= devA.vdd ? interp(devA.id_vg.vg, arrA, vgA) / scaleA : null;
      const idB = vgB <= devB.vdd ? interp(devB.id_vg.vg, arrB, vgB) / scaleB : null;
      const xLbl = state.xNorm ? `|Vgs|/VDD=${xv.toFixed(3)}` : `|Vgs|=${xv.toFixed(3)} V`;
      return (
        `<span>${xLbl}</span> · ` +
        `<span style="color:${COLORS.orange}">A (${esc(devA.name)}): ${idA != null ? fmtEng(idA, yUnit, 3) : "out of rail"} [SS=${fmtNum(devA.metrics.ss_mv_dec, 3)} mV/d]</span> · ` +
        `<span style="color:${COLORS.cyan}">B (${esc(devB.name)}): ${idB != null ? fmtEng(idB, yUnit, 3) : "out of rail"} [SS=${fmtNum(devB.metrics.ss_mv_dec, 3)} mV/d]</span>`
      );
    });
  }

  function renderIdVdSubmode(container) {
    const devA = getDevice(state.chA);
    const devB = getDevice(state.chB);
    const xMax = state.xNorm ? 1.0 : Math.max(devA.vdd, devB.vdd);
    const scaleA = state.yNorm ? devA.w_eff_um : 1.0;
    const scaleB = state.yNorm ? devB.w_eff_um : 1.0;
    const yUnit = state.yNorm ? "A/µm" : "A";

    let yMax = 0;
    const traces = [];
    const addFamily = (dev, sc, color, glow, dash) => {
      const xs = dev.id_vd.vd.map((v) => (state.xNorm ? v / dev.vdd : v));
      dev.id_vd.id_a.forEach((curve, idx) => {
        const ys = curve.map((i) => i / sc);
        yMax = Math.max(yMax, ...ys);
        traces.push({
          xs,
          ys,
          color,
          width: idx === dev.id_vd.id_a.length - 1 ? 2.4 : 1.4,
          glow: idx === dev.id_vd.id_a.length - 1 ? glow : "",
          dash,
          opacity: (0.48 + 0.13 * idx).toFixed(2),
        });
      });
    };
    addFamily(devA, scaleA, COLORS.orange, "glowA", "");
    addFamily(devB, scaleB, COLORS.cyan, "glowB", "5,3");
    yMax *= 1.08;

    const yTicks = [];
    for (let i = 0; i <= 5; i++) {
      const v = (yMax * i) / 5;
      yTicks.push({ v, label: fmtEng(v, yUnit, 2) });
    }

    const mob = isMobileScope();
    const svgHtml = buildGraticuleSvg({
      width: mob ? 380 : 1160,
      height: mob ? 245 : 350,
      padL: mob ? 76 : 94,
      clipId: "clipIdVd",
      xMin: 0,
      xMax,
      yMin: 0,
      yMax,
      xTicks: linearTicks(0, xMax, mob ? 4 : 5, state.xNorm ? "" : " V"),
      yTicks,
      xTitle: state.xNorm ? "Normalized Drain-Source Voltage |Vds| / VDD" : "Drain-Source Voltage |Vds| (V)",
      yTitle: mob ? `Id (${yUnit})` : `Drain Current Id (${yUnit})`,
      traces,
    });

    container.innerHTML = `
      <div class="crt-bezel">
        <div class="crt-topline">
          <div class="seg-group">
            <button type="button" class="seg-btn is-cyan ${state.xNorm ? "is-active" : ""}" data-act="xnorm">${state.xNorm ? "X: |Vds|/VDD" : "X: |Vds| (V)"}</button>
            <button type="button" class="seg-btn is-cyan ${state.yNorm ? "is-active" : ""}" data-act="ynorm">${state.yNorm ? "Y: Id/Weff (A/µm)" : "Y: Raw Id (A)"}</button>
          </div>
          <div class="crt-readout" id="idvd-readout">
            5-step Vgs staircase (28%, 46%, 64%, 82%, 100% VDD) · Solid = CH A · Dashed = CH B
          </div>
        </div>
        ${svgHtml}
      </div>
    `;

    attachScopeCrosshair(
      container.querySelector(".scope-svg"),
      container.querySelector("#idvd-readout"),
      (xv) => {
        const vdA = state.xNorm ? xv * devA.vdd : xv;
        const vdB = state.xNorm ? xv * devB.vdd : xv;
        const topA = devA.id_vd.id_a[devA.id_vd.id_a.length - 1];
        const topB = devB.id_vd.id_a[devB.id_vd.id_a.length - 1];
        const iA = vdA <= devA.vdd ? interp(devA.id_vd.vd, topA, vdA) / scaleA : null;
        const iB = vdB <= devB.vdd ? interp(devB.id_vd.vd, topB, vdB) / scaleB : null;
        const xLbl = state.xNorm ? `|Vds|/VDD=${xv.toFixed(3)}` : `|Vds|=${xv.toFixed(3)} V`;
        return (
          `<span>${xLbl}</span> · ` +
          `<span style="color:${COLORS.orange}">A @ Vgs=${devA.vdd}V: ${iA != null ? fmtEng(iA, yUnit, 3) : "out of rail"}</span> · ` +
          `<span style="color:${COLORS.cyan}">B @ Vgs=${devB.vdd}V: ${iB != null ? fmtEng(iB, yUnit, 3) : "out of rail"}</span>`
        );
      }
    );
  }

  function computeSizingSolution(dev) {
    const g = dev.gmid;
    const gmMin = Math.min(...g.gm_id);
    const gmMax = Math.max(...g.gm_id);
    const clampedGmId = Math.max(gmMin, Math.min(gmMax, state.targetGmId));

    const vgBias = interpByMonotonicKey(g.gm_id, g.vg, clampedGmId);
    const idRef = interpByMonotonicKey(g.gm_id, g.id_a, clampedGmId);
    const gmRef = interpByMonotonicKey(g.gm_id, g.gm_s, clampedGmId);
    const gdsRef = interpByMonotonicKey(g.gm_id, g.gds_s, clampedGmId);
    const cggRef = interpByMonotonicKey(g.gm_id, g.cgg_f, clampedGmId);
    const cgdRef = interpByMonotonicKey(g.gm_id, g.cgd_f, clampedGmId);
    const ftGhz = interpByMonotonicKey(g.gm_id, g.ft_ghz, clampedGmId);
    const av0 = gmRef / gdsRef;

    const wantIdA =
      state.sizeBy === "gm"
        ? (state.targetGmMs * 1e-3) / clampedGmId
        : state.targetIdUa * 1e-6;

    const mult = Math.max(1, Math.round(state.targetMult || 1));
    const scaleTotal = wantIdA / idRef;
    const scalePerFinger = scaleTotal / mult;

    let instLine = "";
    let geomSummary = "";
    let actualScale = scaleTotal;

    if (dev.sizing.mode === "stack") {
      // GT2N fixes the three-sheet geometry on the card. Parallel whole stacks.
      actualScale = Math.max(1, Math.round(scalePerFinger)) * mult;
      instLine = dev.sizing.deck_inst.replace("{mult}", String(actualScale));
      geomSummary = `${dev.geom_label} × M=${actualScale}`;
    } else if (dev.sizing.mode === "nfin") {
      const finsPerInst = Math.max(1, Math.round(scalePerFinger));
      const nfinParam = finsPerInst * dev.sizing.base_nfin;
      actualScale = finsPerInst * mult;
      instLine = dev.sizing.deck_inst.replace("{nfin}", String(nfinParam)) + (mult > 1 ? ` m=${mult}` : "");
      geomSummary = `${finsPerInst} fin${finsPerInst > 1 ? "s" : ""} × M=${mult} (nfin=${nfinParam})`;
    } else {
      const wPerInst = Math.max(0.15, scalePerFinger * dev.sizing.base_w_um);
      const wStr = Number(wPerInst.toPrecision(4)).toString();
      actualScale = (wPerInst / dev.sizing.base_w_um) * mult;
      instLine = dev.sizing.deck_inst
        .replace("{w_um}", wStr)
        .replace("{mult}", String(mult));
      geomSummary = `W=${wStr} µm × M=${mult} (L=${dev.l_um} µm)`;
    }

    const idOutA = idRef * actualScale;
    const gmOutS = gmRef * actualScale;
    const gdsOutS = gdsRef * actualScale;
    const roOhm = 1.0 / gdsOutS;
    const cggOutF = cggRef * actualScale;
    const cgdOutF = cgdRef * actualScale;

    const polSign = dev.polarity === "pmos" ? "-" : "";
    const vgSigned = polSign + Number(vgBias.toPrecision(4));
    const vdSigned = polSign + Number(g.vds_bias.toPrecision(4));
    const isPreOsdi = dev.sizing.deck_pre.startsWith("pre_osdi");

    const deck = [
      `* ${dev.pdk} ${dev.name} gm/Id=${clampedGmId.toFixed(2)} V^-1 bias & 10 MHz 2-port .ac deck`,
      `* Generated by https://pdks.2amlogic.com (ngspice 47 + OSDI)`,
      `* Sized geometry: ${geomSummary} | Target gm=${fmtEng(gmOutS, "S", 3)}, Id=${fmtEng(idOutA, "A", 3)}`,
      dev.sizing.deck_load,
      isPreOsdi ? "" : dev.sizing.deck_pre,
      `.temp ${dev.temp_c}`,
      `vg g 0 dc ${vgSigned} ac 1`,
      `vd d 0 dc ${vdSigned} ac 0`,
      instLine,
      `.control`,
      isPreOsdi ? dev.sizing.deck_pre : "",
      `op`,
      `let id_dc = abs(i(vd))`,
      `set ids = $&id_dc`,
      `ac lin 1 10e6 10e6`,
      `let gm_s = -real(i(vd))`,
      `let cgg_f = -imag(i(vg)) / (2 * 3.141592653589793 * 10e6)`,
      `let gmid = gm_s / $ids`,
      `let ft_ghz = gm_s / (2 * 3.141592653589793 * cgg_f) / 1e9`,
      `echo "RESULT Id_A=$ids gm_S=$&gm_s gm_Id=$&gmid Cgg_F=$&cgg_f fT_GHz=$&ft_ghz"`,
      `.endc`,
      `.end`,
    ]
      .filter((line) => line !== "")
      .join("\n");

    return {
      clampedGmId,
      vgBias,
      vdsBias: g.vds_bias,
      geomSummary,
      idOutA,
      gmOutS,
      roOhm,
      av0,
      avDb: 20 * Math.log10(Math.max(1e-3, av0)),
      cggOutF,
      cgdOutF,
      ftGhz,
      deck,
    };
  }

  function renderGmIdSubmode(container) {
    const devA = getDevice(state.chA);
    const devB = getDevice(state.chB);
    const activeDev = state.sizeChan === "A" ? devA : devB;
    const sol = computeSizingSolution(activeDev);

    const xMin = 2;
    const xMax = 34;

    const mob = isMobileScope();
    // Left Scope: log10(fT GHz) vs gm/Id
    const ftLogMin = -1.5;
    const ftLogMax = 3.05;
    const ftSvg = buildGraticuleSvg({
      width: mob ? 380 : 560,
      height: mob ? 235 : 330,
      clipId: "clipFt",
      xMin,
      xMax,
      yMin: ftLogMin,
      yMax: ftLogMax,
      xTicks: linearTicks(4, 32, 7, ""),
      yTicks: [
        { v: -1, label: "0.1G" },
        { v: 0, label: "1G" },
        { v: 1, label: "10G" },
        { v: 2, label: "100G" },
        { v: 3, label: "1THz" },
      ],
      xTitle: mob ? "gm / Id (V⁻¹) · click to set" : "gm / Id (V⁻¹) · click graticule to set target",
      yTitle: mob ? "fT = gm / 2πCgg (GHz)" : "Transit Frequency fT (GHz)",
      traces: [
        {
          xs: devA.gmid.gm_id,
          ys: devA.gmid.ft_ghz.map((f) => Math.log10(Math.max(0.01, f))),
          color: COLORS.orange,
          width: 2.3,
          glow: "glowA",
        },
        {
          xs: devB.gmid.gm_id,
          ys: devB.gmid.ft_ghz.map((f) => Math.log10(Math.max(0.01, f))),
          color: COLORS.cyan,
          width: 2.3,
          glow: "glowB",
        },
      ],
      vLines: [
        {
          x: sol.clampedGmId,
          color: COLORS.fog200,
          label: `gm/Id=${sol.clampedGmId.toFixed(1)}`,
          width: 1.3,
        },
      ],
    });

    // Right Scope: Intrinsic Gain gm/gds OR Current Density log10(Id/W)
    let rightSvg = "";
    if (state.gmidRightPlot === "gain") {
      const gainMax = Math.min(
        400,
        Math.max(...devA.gmid.gm_gds, ...devB.gmid.gm_gds) * 1.08
      );
      rightSvg = buildGraticuleSvg({
        width: mob ? 380 : 560,
        height: mob ? 235 : 330,
        clipId: "clipGain",
        xMin,
        xMax,
        yMin: 0,
        yMax: gainMax,
        xTicks: linearTicks(4, 32, 7, ""),
        yTicks: linearTicks(0, Math.round(gainMax), 5, ""),
        xTitle: mob ? "gm / Id (V⁻¹) · 10 MHz .ac" : "gm / Id (V⁻¹) · 10 MHz 2-port .ac Y-parameters",
        yTitle: mob ? "Av0 = gm / gds (V/V)" : "Intrinsic Gain Av0 = gm / gds (V/V)",
        traces: [
          { xs: devA.gmid.gm_id, ys: devA.gmid.gm_gds, color: COLORS.orange, width: 2.3, glow: "glowA" },
          { xs: devB.gmid.gm_id, ys: devB.gmid.gm_gds, color: COLORS.cyan, width: 2.3, glow: "glowB" },
        ],
        vLines: [{ x: sol.clampedGmId, color: COLORS.fog200, label: `Av0=${sol.av0.toFixed(1)}`, width: 1.3 }],
      });
    } else {
      rightSvg = buildGraticuleSvg({
        width: mob ? 380 : 560,
        height: mob ? 235 : 330,
        clipId: "clipJd",
        xMin,
        xMax,
        yMin: -4,
        yMax: 3,
        xTicks: linearTicks(4, 32, 7, ""),
        yTicks: [
          { v: -3, label: "1 nA" },
          { v: -1, label: "0.1 µA" },
          { v: 0, label: "1 µA" },
          { v: 1, label: "10 µA" },
          { v: 2, label: "100 µA" },
        ],
        xTitle: "gm / Id (V⁻¹)",
        yTitle: mob ? "log10(Id/W) (µA/µm)" : "Current Density log10(Id/W) (µA/µm)",
        traces: [
          {
            xs: devA.gmid.gm_id,
            ys: devA.gmid.id_norm_ua.map((v) => Math.log10(Math.max(1e-5, v))),
            color: COLORS.orange,
            width: 2.3,
            glow: "glowA",
          },
          {
            xs: devB.gmid.gm_id,
            ys: devB.gmid.id_norm_ua.map((v) => Math.log10(Math.max(1e-5, v))),
            color: COLORS.cyan,
            width: 2.3,
            glow: "glowB",
          },
        ],
        vLines: [{ x: sol.clampedGmId, color: COLORS.fog200, width: 1.3 }],
      });
    }

    container.innerHTML = `
      <div class="scope-stage two-col">
        <div class="crt-bezel">
          <div class="crt-topline">
            <span class="panel-title">fT · gm/Id BANDWIDTH FRONTIER</span>
            <span class="crt-readout" id="gmid-left-readout">fT = ${fmtNum(sol.ftGhz, 3)} GHz @ gm/Id = ${sol.clampedGmId.toFixed(1)} V⁻¹</span>
          </div>
          ${ftSvg}
        </div>
        <div class="crt-bezel">
          <div class="crt-topline">
            <div class="seg-group">
              <button type="button" class="seg-btn ${state.gmidRightPlot === "gain" ? "is-active" : ""}" data-act="gmid-right" data-val="gain">INTRINSIC GAIN (gm/gds)</button>
              <button type="button" class="seg-btn ${state.gmidRightPlot === "jd" ? "is-active" : ""}" data-act="gmid-right" data-val="jd">CURRENT DENSITY (Id/W)</button>
            </div>
            <span class="crt-readout" id="gmid-right-readout">Av0 = ${sol.av0.toFixed(1)} V/V (${sol.avDb.toFixed(1)} dB)</span>
          </div>
          ${rightSvg}
        </div>
      </div>

      <div class="workbench-grid">
        <div class="panel" style="background:var(--night-950);">
          <div class="panel-header">
            <span class="panel-title">ANALOG SIZING SYNTHESIZER</span>
            <div class="seg-group">
              <button type="button" class="seg-btn ${state.sizeChan === "A" ? "is-active" : ""}" data-act="size-chan" data-val="A">SIZE CH A</button>
              <button type="button" class="seg-btn is-cyan ${state.sizeChan === "B" ? "is-active" : ""}" data-act="size-chan" data-val="B">SIZE CH B</button>
            </div>
          </div>

          <div class="form-row">
            <label class="form-label" for="gmid-slider">
              <span>Target gm/Id (V⁻¹)</span>
              <strong>${sol.clampedGmId.toFixed(1)} V⁻¹</strong>
            </label>
            <input id="gmid-slider" type="range" min="3.5" max="29" step="0.2" value="${state.targetGmId}"/>
          </div>

          <div class="form-row">
            <div class="form-label">
              <span>Sizing Constraint</span>
              <div class="seg-group">
                <button type="button" class="seg-btn ${state.sizeBy === "gm" ? "is-active" : ""}" data-act="size-by" data-val="gm">TARGET gm (mS)</button>
                <button type="button" class="seg-btn ${state.sizeBy === "id" ? "is-active" : ""}" data-act="size-by" data-val="id">TARGET Id (µA)</button>
              </div>
            </div>
          </div>

          <div class="form-inline">
            <div class="form-row">
              <label class="form-label" for="size-target-input">
                <span>${state.sizeBy === "gm" ? "gm (mS)" : "Id (µA)"}</span>
              </label>
              <input id="size-target-input" type="number" min="0.01" step="any" value="${state.sizeBy === "gm" ? state.targetGmMs : state.targetIdUa}"/>
            </div>
            <div class="form-row">
              <label class="form-label" for="size-mult-input"><span>Parallel M</span></label>
              <input id="size-mult-input" type="number" min="1" max="256" step="1" value="${state.targetMult}"/>
            </div>
          </div>

          <div class="sized-results-grid">
            <div class="metric-cell"><span class="metric-k">Geometry</span><span class="metric-v" style="font-size:10.5px">${esc(sol.geomSummary)}</span></div>
            <div class="metric-cell"><span class="metric-k">|Vgs| / |Vds|</span><span class="metric-v">${sol.vgBias.toFixed(3)} / ${sol.vdsBias.toFixed(2)}V</span></div>
            <div class="metric-cell"><span class="metric-k">Bias Id</span><span class="metric-v">${fmtEng(sol.idOutA, "A", 3)}</span></div>
            <div class="metric-cell"><span class="metric-k">Achieved gm</span><span class="metric-v">${fmtEng(sol.gmOutS, "S", 3)}</span></div>
            <div class="metric-cell"><span class="metric-k">ro / Av0</span><span class="metric-v">${fmtEng(sol.roOhm, "Ω", 3)} · ${sol.avDb.toFixed(1)}dB</span></div>
            <div class="metric-cell"><span class="metric-k">Cgg / fT</span><span class="metric-v">${fmtEng(sol.cggOutF, "F", 3)} · ${fmtNum(sol.ftGhz, 3)}G</span></div>
          </div>
        </div>

        <div class="deck-box">
          <div class="deck-toolbar">
            <span>ZERO-LANDMINE NGSPICE BIAS DECK · ${esc(activeDev.id)}</span>
            <button type="button" class="copy-btn" id="copy-sized-deck">COPY .SP DECK</button>
          </div>
          <pre class="deck-pre" id="sized-deck-pre">${esc(sol.deck)}</pre>
        </div>
      </div>
    `;

    const svgs = container.querySelectorAll(".scope-svg");
    svgs.forEach((s) =>
      attachScopeClick(s, (xv) => {
        state.targetGmId = Math.max(3.5, Math.min(29, Number(xv.toFixed(1))));
        renderTracerMode();
      })
    );
    attachScopeCrosshair(svgs[0], container.querySelector("#gmid-left-readout"), (xv) => {
      const fA = interpByMonotonicKey(devA.gmid.gm_id, devA.gmid.ft_ghz, xv);
      const fB = interpByMonotonicKey(devB.gmid.gm_id, devB.gmid.ft_ghz, xv);
      return `gm/Id=${xv.toFixed(1)} V⁻¹ · <span style="color:${COLORS.orange}">fT(A)=${fmtNum(fA, 3)} GHz</span> · <span style="color:${COLORS.cyan}">fT(B)=${fmtNum(fB, 3)} GHz</span>`;
    });
    attachScopeCrosshair(svgs[1], container.querySelector("#gmid-right-readout"), (xv) => {
      if (state.gmidRightPlot === "gain") {
        const gA = interpByMonotonicKey(devA.gmid.gm_id, devA.gmid.gm_gds, xv);
        const gB = interpByMonotonicKey(devB.gmid.gm_id, devB.gmid.gm_gds, xv);
        return `gm/Id=${xv.toFixed(1)} V⁻¹ · <span style="color:${COLORS.orange}">Av0(A)=${fmtNum(gA, 3)}</span> · <span style="color:${COLORS.cyan}">Av0(B)=${fmtNum(gB, 3)}</span>`;
      }
      const jA = interpByMonotonicKey(devA.gmid.gm_id, devA.gmid.id_norm_ua, xv);
      const jB = interpByMonotonicKey(devB.gmid.gm_id, devB.gmid.id_norm_ua, xv);
      return `gm/Id=${xv.toFixed(1)} V⁻¹ · <span style="color:${COLORS.orange}">Jd(A)=${fmtNum(jA, 3)} ${esc(devA.norm_unit)}</span> · <span style="color:${COLORS.cyan}">Jd(B)=${fmtNum(jB, 3)} ${esc(devB.norm_unit)}</span>`;
    });

    const slider = container.querySelector("#gmid-slider");
    slider.addEventListener("input", () => {
      state.targetGmId = parseFloat(slider.value);
      renderGmIdSubmode(container);
    });
    const targetInp = container.querySelector("#size-target-input");
    targetInp.addEventListener("change", () => {
      const v = Math.max(0.001, parseFloat(targetInp.value) || 1);
      if (state.sizeBy === "gm") state.targetGmMs = v;
      else state.targetIdUa = v;
      renderGmIdSubmode(container);
    });
    const multInp = container.querySelector("#size-mult-input");
    multInp.addEventListener("change", () => {
      state.targetMult = Math.max(1, parseInt(multInp.value, 10) || 1);
      renderGmIdSubmode(container);
    });
    const copyBtn = container.querySelector("#copy-sized-deck");
    copyBtn.addEventListener("click", () => copyText(sol.deck, copyBtn));
  }

  function renderHbtSubmode(container) {
    const hbt = state.data.hbt;
    const sc = hbt.spec_checks;

    const mob = isMobileScope();
    // Left Scope: Gummel plot log10(Ic, Ib) + beta on right axis
    const gumSvg = buildGraticuleSvg({
      width: mob ? 380 : 560,
      height: mob ? 245 : 340,
      clipId: "clipGummel",
      xMin: 0.52,
      xMax: 1.05,
      yMin: -12,
      yMax: -1,
      xTicks: linearTicks(0.55, 1.05, 5, " V"),
      yTicks: [
        { v: -11, label: "10 pA" },
        { v: -9, label: "1 nA" },
        { v: -7, label: "100 nA" },
        { v: -5, label: "10 µA" },
        { v: -3, label: "1 mA" },
        { v: -1, label: "100 mA" },
      ],
      rightAxis: {
        yMin: 0,
        yMax: 900,
        ticks: [
          { v: 0, label: "0" },
          { v: 300, label: "300" },
          { v: 650, label: "650" },
          { v: 900, label: "900" },
        ],
        title: mob ? "DC Gain β = Ic/Ib" : "DC Current Gain β = Ic / Ib",
      },
      xTitle: mob ? "Vbe (V) · Nx=1, Vcb=0 V" : "Base-Emitter Voltage Vbe (V) · Nx=1, Vcb=0 V",
      yTitle: "log10(Ic, Ib) (A)",
      traces: [
        {
          xs: hbt.gummel.vbe,
          ys: hbt.gummel.ic_a.map((i) => Math.log10(i)),
          color: COLORS.orange,
          width: 2.3,
          glow: "glowA",
        },
        {
          xs: hbt.gummel.vbe,
          ys: hbt.gummel.ib_a.map((i) => Math.log10(i)),
          color: COLORS.cyan,
          width: 2.1,
          glow: "glowB",
        },
        {
          xs: hbt.gummel.vbe,
          ys: hbt.gummel.beta,
          color: COLORS.fog200,
          width: 1.5,
          dash: "4,3",
          rightAxis: true,
        },
      ],
      vLines: [
        {
          x: 0.7,
          color: COLORS.orangeDim,
          label: mob ? `0.7V: β=${sc.beta_0v7}` : `A.n/A.ai 0.7V: β=${sc.beta_0v7}, Ic=${sc.ic07_ua}µA`,
        },
      ],
    });

    // Right Scope: fT vs Ic (40 GHz |h21|, peaking at 353 GHz) OR Ic-Vce collector family
    let rightSvg = "";
    if (state.hbtRightPlot === "ft") {
      const logIc = hbt.ft_curve.ic_ma.map((i) => Math.log10(Math.max(1e-4, i)));
      rightSvg = buildGraticuleSvg({
        width: mob ? 380 : 560,
        height: mob ? 235 : 340,
        padL: mob ? 76 : 94,
        clipId: "clipHbtFt",
        xMin: -2.2,
        xMax: 1.6,
        yMin: 0,
        yMax: 400,
        xTicks: [
          { v: -2, label: "10 µA" },
          { v: -1, label: "0.1 mA" },
          { v: 0, label: "1 mA" },
          { v: 1, label: "10 mA" },
        ],
        yTicks: [
          { v: 0, label: "0" },
          { v: 100, label: "100G" },
          { v: 200, label: "200G" },
          { v: 300, label: "300G MIN", highlight: true },
          { v: 353, label: "353G PEAK" },
        ],
        xTitle: mob
          ? "Ic (Nx=4, Vce=1.2 V) · 40 GHz |h21|"
          : "Collector Current Ic (Nx=4, Vce=1.2 V) · Attachment A.s 40 GHz |h21|",
        yTitle: mob ? "fT (GHz)" : "Transit Frequency fT (GHz)",
        traces: [
          { xs: logIc, ys: hbt.ft_curve.ft_ghz, color: COLORS.cyan, width: 2.5, glow: "glowB" },
        ],
        markers: [
          {
            x: Math.log10(10.8),
            y: sc.peak_ft_ghz,
            color: COLORS.orange,
            label: `PEAK ${sc.peak_ft_ghz} GHz @ 10.8 mA`,
            anchor: "end",
          },
        ],
      });
    } else {
      const traces = hbt.ic_vce.ic_ma.map((c, idx) => ({
        xs: hbt.ic_vce.vce,
        ys: c,
        color: idx % 2 === 0 ? COLORS.orange : COLORS.cyan,
        width: idx === hbt.ic_vce.ic_ma.length - 1 ? 2.3 : 1.5,
      }));
      const maxIc = Math.max(...hbt.ic_vce.ic_ma[hbt.ic_vce.ic_ma.length - 1]) * 1.1;
      rightSvg = buildGraticuleSvg({
        width: mob ? 380 : 560,
        height: mob ? 235 : 340,
        padL: mob ? 76 : 94,
        clipId: "clipHbtFam",
        xMin: 0,
        xMax: 1.6,
        yMin: 0,
        yMax: maxIc,
        xTicks: linearTicks(0, 1.6, 4, " V"),
        yTicks: linearTicks(0, Number(maxIc.toPrecision(2)), 5, " mA"),
        xTitle: mob ? "Vce (V) · Nx=1 · Ib=0.5..8 µA" : "Collector-Emitter Voltage Vce (V) · Nx=1 · Ib = 0.5..8.0 µA",
        yTitle: mob ? "Ic (mA)" : "Collector Current Ic (mA)",
        traces,
      });
    }

    // IC-CAP Wafer Silicon Temperature Audit summary rows
    const iccap = state.data.iccap_temp_shifts || {};
    const tempRows = [];
    for (const dev of ["sg13_lv_nmos", "sg13_lv_pmos"]) {
      if (!iccap[dev]) continue;
      const m = iccap[dev].measured;
      const s = iccap[dev].model;
      for (const tk of ["233", "300", "343", "398"]) {
        if (!m[tk] || !s[tk]) continue;
        tempRows.push(`
          <tr>
            <td>${esc(dev)}</td>
            <td>${tk} K (${( parseInt(tk, 10) - 273.15).toFixed(0)} °C)</td>
            <td>${fmtNum(m[tk].idsat, 4)} / ${fmtNum(s[tk].idsat, 4)} µA/µm</td>
            <td>${fmtNum(m[tk].vtlin, 3)} / ${fmtNum(s[tk].vtlin, 3)} V</td>
            <td>${fmtNum(m[tk].ioff, 3)} / ${fmtNum(s[tk].ioff, 3)} log(A/µm)</td>
          </tr>
        `);
      }
    }

    container.innerHTML = `
      <div class="scope-stage two-col">
        <div class="crt-bezel">
          <div class="crt-topline">
            <span class="panel-title">IHP SG13G2 npn13G2 · GUMMEL &amp; β</span>
            <span class="crt-readout" id="hbt-gum-readout">Ic (orange) · Ib (cyan) · β=${sc.beta_0v7} @ 0.70V (spec 300..1200)</span>
          </div>
          ${gumSvg}
        </div>
        <div class="crt-bezel">
          <div class="crt-topline">
            <div class="seg-group">
              <button type="button" class="seg-btn is-cyan ${state.hbtRightPlot === "ft" ? "is-active" : ""}" data-act="hbt-right" data-val="ft">40 GHz |h21| fT (${sc.peak_ft_ghz} GHz)</button>
              <button type="button" class="seg-btn is-cyan ${state.hbtRightPlot === "icvce" ? "is-active" : ""}" data-act="hbt-right" data-val="icvce">Ic–Vce COLLECTOR FAMILY</button>
            </div>
            <span class="crt-readout" id="hbt-ft-readout">${
              state.hbtRightPlot === "ft"
                ? `Peak fT = ${sc.peak_ft_ghz} GHz ≥ 300 GHz spec floor (Kirk roll-off &gt; 11 mA)`
                : `5-step Ib = 0.5..8.0 µA · Nx=1 collector family`
            }</span>
          </div>
          ${rightSvg}
        </div>
      </div>

      <div class="panel" style="margin-top:12px; background:var(--night-950);">
        <div class="panel-header">
          <span class="panel-title">IHP SG13G2 IC-CAP WAFER SILICON vs PSP 103 TEMPERATURE AUDIT (233 K – 398 K)</span>
          <span class="panel-subtitle">${esc(sc.citation)}</span>
        </div>
        <div class="table-scroll">
          <table class="inst-table">
            <thead>
              <tr>
                <th>Device (10/0.13 µm)</th>
                <th>Wafer Chuck Temp</th>
                <th>Idsat: Silicon / PSP103</th>
                <th>Vtlin: Silicon / PSP103</th>
                <th>log10(Ioff): Silicon / PSP103</th>
              </tr>
            </thead>
            <tbody>${tempRows.join("")}</tbody>
          </table>
        </div>
      </div>
    `;

    const svgs = container.querySelectorAll(".scope-svg");
    attachScopeCrosshair(svgs[0], container.querySelector("#hbt-gum-readout"), (xv) => {
      const ic = interp(hbt.gummel.vbe, hbt.gummel.ic_a, xv);
      const ib = interp(hbt.gummel.vbe, hbt.gummel.ib_a, xv);
      const b = interp(hbt.gummel.vbe, hbt.gummel.beta, xv);
      return `Vbe=${xv.toFixed(3)} V · <span style="color:${COLORS.orange}">Ic=${fmtEng(ic, "A", 3)}</span> · <span style="color:${COLORS.cyan}">Ib=${fmtEng(ib, "A", 3)}</span> · β=${fmtNum(b, 3)}`;
    });
    if (state.hbtRightPlot === "ft") {
      const logIc = hbt.ft_curve.ic_ma.map((i) => Math.log10(Math.max(1e-4, i)));
      attachScopeCrosshair(svgs[1], container.querySelector("#hbt-ft-readout"), (xv) => {
        const icMa = Math.pow(10, xv);
        const ft = interp(logIc, hbt.ft_curve.ft_ghz, xv);
        const vbe = interp(logIc, hbt.ft_curve.vbe, xv);
        return `Ic=${fmtEng(icMa * 1e-3, "A", 3)} (Vbe=${fmtNum(vbe, 3)}V) · <span style="color:${COLORS.cyan}">fT=${fmtNum(ft, 4)} GHz</span>`;
      });
    } else {
      const topCurve = hbt.ic_vce.ic_ma[hbt.ic_vce.ic_ma.length - 1];
      attachScopeCrosshair(svgs[1], container.querySelector("#hbt-ft-readout"), (xv) => {
        const icTop = interp(hbt.ic_vce.vce, topCurve, xv);
        return `Vce=${xv.toFixed(3)} V · <span style="color:${COLORS.orange}">Ic @ Ib=8.0µA: ${fmtNum(icTop, 3)} mA</span>`;
      });
    }
  }

  function renderTracerMode() {
    const root = document.getElementById("mode-tracer");
    const devA = getDevice(state.chA);
    const devB = getDevice(state.chB);

    root.innerHTML = `
      <div class="panel">
        <div class="panel-header">
          <div>
            <span class="panel-title">DUAL-CHANNEL OPEN-SILICON CURVE TRACER</span>
            <span class="panel-subtitle" style="margin-left:10px;">ngspice ${esc(state.data.meta.ngspice_version)} + OSDI · ${state.data.devices.length} MOS devices + 353 GHz SiGe HBT</span>
          </div>
          <div class="seg-group">
            <button type="button" class="seg-btn ${state.subMode === "idvg" ? "is-active" : ""}" data-act="submode" data-val="idvg">ID-VG (LIN + LOG)</button>
            <button type="button" class="seg-btn ${state.subMode === "idvd" ? "is-active" : ""}" data-act="submode" data-val="idvd">ID-VD FAMILY</button>
            <button type="button" class="seg-btn ${state.subMode === "gmid" ? "is-active" : ""}" data-act="submode" data-val="gmid">gm/Id SIZING WORKBENCH</button>
            <button type="button" class="seg-btn is-cyan ${state.subMode === "hbt" ? "is-active" : ""}" data-act="submode" data-val="hbt">353 GHz SiGe HBT</button>
          </div>
        </div>

        <div class="preset-strip">
          <span class="preset-strip-label">QUICK BENCHMARKS</span>
          <div class="preset-list">
            <button type="button" class="preset-btn" data-act="preset" data-a="asap5:nmos_rvt" data-b="asap7:nmos_rvt">5nm GAA vs 7nm FinFET</button>
            <button type="button" class="preset-btn" data-act="preset" data-a="sky130:nfet_01v8" data-b="ihp-sg13g2:sg13_lv_nmos">130nm SKY130 vs SG13G2</button>
            <button type="button" class="preset-btn" data-act="preset" data-a="ihp-sg13g2:sg13_hv_nmos" data-b="gf180mcu:nfet_03v3">3.3V SG13G2 vs GF180</button>
            <button type="button" class="preset-btn" data-act="preset" data-a="gt2n:gt2_w31_lvt_nmos" data-b="tr1um:NMOS">${esc(state.data.meta.node_span)}</button>
            <button type="button" class="preset-btn" data-act="comp-pair">nFET vs pFET Pair</button>
            <button type="button" class="preset-btn" data-act="swap-ch">SWAP A/B</button>
          </div>
        </div>

        <div class="channel-grid">
          <div class="channel-box ch-a">
            <div class="channel-top-row">
              <div class="channel-head">
                <span class="ch-tag-a">CH A //</span>
                <span style="color:var(--fog-400)">${esc(getPdk(devA.pdk).short)} · ${devA.vdd}V</span>
              </div>
              <select class="channel-select" id="select-cha" aria-label="Channel A device">${buildDeviceOptionsHtml(state.chA)}</select>
            </div>
            <div class="channel-metrics">${renderChannelMetrics(devA)}</div>
          </div>

          <div class="channel-box ch-b">
            <div class="channel-top-row">
              <div class="channel-head">
                <span class="ch-tag-b">CH B //</span>
                <span style="color:var(--fog-400)">${esc(getPdk(devB.pdk).short)} · ${devB.vdd}V</span>
              </div>
              <select class="channel-select" id="select-chb" aria-label="Channel B device">${buildDeviceOptionsHtml(state.chB)}</select>
            </div>
            <div class="channel-metrics">${renderChannelMetrics(devB)}</div>
          </div>
        </div>

        <div id="tracer-stage"></div>
      </div>
    `;

    const stage = root.querySelector("#tracer-stage");
    if (state.subMode === "idvg") renderIdVgSubmode(stage);
    else if (state.subMode === "idvd") renderIdVdSubmode(stage);
    else if (state.subMode === "gmid") renderGmIdSubmode(stage);
    else renderHbtSubmode(stage);

    root.querySelector("#select-cha").addEventListener("change", (e) => {
      state.chA = e.target.value;
      renderTracerMode();
    });
    root.querySelector("#select-chb").addEventListener("change", (e) => {
      state.chB = e.target.value;
      renderTracerMode();
    });
  }

  /* ------------------------------------------------------------------------
   * MODE 02: AUDIT MATRIX & FORENSIC UPSTREAM BUG RECEIPTS
   * ---------------------------------------------------------------------- */
  function renderMatrixMode() {
    const root = document.getElementById("mode-matrix");
    const pdks = state.data.pdks;
    const audit = state.data.audit;
    const meta = state.data.meta;

    // 1. Cross-PDK Domain Matrix Table
    const headCols = pdks
      .map(
        (p) => `
        <th>
          <div style="color:var(--neon-cyan)">${esc(p.short)}</div>
          <div style="font-size:10px;color:var(--fog-400);font-weight:400">${esc(p.node_label)} · ${p.checks.passed}/${p.checks.total}</div>
        </th>`
      )
      .join("");

    const domainRows = audit.domain_matrix
      .map((row) => {
        const tds = pdks
          .map((p) => {
            const c = row.cells[p.id];
            const devBadge =
              c.devs > 0
                ? ` <button type="button" class="pill pill-dev" data-act="jump-dev" data-pdk="${esc(p.id)}" title="Inspect ${c.devs} forensic deviation receipt(s)">${c.devs} DEV</button>`
                : "";
            return `
              <td>
                <div>${pillHtml(c.status)}${devBadge}</div>
                <span class="cell-detail">${esc(c.detail)}</span>
              </td>
            `;
          })
          .join("");
        return `<tr><td><strong style="color:#ffffff">${esc(row.domain)}</strong></td>${tds}</tr>`;
      })
      .join("");

    // Totals footer row
    const totalTds = pdks
      .map((p) => {
        const c = p.checks;
        const devBtn =
          c.known_deviations > 0
            ? ` <button type="button" class="pill pill-dev" data-act="jump-dev" data-pdk="${esc(p.id)}">${c.known_deviations} DEV</button>`
            : "";
        return `
          <td>
            <strong style="color:#ffffff">${c.passed}/${c.total} PASS</strong>${devBtn}
            <span class="cell-detail">${c.published} pub · ${c.derived} der · ${c.bound} bnd${c.measured ? ` · ${c.measured} meas` : ""}</span>
          </td>`;
      })
      .join("");

    // 2. Forensic Known-Deviation Cards
    const filteredDevs = audit.deviations.filter((d) => {
      if (state.devFilter === "all") return true;
      if (state.devFilter === "upstream") return Boolean(d.upstream_issue);
      return d.pdk === state.devFilter;
    });

    const devCardsHtml = filteredDevs
      .map((d) => {
        const issueLink = d.upstream_issue
          ? `<a href="${esc(d.upstream_url)}" target="_blank" rel="noreferrer" class="pill pill-published">${esc(d.upstream_issue)} ↗</a>`
          : "";
        return `
          <div class="dev-card">
            <div class="dev-card-head">
              <div>
                <span class="pill pill-dev">DEV</span>
                <strong style="color:#ffffff;margin-left:6px;">${esc(d.pdk)}</strong>
                <span style="color:var(--neon-cyan);margin-left:6px;">${esc(d.check)}</span>
              </div>
              ${issueLink}
            </div>
            <div class="dev-window">
              Simulated: <strong style="color:#ffffff">${fmtNum(d.value, 4)} ${esc(d.unit)}</strong>
              · Cited window: [${fmtNum(d.lo, 4)}, ${fmtNum(d.hi, 4)}] ${esc(d.unit)}
            </div>
            <p class="dev-reason">${esc(d.reason)}</p>
          </div>
        `;
      })
      .join("");

    // 3. Full Check Ledger Filter
    const q = state.auditQuery.trim().toLowerCase();
    const matchingChecks = audit.checks.filter((row) => {
      const pdkId = pdks[row[0]].id;
      const name = row[1];
      const kind = row[2];
      if (state.auditPdk !== "all" && pdkId !== state.auditPdk) return false;
      if (state.auditKind !== "all") {
        if (state.auditKind === "dev" && kind !== "known-deviation") return false;
        if (state.auditKind !== "dev" && kind !== state.auditKind) return false;
      }
      if (q && !name.toLowerCase().includes(q) && !pdkId.includes(q)) return false;
      return true;
    });

    const shownChecks = matchingChecks.slice(0, 250);
    const ledgerRows = shownChecks
      .map((r) => {
        const pdk = pdks[r[0]];
        const isDev = r[2] === "known-deviation";
        // null, or a check's "no limit" sentinel: -99 (log current), -1e9, 1e9.
        const hiStr = r[5] == null || r[5] >= 1e9 ? "∞" : fmtNum(r[5], 4);
        const loStr = r[4] == null || r[4] === -99 || r[4] <= -1e9 ? "-∞" : fmtNum(r[4], 4);
        return `
          <tr>
            <td>${esc(pdk.short)}</td>
            <td style="color:#ffffff">${esc(r[1])}</td>
            <td>${pillHtml(r[2])}</td>
            <td>${fmtNum(r[3], 4)} ${esc(r[6])}</td>
            <td style="color:var(--fog-400)">[${loStr}, ${hiStr}] ${esc(r[6])}</td>
            <td>${isDev ? pillHtml("dev", "DEV") : `<span style="color:var(--neon-cyan)">OK</span>`}</td>
          </tr>
        `;
      })
      .join("");

    let activeBodyHtml = "";
    if (state.matrixTab === "domain") {
      activeBodyHtml = `
        <div class="panel-header" style="border-bottom:none;padding-bottom:0;margin-bottom:8px;">
          <span class="panel-subtitle">Every check cites its source; unpublished quantities stay explicit GAPs, never estimated.</span>
          <div class="telemetry-strip">
            ${pillHtml("published", "PUBLISHED")}
            ${pillHtml("measured", "MEASURED Si")}
            ${pillHtml("bound", "BOUND")}
            ${pillHtml("derived", "DERIVED")}
            ${pillHtml("gap", "EXPLICIT GAP")}
            ${pillHtml("dev", `${meta.total_known_deviations} KNOWN DEV`)}
          </div>
        </div>
        <div class="table-scroll">
          <table class="inst-table">
            <thead>
              <tr><th>Verification Domain</th>${headCols}</tr>
            </thead>
            <tbody>
              ${domainRows}
              <tr><td><strong style="color:var(--neon-orange)">TOTAL VERIFIED</strong></td>${totalTds}</tr>
            </tbody>
          </table>
        </div>
      `;
    } else if (state.matrixTab === "receipts") {
      activeBodyHtml = `
        <div id="forensic-receipts-panel">
          <div class="panel-header" style="border-bottom:none;padding-bottom:0;margin-bottom:8px;">
            <span class="panel-subtitle">Upstream model vs spec discrepancies documented &amp; reported (skywater-pdk#450, gf180mcu_fd_pr#46, IHP-Open-PDK#1259)</span>
            <div class="seg-group">
              <button type="button" class="seg-btn ${state.devFilter === "all" ? "is-active" : ""}" data-act="dev-filter" data-val="all">ALL (${audit.deviations.length})</button>
              <button type="button" class="seg-btn ${state.devFilter === "upstream" ? "is-active" : ""}" data-act="dev-filter" data-val="upstream">FILED UPSTREAM (${audit.deviations.filter((d) => d.upstream_issue).length})</button>
              ${pdks
                .filter((p) => p.checks.known_deviations > 0)
                .map(
                  (p) =>
                    `<button type="button" class="seg-btn ${state.devFilter === p.id ? "is-active" : ""}" data-act="dev-filter" data-val="${esc(p.id)}">${esc(p.short)} (${p.checks.known_deviations})</button>`
                )
                .join("")}
            </div>
          </div>
          <div class="dev-grid" style="max-height:660px;overflow-y:auto;">${devCardsHtml}</div>
        </div>
      `;
    } else {
      activeBodyHtml = `
        <div>
          <div class="panel-header" style="border-bottom:none;padding-bottom:0;margin-bottom:8px;">
            <span class="panel-subtitle">Showing ${shownChecks.length} of ${matchingChecks.length} matching rows (${meta.total_checks.toLocaleString()} checks + ${meta.total_known_deviations} deviations · CI sanity-results.json)</span>
          </div>
          <div class="filter-bar">
            <div class="seg-group">
              <button type="button" class="seg-btn ${state.auditPdk === "all" ? "is-active" : ""}" data-act="audit-pdk" data-val="all">ALL PDKS</button>
              ${pdks
                .map(
                  (p) =>
                    `<button type="button" class="seg-btn ${state.auditPdk === p.id ? "is-active" : ""}" data-act="audit-pdk" data-val="${esc(p.id)}">${esc(p.short)}</button>`
                )
                .join("")}
            </div>
            <div class="seg-group">
              ${[
                ["all", "ALL KINDS"],
                ["published", "PUBLISHED"],
                ["derived", "DERIVED"],
                ["bound", "BOUND"],
                ["measured", "MEASURED"],
                ["dev", "DEV ONLY"],
              ]
                .map(
                  ([k, lbl]) =>
                    `<button type="button" class="seg-btn ${state.auditKind === k ? "is-active" : ""}" data-act="audit-kind" data-val="${k}">${lbl}</button>`
                )
                .join("")}
            </div>
            <input type="text" class="filter-search" id="audit-search" placeholder="Filter checks (e.g. Pelgrom, Nyquist, Elmore, DIBL, npn13G2)..." value="${esc(state.auditQuery)}"/>
          </div>
          <div class="table-scroll" style="max-height:560px;overflow-y:auto;">
            <table class="inst-table">
              <thead>
                <tr>
                  <th>PDK</th>
                  <th>Check Name</th>
                  <th>Provenance</th>
                  <th>Simulated</th>
                  <th>Cited Window</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>${ledgerRows}</tbody>
            </table>
          </div>
        </div>
      `;
    }

    root.innerHTML = `
      <div class="panel">
        <div class="subtab-bar">
          <div class="subtab-group" role="tablist" aria-label="Audit sub-tabs">
            <button type="button" role="tab" aria-selected="${state.matrixTab === "domain"}" class="subtab-btn ${state.matrixTab === "domain" ? "is-active" : ""}" data-act="matrix-tab" data-val="domain">${meta.pdk_count}-PDK Domain Matrix</button>
            <button type="button" role="tab" aria-selected="${state.matrixTab === "receipts"}" class="subtab-btn ${state.matrixTab === "receipts" ? "is-active" : ""}" data-act="matrix-tab" data-val="receipts">${meta.total_known_deviations} Forensic Bug Receipts</button>
            <button type="button" role="tab" aria-selected="${state.matrixTab === "ledger"}" class="subtab-btn ${state.matrixTab === "ledger" ? "is-active" : ""}" data-act="matrix-tab" data-val="ledger">Citation Ledger</button>
          </div>
          <span class="panel-subtitle">${meta.total_passed_checks.toLocaleString()}/${meta.total_checks.toLocaleString()} checks verified across ${meta.pdk_count} open PDKs (${esc(meta.node_span)})</span>
        </div>
        ${activeBodyHtml}
      </div>
    `;

    const searchEl = root.querySelector("#audit-search");
    if (searchEl) {
      searchEl.addEventListener("input", () => {
        state.auditQuery = searchEl.value;
        const pos = searchEl.selectionStart;
        renderMatrixMode();
        const next = document.getElementById("audit-search");
        if (next) {
          next.focus();
          next.setSelectionRange(pos, pos);
        }
      });
    }
  }

  /* ------------------------------------------------------------------------
   * MODE 03: BEOL STACKUP, WIRE16 ELMORE CALCULATOR & .SP ROSETTA STONE
   * ---------------------------------------------------------------------- */
  function buildStackupSvg(pdkId, beolEntry, selectedIdx) {
    const metals = beolEntry.metals;
    const vias = beolEntry.vias;
    const W = 680;

    const thicknesses = metals.map((m) => {
      const q = m.quantities.thickness;
      return q && q.value_nm ? q.value_nm : null;
    });
    const maxT = Math.max(50, ...thicknesses.filter((t) => t != null));
    const maxW = Math.max(
      40,
      ...metals.map((m) => (m.quantities.width_min && m.quantities.width_min.value_nm) || 40)
    );

    // Explicit per-metal bar height + guaranteed inter-metal via gap (>= 18 px)
    const barHeights = metals.map((m) => {
      const qT = m.quantities.thickness;
      const tIsGap = !qT || qT.status === "gap";
      if (state.beolScale === "phys") {
        if (tIsGap) return 18;
        return Math.round(Math.max(12, (qT.value_nm / maxT) * 38));
      }
      if (tIsGap) return 20;
      return Math.round(16 + (Math.log10(qT.value_nm + 10) / Math.log10(maxT + 10)) * 18);
    });

    const viaGap = metals.length <= 3 ? 28 : metals.length >= 9 ? 18 : 20;
    const padTop = 16;
    const subGap = 14;
    const subH = 22;
    const padBot = 10;
    const stackH =
      barHeights.reduce((sum, h) => sum + h, 0) + Math.max(0, metals.length - 1) * viaGap;
    const H = padTop + stackH + subGap + subH + padBot;

    const coords = [];
    let cursorBottom = H - padBot - subH - subGap;
    for (let idx = 0; idx < metals.length; idx++) {
      const barH = barHeights[idx];
      const yBottom = cursorBottom;
      const yTop = yBottom - barH;
      coords.push({ yTop, yBottom, barH });
      cursorBottom = yTop - viaGap;
    }

    const parts = [
      `<svg class="scope-svg" style="cursor:pointer" viewBox="0 0 ${W} ${H}">`,
      `<defs>
        <pattern id="gapHatch" width="8" height="8" patternTransform="rotate(45 0 0)" patternUnits="userSpaceOnUse">
          <line x1="0" y1="0" x2="0" y2="8" stroke="${COLORS.night700}" stroke-width="2.2"/>
        </pattern>
      </defs>`,
      `<rect width="${W}" height="${H}" fill="${COLORS.night950}"/>`,
      `<rect x="16" y="${H - padBot - subH}" width="${W - 32}" height="${subH}" fill="${COLORS.night800}" stroke="${COLORS.night700}"/>`,
      `<text x="${W / 2}" y="${H - padBot - 7}" text-anchor="middle" fill="${COLORS.fog400}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="10">FEOL SILICON SUBSTRATE // ${esc(pdkId.toUpperCase())} (${metals.length} METAL LEVELS)</text>`,
    ];

    const xCenter = 186;
    const minBarW = 54;
    const maxBarW = 204;
    const viaW = 18;
    const viaLeft = xCenter - viaW / 2;
    const viaRight = xCenter + viaW / 2;
    const specRightX = W - 16;

    // 1. Inter-metal via pillars strictly spanning [upper.yBottom, lower.yTop]
    const viaLabels = [];
    for (let idx = 1; idx < metals.length; idx++) {
      // GT2N starts with GATE below M0. V0 joins M0 to M1.
      const v = vias[idx - (pdkId === "gt2n" ? 2 : 1)];
      if (!v) continue;
      const vY1 = coords[idx].yBottom;
      const vY2 = coords[idx - 1].yTop;
      if (vY2 > vY1) {
        const rVia = v.quantities.r_via;
        let vLbl =
          rVia && rVia.status !== "gap" ? `${v.layer} (${rVia.value}Ω)` : `${v.layer} (R=GAP)`;
        const ict = v.quantities.r_via_ict;
        if (ict && ict.value !== rVia.value) {
          vLbl = `${v.layer} (ITF ${rVia.value}Ω, ICT ${ict.value}Ω)`;
        }
        parts.push(
          `<rect x="${viaLeft.toFixed(1)}" y="${vY1.toFixed(1)}" width="${viaW}" height="${(vY2 - vY1).toFixed(1)}" fill="${COLORS.night800}" stroke="${COLORS.night700}"/>`
        );
        viaLabels.push(
          `<text x="${(viaRight + 6).toFixed(1)}" y="${((vY1 + vY2) / 2 + 3.1).toFixed(1)}" text-anchor="start" paint-order="stroke" stroke="${COLORS.night950}" stroke-width="3" stroke-linejoin="round" fill="${COLORS.fog400}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="9">${esc(vLbl)}</text>`
        );
      }
    }

    // 2. Metal conductor cross-sections + spec column
    metals.forEach((m, idx) => {
      const qW = m.quantities.width_min;
      const qP = m.quantities.pitch;
      const qT = m.quantities.thickness;
      const qR = m.quantities.rsheet;
      const isSelected = idx === selectedIdx;
      const tIsGap = !qT || qT.status === "gap";
      const { yTop, barH } = coords[idx];

      const wNm = (qW && qW.value_nm) || 50;
      const barW = Math.max(
        minBarW,
        Math.min(maxBarW, minBarW + (Math.log10(wNm + 5) / Math.log10(maxW + 5)) * (maxBarW - minBarW))
      );
      const xLeft = xCenter - barW / 2;

      const strokeCol = isSelected ? COLORS.orange : tIsGap ? COLORS.fog400 : COLORS.cyan;
      const fillStyle = tIsGap
        ? "url(#gapHatch)"
        : isSelected
        ? "rgb(255 160 40 / 0.22)"
        : "rgb(62 224 232 / 0.14)";
      const dash = tIsGap ? ' stroke-dasharray="4,3"' : "";

      parts.push(
        `<g data-layer-idx="${idx}">`,
        `<rect x="16" y="${(yTop - 2).toFixed(1)}" width="${W - 32}" height="${(barH + 4).toFixed(1)}" fill="${isSelected ? "rgb(255 160 40 / 0.05)" : "transparent"}"/>`,
        `<rect x="${xLeft.toFixed(1)}" y="${yTop.toFixed(1)}" width="${barW.toFixed(1)}" height="${barH.toFixed(1)}" fill="${fillStyle}" stroke="${strokeCol}" stroke-width="${isSelected ? 2 : 1.2}"${dash}/>`,
        `<text x="22" y="${(yTop + barH / 2 + 3.6).toFixed(1)}" fill="${isSelected ? COLORS.orange : COLORS.fog200}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="11" font-weight="700">${esc(m.layer)}</text>`,
        `<text x="${specRightX}" y="${(yTop + barH / 2 + 3.4).toFixed(1)}" text-anchor="end" fill="${COLORS.fog200}" font-family="ui-monospace,SFMono-Regular,Menlo,monospace" font-size="10">` +
          `W=${qW && qW.value != null ? qW.value + qW.unit : "GAP"} · ` +
          `P=${qP && qP.value != null ? qP.value + qP.unit : "GAP"} · ` +
          `t=${!tIsGap ? qT.value + qT.unit : "GAP"} · ` +
          `Rsh=${qR && qR.status !== "gap" ? qR.value + "Ω/□" : "GAP"}` +
          `</text>`,
        `</g>`
      );
    });

    // 3. Via labels painted on top with #0b0e13 stroke halo
    parts.push(...viaLabels);
    parts.push(`</svg>`);
    return parts.join("");
  }

  function buildRosettaDeck(pdkId, kind) {
    if (pdkId === "gt2n" || pdkId === "asap7" || pdkId === "asap5") {
      const gt2n = pdkId === "gt2n";
      const version = gt2n ? 111 : 107;
      const load = `.lib "$PDK_ROOT/${pdkId}/ngspice/models/${pdkId}.lib" tt`;
      const pre = `pre_osdi $PDK_ROOT/tools/bsimcmg${version}/bsimcmg${version}.osdi`;
      const geometry = pdkId === "asap7" ? "l=20n nfin=3" : "nfin=2";
      if (kind === "mismatch") {
        if (gt2n) {
          return [
            `* GT2N mismatch: GAP. The Vt shifts are fixed. No statistical parameters are published.`,
            `* Nominal model only: Nn1 d g 0 0 0 gt2_w31_lvt_nmos`,
            `* ${load}`,
            `* ${pre}`,
          ].join("\n");
        }
        return `* ${pdkId.toUpperCase()}: Mismatch is an explicit GAP\n* Predictive BSIM-CMG 107 cards carry 0 statistical parameters (agauss/mc_* = 0 hits).\n* Authors state no Pelgrom AVT or variability model - never estimate.`;
      }
      if (kind === "noise") {
        return [
          `* ${pdkId.toUpperCase()} BSIM-CMG ${version} OSDI .noise deck (generic defaults: ef=1.0, level=GAP)`,
          load,
          `.temp 25`,
          `vdd d1 0 0.7`,
          `vg g 0 dc ${gt2n ? 0.7 : 0.35} ac 1`,
          `Lb d1 d 1e9`,
          gt2n ? `Nn1 d g 0 0 0 gt2_w31_lvt_nmos` : `Nn1 d g 0 0 nmos_rvt ${pdkId === "asap7" ? "l=20n " : ""}nfin=10`,
          `.control`,
          pre,
          `noise v(d) vg dec 10 1 1e6 1`,
          `setplot noise1`,
          `print inoise_spectrum[0] onoise_spectrum[0]`,
          `.endc`,
          `.end`,
        ].join("\n");
      }
      return [
        `* ${pdkId.toUpperCase()} CMOS Inverter VTC (OSDI N-prefix, VDD=0.7 V)`,
        load,
        `.temp 25`,
        `vdd vdd 0 0.7`,
        `vin in 0 0`,
        gt2n ? `Nn out in 0 0 0 gt2_w31_lvt_nmos` : `Nn out in 0   0   nmos_rvt ${geometry}`,
        gt2n ? `Np out in vdd vdd 0 gt2_w31_lvt_pmos` : `Np out in vdd vdd pmos_rvt ${geometry}`,
        `.control`,
        pre,
        `dc vin 0 0.7 0.01`,
        `meas dc vm when v(out)=v(in)`,
        `echo "RESULT vm_V $&vm"`,
        `.endc`,
        `.end`,
      ].join("\n");
    }

    if (pdkId === "sky130") {
      if (kind === "mismatch") {
        return [
          `* SKY130 Pelgrom Mismatch Pair (tt_mm sets mc_mm_switch=1; w/l in bare µm!)`,
          `* .spiceinit MUST contain: set ngbehavior=hsa / set ng_nomodcheck`,
          `.lib "$PDK_ROOT/sky130/sky130A/libs.tech/ngspice/sky130.lib.spice" tt_mm`,
          `.temp 27`,
          `ibias 0 d1 40u`,
          `ibias2 0 d2 40u`,
          `X1 d1 d1 0 0 sky130_fd_pr__nfet_01v8 w=1 l=0.5 mult=1`,
          `X2 d2 d2 0 0 sky130_fd_pr__nfet_01v8 w=1 l=0.5 mult=1`,
          `.control`,
          `setseed 11`,
          `let k = 0`,
          `dowhile k < 20`,
          `  reset`,
          `  op`,
          `  let dvgs = (v(d1) - v(d2)) * 1e3`,
          `  echo "SAMPLE $&k dVgs_mV=$&dvgs"`,
          `  let k = k + 1`,
          `end`,
          `.endc`,
          `.end`,
        ].join("\n");
      }
      if (kind === "noise") {
        return [
          `* SKY130 .noise deck (w/l in bare µm! Note known DEV: thermal gamma=2.05 at 7/8)`,
          `.lib "$PDK_ROOT/sky130/sky130A/libs.tech/ngspice/sky130.lib.spice" tt`,
          `.temp 27`,
          `vdd d1 0 0.9`,
          `vg g 0 dc 1.2 ac 1`,
          `Lb d1 d 1e9`,
          `X1 d g 0 0 sky130_fd_pr__nfet_01v8 w=7 l=8`,
          `.control`,
          `noise v(d) vg dec 10 1 1e6 1`,
          `setplot noise1`,
          `print inoise_spectrum[0]`,
          `.endc`,
          `.end`,
        ].join("\n");
      }
      return [
        `* SKY130 CMOS Inverter (UNIT RULE: w=1 l=0.15 means 1 µm × 0.15 µm!)`,
        `* Copy $PDK_ROOT/sky130/ngspice/spiceinit to ./.spiceinit (ngbehavior=hsa)`,
        `.lib "$PDK_ROOT/sky130/sky130A/libs.tech/ngspice/sky130.lib.spice" tt`,
        `.temp 27`,
        `vdd vdd 0 1.8`,
        `vin in 0 0`,
        `Xn out in 0   0   sky130_fd_pr__nfet_01v8 w=1 l=0.15`,
        `Xp out in vdd vdd sky130_fd_pr__pfet_01v8 w=2 l=0.15`,
        `.control`,
        `dc vin 0 1.8 0.01`,
        `meas dc vm when v(out)=v(in)`,
        `echo "RESULT vm_V $&vm"`,
        `.endc`,
        `.end`,
      ].join("\n");
    }

    if (pdkId === "ihp-sg13g2" || pdkId === "ihp-sg13cmos5l") {
      const sub = pdkId === "ihp-sg13g2" ? "ihp-sg13g2" : "ihp-sg13cmos5l";
      if (kind === "mismatch") {
        return [
          `* ${pdkId.toUpperCase()} Pelgrom Mismatch Pair (mos_tt_mismatch + explicit mm_ok=1!)`,
          `* Note: mm_ok defaults to 0 in SG13CMOS5L and 1 in SG13G2 - always pass mm_ok=1!`,
          `.lib "$PDK_ROOT/${pdkId}/IHP-Open-PDK/${sub}/libs.tech/ngspice/models/cornerMOSlv.lib" mos_tt_mismatch`,
          `.temp 27`,
          `vd1 d1 0 0.1`,
          `vd2 d2 0 0.1`,
          `vg g 0 0.55`,
          `X1 d1 g 0 0 sg13_lv_nmos w=2u l=2u ng=1 mm_ok=1`,
          `X2 d2 g 0 0 sg13_lv_nmos w=2u l=2u ng=1 mm_ok=1`,
          `.control`,
          `setseed 11`,
          `reset`,
          `op`,
          `let did = (i(vd1) - i(vd2)) * 1e6`,
          `echo "RESULT dId_uA=$&did"`,
          `.endc`,
          `.end`,
        ].join("\n");
      }
      if (kind === "noise") {
        return [
          `* ${pdkId.toUpperCase()} PSP 103 OSDI .noise deck (note LV pMOS has fnto=1.85)`,
          `.lib "$PDK_ROOT/${pdkId}/IHP-Open-PDK/${sub}/libs.tech/ngspice/models/cornerMOSlv.lib" mos_tt`,
          `.temp 27`,
          `vdd d1 0 1.2`,
          `vg g 0 dc 0.7 ac 1`,
          `Lb d1 d 1e9`,
          `X1 d g 0 0 sg13_lv_nmos w=10u l=10u ng=1`,
          `.control`,
          `noise v(d) vg dec 10 1 1e6 1`,
          `setplot noise1`,
          `print inoise_spectrum[0]`,
          `.endc`,
          `.end`,
        ].join("\n");
      }
      return [
        `* ${pdkId.toUpperCase()} 1.2 V CMOS Inverter (PSP 103 OSDI via .spiceinit; SI metres w=1u)`,
        `.lib "$PDK_ROOT/${pdkId}/IHP-Open-PDK/${sub}/libs.tech/ngspice/models/cornerMOSlv.lib" mos_tt`,
        `.temp 27`,
        `vdd vdd 0 1.2`,
        `vin in 0 0`,
        `Xn out in 0   0   sg13_lv_nmos w=1u l=0.13u ng=1`,
        `Xp out in vdd vdd sg13_lv_pmos w=2u l=0.13u ng=1`,
        `.control`,
        `dc vin 0 1.2 0.01`,
        `meas dc vm when v(out)=v(in)`,
        `echo "RESULT vm_V $&vm"`,
        `.endc`,
        `.end`,
      ].join("\n");
    }

    if (pdkId === "gf180mcu") {
      if (kind === "mismatch") {
        return [
          `* GF180MCU Pelgrom Mismatch Pair (MUST use X1 from fets_mm + sw_stat_mismatch=1!)`,
          `* LANDMINE: M1 cards carry ZERO mismatch even when sw_stat_mismatch=1!`,
          `.include "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/design.spice"`,
          `.param sw_stat_mismatch=1`,
          `.lib "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/sm141064.spice" typical`,
          `.temp 25`,
          `vd1 d1 0 0.1`,
          `vd2 d2 0 0.1`,
          `vg g 0 1.2`,
          `X1 d1 g 0 0 nfet_03v3 w=10u l=1u par=1`,
          `X2 d2 g 0 0 nfet_03v3 w=10u l=1u par=1`,
          `.control`,
          `setseed 11`,
          `reset`,
          `op`,
          `let did = (i(vd1) - i(vd2)) * 1e6`,
          `echo "RESULT dId_uA=$&did"`,
          `.endc`,
          `.end`,
        ].join("\n");
      }
      if (kind === "noise") {
        return [
          `* GF180MCU 3.3 V nFET .noise deck (BSIM4 fnoimod=1, ef=0.95; run ngspice -b -n)`,
          `.include "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/design.spice"`,
          `.lib "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/sm141064.spice" typical`,
          `.temp 27`,
          `vdd d1 0 1.65`,
          `vg g 0 dc 1.8 ac 1`,
          `Lb d1 d 1e9`,
          `M1 d g 0 0 nfet_03v3 w=10u l=5u`,
          `.control`,
          `noise v(d) vg dec 10 1 1e6 1`,
          `setplot noise1`,
          `print inoise_spectrum[0]`,
          `.endc`,
          `.end`,
        ].join("\n");
      }
      return [
        `* GF180MCU 3.3 V Inverter (design.spice BEFORE sm141064.spice; no .spiceinit needed)`,
        `.include "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/design.spice"`,
        `.lib "$PDK_ROOT/gf180mcu/gf180mcu_fd_pr/models/ngspice/sm141064.spice" typical`,
        `.temp 25`,
        `vdd vdd 0 3.3`,
        `vin in 0 0`,
        `Mn out in 0   0   nfet_03v3 w=2u l=0.28u`,
        `Mp out in vdd vdd pfet_03v3 w=4u l=0.28u`,
        `.control`,
        `dc vin 0 3.3 0.02`,
        `meas dc vm when v(out)=v(in)`,
        `echo "RESULT vm_V $&vm"`,
        `.endc`,
        `.end`,
      ].join("\n");
    }

    // tr1um
    if (kind === "mismatch") {
      return `* TR-1um: Mismatch is an explicit GAP\n* Tokai Rika Reference Manual Table I-1-2 lists "Matching: none".\n* Scan across all 4 models_IP62_*.lib files confirms 0 statistical constructs.`;
    }
    if (kind === "noise") {
      return [
        `* TR-1um BSIM3v3 .noise deck (Table I-1-2 "Noise model: none" -> kf=0 -> flicker=0)`,
        `.include "$PDK_ROOT/tr1um/TR-1um/libs.tech/spice/models/ip62_models"`,
        `.temp 27`,
        `vdd d1 0 2.5`,
        `vg g 0 dc 2.5 ac 1`,
        `Lb d1 d 1e9`,
        `Xn d g 0 0 NMOS w=30u l=10u`,
        `.control`,
        `noise v(d) vg dec 10 1 1e6 1`,
        `setplot noise1`,
        `print onoise_spectrum[0]`,
        `.endc`,
        `.end`,
      ].join("\n");
    }
    return [
      `* TR-1um 5 V CMOS Inverter (X-prefix subcircuits NMOS/PMOS; legal W: 3.4u..60u, L: 1u..30u)`,
      `.include "$PDK_ROOT/tr1um/TR-1um/libs.tech/spice/models/ip62_models"`,
      `.temp 25`,
      `vdd vdd 0 5.0`,
      `vin in 0 0`,
      `Xn out in 0   0   NMOS w=10u l=1u`,
      `Xp out in vdd vdd PMOS w=30u l=1u`,
      `.control`,
      `dc vin 0 5.0 0.02`,
      `meas dc vm when v(out)=v(in)`,
      `echo "RESULT vm_V $&vm"`,
      `.endc`,
      `.end`,
    ].join("\n");
  }

  function renderBeolMode() {
    const root = document.getElementById("mode-beol");
    const pdks = state.data.pdks;
    const bEntry = state.data.beol[state.beolPdk];
    const metals = bEntry.metals;
    const layIdx = Math.min(state.beolLayerIdx, metals.length - 1);
    state.beolLayerIdx = layIdx;
    const selMetal = metals[layIdx];

    const stackSvg = buildStackupSvg(state.beolPdk, bEntry, layIdx);

    // Selected layer quantities table
    const qRows = Object.entries(selMetal.quantities)
      .map(([qk, qv]) => {
        const srcText = bEntry.sources[qv.src] || "";
        const valText = qv.status === "gap" ? "GAP (not published)" : `${qv.value} ${qv.unit}`;
        return `
          <tr>
            <td style="color:#ffffff">${esc(qk)}</td>
            <td>${pillHtml(qv.status)}</td>
            <td><strong>${esc(valText)}</strong></td>
            <td style="font-family:var(--sans);color:var(--fog-400)">${esc(srcText)}</td>
          </tr>
        `;
      })
      .join("");

    // Elmore wire16 calculator
    const qRsh = selMetal.quantities.rsheet;
    const qWmin = selMetal.quantities.width_min;
    const hasPubRsh = qRsh && qRsh.status !== "gap" && qRsh.value != null;
    const rshUsed = hasPubRsh ? qRsh.value : state.wireRshOverride;
    const wMinUm = qWmin && qWmin.value_nm ? qWmin.value_nm * 1e-3 : 0.2;
    const wUm = Math.max(wMinUm, state.wireWidthUm || wMinUm);
    const lUm = Math.max(1, state.wireLenUm || 100);
    const cplFm = Math.max(1, state.wireCplPfm || 150) * 1e-12; // pF/m -> F/m
    const rsOhm = Math.max(0, state.wireRsOhm || 0);
    const clF = Math.max(0, state.wireClFf || 0) * 1e-15;

    const rWire = (rshUsed * lUm) / wUm;
    const cWire = cplFm * (lUm * 1e-6);
    const tauElmoreS = rsOhm * (cWire + clF) + rWire * (cWire / 2.0 + clF);
    const t50Ps = 0.69315 * tauElmoreS * 1e12;
    const bwGhz = tauElmoreS > 0 ? 1.0 / (2 * Math.PI * tauElmoreS) / 1e9 : 0;

    const pfx = bEntry.param_prefix;
    const layLow = selMetal.layer.toLowerCase();
    const rshExpr = hasPubRsh ? `{${pfx}_${layLow}_rsh}` : `${rshUsed} ; USER TEST INPUT (rsheet is GAP in ${state.beolPdk})`;
    const wireDeck = [
      `* ${state.beolPdk} ${selMetal.layer} distributed RC pi-ladder (ngspice/wire.inc)`,
      `* Closed-form Elmore delay = ${ (tauElmoreS * 1e12).toPrecision(4) } ps (exact for ANY segment count N)`,
      `.include "$PDK_ROOT/${state.beolPdk}/ngspice/interconnect.inc"`,
      `.include "$PDK_ROOT/${state.beolPdk}/ngspice/wire.inc"`,
      `vin in 0 PWL(0 0 1p 1)`,
      `Rs in a ${rsOhm}`,
      `X1 a out wire${state.wireSegs} l=${lUm}u w=${Number(wUm.toPrecision(4))}u rsh=${rshExpr.split(" ;")[0]} cpl=${state.wireCplPfm}p`,
      `Cl out 0 ${state.wireClFf}f`,
      `.control`,
      `tran 1p ${Math.max(50, Math.ceil(tauElmoreS * 1e12 * 12))}p`,
      `let err = v(in) - v(out)`,
      `meas tran tau_elmore INTEG err from=0 to=${Math.max(50, Math.ceil(tauElmoreS * 1e12 * 12))}p`,
      `echo "RESULT tau_elmore_s $&tau_elmore"`,
      `.endc`,
      `.end`,
    ].join("\n");

    // Rosetta Stone table
    const rosettaRows = pdks
      .map((p) => {
        const r = p.rosetta;
        return `
          <tr>
            <td><strong style="color:var(--neon-orange)">${esc(p.short)}</strong><span class="cell-detail">${esc(p.node_label)}</span></td>
            <td><code>${esc(r.prefix)}</code></td>
            <td><code>${esc(r.instance)}</code></td>
            <td>${esc(r.units)}</td>
            <td><code>${esc(r.spiceinit)}</code></td>
            <td>${esc(r.mismatch)}</td>
            <td>
              <ul class="rosetta-landmines">
                ${r.landmines.map((lm) => `<li>${esc(lm)}</li>`).join("")}
              </ul>
            </td>
          </tr>
        `;
      })
      .join("");

    const rosDeck = buildRosettaDeck(state.rosettaPdk, state.rosettaDeckKind);

    root.innerHTML = `
      <div class="beol-layout">
        <div class="panel">
          <div class="panel-header">
            <div>
              <span class="panel-title">BEOL METAL STACKUP // pdks/${esc(state.beolPdk)}/interconnect.csv</span>
              <span class="panel-subtitle" style="margin-left:8px;">Click any metal bar to inspect cited values &amp; GAPs</span>
            </div>
            <div class="seg-group">
              <button type="button" class="seg-btn is-cyan ${state.beolScale === "inst" ? "is-active" : ""}" data-act="beol-scale" data-val="inst">LOG INSTRUMENT SCALE</button>
              <button type="button" class="seg-btn is-cyan ${state.beolScale === "phys" ? "is-active" : ""}" data-act="beol-scale" data-val="phys">TRUE PHYSICAL SCALE</button>
            </div>
          </div>

          <div class="seg-group" style="margin-bottom:10px;">
            ${pdks
              .map(
                (p) =>
                  `<button type="button" class="seg-btn ${state.beolPdk === p.id ? "is-active" : ""}" data-act="beol-pdk" data-val="${esc(p.id)}">${esc(p.short)} (${state.data.beol[p.id].metals.length}M)</button>`
              )
              .join("")}
          </div>

          <div class="crt-bezel">${stackSvg}</div>

          <div class="table-scroll" style="margin-top:10px;">
            <table class="inst-table">
              <thead>
                <tr>
                  <th>${esc(selMetal.layer)} Quantity</th>
                  <th>Status</th>
                  <th>Value</th>
                  <th>Cited Source / Gap Reason</th>
                </tr>
              </thead>
              <tbody>${qRows}</tbody>
            </table>
          </div>
        </div>

        <div class="panel">
          <div class="panel-header">
            <span class="panel-title">WIRE${state.wireSegs} DISTRIBUTED RC ELMORE CALCULATOR</span>
            <span class="panel-subtitle">${esc(state.beolPdk)} · ${esc(selMetal.layer)}</span>
          </div>

          <div class="form-inline">
            <div class="form-row">
              <label class="form-label" for="wire-len"><span>Length L (µm)</span></label>
              <input id="wire-len" type="number" min="1" step="10" value="${lUm}"/>
            </div>
            <div class="form-row">
              <label class="form-label" for="wire-w"><span>Width W (µm, min ${Number(wMinUm.toPrecision(3))})</span></label>
              <input id="wire-w" type="number" min="${wMinUm}" step="0.05" value="${Number(wUm.toPrecision(4))}"/>
            </div>
          </div>

          <div class="form-inline">
            <div class="form-row">
              <label class="form-label" for="wire-rs"><span>Driver Rs (Ω)</span></label>
              <input id="wire-rs" type="number" min="0" step="10" value="${rsOhm}"/>
            </div>
            <div class="form-row">
              <label class="form-label" for="wire-cl"><span>Load CL (fF)</span></label>
              <input id="wire-cl" type="number" min="0" step="1" value="${state.wireClFf}"/>
            </div>
          </div>

          <div class="form-inline">
            <div class="form-row">
              <label class="form-label" for="wire-cpl">
                <span>cpl (pF/m = aF/µm)</span>
                ${pillHtml("gap", "USER INPUT")}
              </label>
              <input id="wire-cpl" type="number" min="1" step="10" value="${state.wireCplPfm}"/>
            </div>
            <div class="form-row">
              <label class="form-label" for="wire-rsh">
                <span>Rsheet (Ω/□)</span>
                ${hasPubRsh ? pillHtml("published", "CITED") : pillHtml("gap", "GAP -> TEST")}
              </label>
              <input id="wire-rsh" type="number" min="0.001" step="0.1" value="${rshUsed}" ${hasPubRsh ? "disabled" : ""}/>
            </div>
          </div>

          <div class="form-row">
            <div class="form-label"><span>Pi-Ladder Segments (wireN in ngspice/wire.inc)</span></div>
            <div class="seg-group">
              ${[1, 2, 4, 8, 16, 32, 64]
                .map(
                  (n) =>
                    `<button type="button" class="seg-btn ${state.wireSegs === n ? "is-active" : ""}" data-act="wire-seg" data-val="${n}">wire${n}</button>`
                )
                .join("")}
            </div>
          </div>

          <div class="sized-results-grid" style="margin-bottom:10px;">
            <div class="metric-cell"><span class="metric-k">R_wire</span><span class="metric-v">${fmtEng(rWire, "Ω", 3)}</span></div>
            <div class="metric-cell"><span class="metric-k">C_wire</span><span class="metric-v">${fmtEng(cWire, "F", 3)}</span></div>
            <div class="metric-cell"><span class="metric-k">τ_Elmore</span><span class="metric-v">${fmtEng(tauElmoreS, "s", 3)}</span></div>
            <div class="metric-cell"><span class="metric-k">t_50% (0.693τ)</span><span class="metric-v">${fmtNum(t50Ps, 3)} ps</span></div>
            <div class="metric-cell"><span class="metric-k">f_-3dB</span><span class="metric-v">${fmtNum(bwGhz, 3)} GHz</span></div>
            <div class="metric-cell"><span class="metric-k">Squares L/W</span><span class="metric-v">${fmtNum(lUm / wUm, 4)} □</span></div>
          </div>

          <div class="deck-box">
            <div class="deck-toolbar">
              <span>wire${state.wireSegs} ELMORE DECK</span>
              <button type="button" class="copy-btn" id="copy-wire-deck">COPY .SP</button>
            </div>
            <pre class="deck-pre">${esc(wireDeck)}</pre>
          </div>
        </div>
      </div>

      <div class="panel" style="margin-top:12px;">
        <div class="panel-header">
          <div>
            <span class="panel-title">ZERO-LANDMINE .SP NETLIST ROSETTA STONE (${pdks.length} OPEN PDKS)</span>
            <span class="panel-subtitle" style="margin-left:10px;">OSDI Nn1 vs X1 vs M1 · bare µm vs SI metres · Pelgrom mismatch switches</span>
          </div>
        </div>
        <div class="table-scroll">
          <table class="inst-table">
            <thead>
              <tr>
                <th>PDK</th>
                <th>Prefix</th>
                <th>4-Terminal Instance Syntax</th>
                <th>W/L Unit Rule</th>
                <th>.spiceinit</th>
                <th>Pelgrom Mismatch Switch</th>
                <th>Forensic Landmines Avoided</th>
              </tr>
            </thead>
            <tbody>${rosettaRows}</tbody>
          </table>
        </div>

        <div class="deck-box" style="margin-top:12px;">
          <div class="deck-toolbar">
            <div class="seg-group">
              ${pdks
                .map(
                  (p) =>
                    `<button type="button" class="seg-btn ${state.rosettaPdk === p.id ? "is-active" : ""}" data-act="ros-pdk" data-val="${esc(p.id)}">${esc(p.short)}</button>`
                )
                .join("")}
            </div>
            <div class="seg-group">
              <button type="button" class="seg-btn is-cyan ${state.rosettaDeckKind === "inverter" ? "is-active" : ""}" data-act="ros-kind" data-val="inverter">CMOS INVERTER VTC</button>
              <button type="button" class="seg-btn is-cyan ${state.rosettaDeckKind === "mismatch" ? "is-active" : ""}" data-act="ros-kind" data-val="mismatch">PELGROM MONTE CARLO</button>
              <button type="button" class="seg-btn is-cyan ${state.rosettaDeckKind === "noise" ? "is-active" : ""}" data-act="ros-kind" data-val="noise">.NOISE SPECTRUM</button>
              <button type="button" class="copy-btn" id="copy-ros-deck">COPY .SP DECK</button>
            </div>
          </div>
          <pre class="deck-pre">${esc(rosDeck)}</pre>
        </div>
      </div>
    `;

    root.querySelectorAll("[data-layer-idx]").forEach((g) => {
      g.addEventListener("click", () => {
        state.beolLayerIdx = parseInt(g.dataset.layerIdx, 10);
        const m = bEntry.metals[state.beolLayerIdx];
        if (m && m.quantities.width_min && m.quantities.width_min.value_nm) {
          state.wireWidthUm = m.quantities.width_min.value_nm * 1e-3;
        }
        renderBeolMode();
      });
    });

    const bindNum = (sel, key) => {
      const el = root.querySelector(sel);
      if (!el) return;
      el.addEventListener("change", () => {
        state[key] = parseFloat(el.value) || 0;
        renderBeolMode();
      });
    };
    bindNum("#wire-len", "wireLenUm");
    bindNum("#wire-w", "wireWidthUm");
    bindNum("#wire-rs", "wireRsOhm");
    bindNum("#wire-cl", "wireClFf");
    bindNum("#wire-cpl", "wireCplPfm");
    bindNum("#wire-rsh", "wireRshOverride");

    const copyWireBtn = root.querySelector("#copy-wire-deck");
    copyWireBtn.addEventListener("click", () => copyText(wireDeck, copyWireBtn));
    const copyRosBtn = root.querySelector("#copy-ros-deck");
    copyRosBtn.addEventListener("click", () => copyText(rosDeck, copyRosBtn));
  }

  /* ------------------------------------------------------------------------
   * Top-Level Mode Switching & Event Delegation
   * ---------------------------------------------------------------------- */
  function setMode(mode) {
    if (!["tracer", "matrix", "beol"].includes(mode)) mode = "tracer";
    state.mode = mode;
    document.querySelectorAll(".mode-switch").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.mode === mode);
      btn.setAttribute("aria-selected", btn.dataset.mode === mode ? "true" : "false");
    });
    document.querySelectorAll(".mode-panel").forEach((panel) => {
      panel.classList.toggle("is-active", panel.id === "mode-" + mode);
    });
    if (history.replaceState) {
      history.replaceState(null, "", "#" + mode);
    }
    if (mode === "tracer") renderTracerMode();
    else if (mode === "matrix") renderMatrixMode();
    else renderBeolMode();
  }

  function installGlobalDelegates() {
    document.addEventListener("click", (e) => {
      const modeBtn = e.target.closest(".mode-switch");
      if (modeBtn) {
        setMode(modeBtn.dataset.mode);
        return;
      }
      const btn = e.target.closest("[data-act]");
      if (!btn) return;
      const act = btn.dataset.act;
      const val = btn.dataset.val;

      if (act === "copy-qs") {
        copyText(
          "git clone https://github.com/2AMLogic/pdks && cd pdks\n./bootstrap.sh --pdk sky130\n. ~/pdks/env.sh && ngspice -b ~/pdks/sky130/ngspice/example.sp",
          btn
        );
      } else if (act === "submode") {
        state.subMode = val;
        renderTracerMode();
      } else if (act === "vds") {
        state.vdsRegime = val;
        renderTracerMode();
      } else if (act === "xnorm") {
        state.xNorm = !state.xNorm;
        renderTracerMode();
      } else if (act === "ynorm") {
        state.yNorm = !state.yNorm;
        renderTracerMode();
      } else if (act === "swap-ch") {
        const tmp = state.chA;
        state.chA = state.chB;
        state.chB = tmp;
        renderTracerMode();
      } else if (act === "preset") {
        state.chA = btn.dataset.a;
        state.chB = btn.dataset.b;
        if (state.subMode === "hbt") state.subMode = "idvg";
        renderTracerMode();
      } else if (act === "comp-pair") {
        const dA = getDevice(state.chA);
        const mate = state.data.devices.find(
          (d) => d.pdk === dA.pdk && d.polarity !== dA.polarity
        );
        if (mate) state.chB = mate.id;
        renderTracerMode();
      } else if (act === "gmid-right") {
        state.gmidRightPlot = val;
        renderTracerMode();
      } else if (act === "size-chan") {
        state.sizeChan = val;
        renderTracerMode();
      } else if (act === "size-by") {
        state.sizeBy = val;
        renderTracerMode();
      } else if (act === "hbt-right") {
        state.hbtRightPlot = val;
        renderTracerMode();
      } else if (act === "matrix-tab") {
        state.matrixTab = val;
        renderMatrixMode();
      } else if (act === "dev-filter") {
        state.devFilter = val;
        renderMatrixMode();
      } else if (act === "jump-dev") {
        state.devFilter = btn.dataset.pdk;
        state.matrixTab = "receipts";
        renderMatrixMode();
      } else if (act === "audit-pdk") {
        state.auditPdk = val;
        renderMatrixMode();
      } else if (act === "audit-kind") {
        state.auditKind = val;
        renderMatrixMode();
      } else if (act === "beol-pdk") {
        state.beolPdk = val;
        state.beolLayerIdx = 0;
        const m0 = state.data.beol[val].metals[0];
        if (m0 && m0.quantities.width_min && m0.quantities.width_min.value_nm) {
          state.wireWidthUm = m0.quantities.width_min.value_nm * 1e-3;
        }
        renderBeolMode();
      } else if (act === "beol-scale") {
        state.beolScale = val;
        renderBeolMode();
      } else if (act === "wire-seg") {
        state.wireSegs = parseInt(val, 10);
        renderBeolMode();
      } else if (act === "ros-pdk") {
        state.rosettaPdk = val;
        renderBeolMode();
      } else if (act === "ros-kind") {
        state.rosettaDeckKind = val;
        renderBeolMode();
      }
    });

    let prevMob = isMobileScope();
    window.addEventListener("resize", () => {
      const curMob = isMobileScope();
      if (curMob !== prevMob) {
        prevMob = curMob;
        if (state.mode === "tracer") renderTracerMode();
      }
    });

    document.addEventListener("keydown", (e) => {
      if (e.target && ["INPUT", "SELECT", "TEXTAREA"].includes(e.target.tagName)) return;
      if (e.key === "1") setMode("tracer");
      else if (e.key === "2") setMode("matrix");
      else if (e.key === "3") setMode("beol");
    });
  }

  async function boot() {
    const statusEl = document.getElementById("boot-status");
    try {
      const dataUrl = window.__PDK_DATA_URL__ || "data/pdk_instrument.json";
      const res = await fetch(dataUrl);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      state.data = await res.json();

      // Keep the header in sync with the loaded snapshot.
      const m = state.data.meta;
      document.querySelector(".instrument-tag").textContent = `${m.pdk_count}-PDK SPICE BENCH`;
      const mode2Title = document.getElementById("mode2-switch-title");
      if (mode2Title) {
        mode2Title.textContent = `02 ${m.total_checks.toLocaleString()}-Check Audit`;
      }

      if (statusEl) statusEl.remove();
      installGlobalDelegates();
      const hashMode = (location.hash || "").replace(/^#/, "");
      setMode(["tracer", "matrix", "beol"].includes(hashMode) ? hashMode : "tracer");
    } catch (err) {
      if (statusEl) {
        statusEl.textContent = `INSTRUMENT FAULT: failed to load pdk_instrument.json (${err.message})`;
      }
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
