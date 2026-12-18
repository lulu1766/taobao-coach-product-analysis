/* ========== Coach 数据分析系统 · 公共图表层 ==========
 * - commonOption(): 统一 tooltip / grid / 色板 / 坐标轴 / 动画参数
 * - Chart.init(): 初始化或更新图表，自动绑定 resize 防抖、空态、实例注册
 * - Chart.countUp(): KPI 数字滚动
 * - Chart.animateIn(): 卡片入场 stagger
 * 所有页面只传 series 与数据，不再重复写样式配置。
 */
(function (global) {
  'use strict';

  var registry = new Set();
  var P = global.PALETTE;

  function debounce(fn, wait) {
    var timer = null;
    return function () {
      var args = arguments, ctx = this;
      clearTimeout(timer);
      timer = setTimeout(function () { fn.apply(ctx, args); }, wait);
    };
  }

  function prefersReducedMotion() {
    return !!(global.matchMedia && global.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function escapeHtml(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  function fmtNum(v, digits) {
    if (v == null || isNaN(v)) return '—';
    var n = Number(v);
    var d = digits == null ? 0 : digits;
    return n.toLocaleString('zh-CN', { minimumFractionDigits: d, maximumFractionDigits: d });
  }

  function fmtWan(v, digits) {
    if (v == null || isNaN(v)) return '—';
    var n = Number(v);
    if (Math.abs(n) >= 10000) {
      var d = digits == null ? 1 : digits;
      return (n / 10000).toFixed(d).replace(/\.0+$/, '') + '万';
    }
    return fmtNum(Math.round(n));
  }

  function fmtPct(v, digits) {
    if (v == null || isNaN(v)) return '—';
    var d = digits == null ? 1 : digits;
    return Number(v).toFixed(d) + '%';
  }

  function truncate(s, n) {
    s = String(s == null ? '' : s);
    return s.length > n ? s.slice(0, n) + '…' : s;
  }

  function hexA(hex, alpha) {
    if (!hex || hex[0] !== '#') return hex;
    var h = hex.slice(1);
    if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
    var r = parseInt(h.slice(0, 2), 16), g = parseInt(h.slice(2, 4), 16), b = parseInt(h.slice(4, 6), 16);
    return 'rgba(' + r + ',' + g + ',' + b + ',' + alpha + ')';
  }

  function grad(from, to, horizontal) {
    var stops = [{ offset: 0, color: from || P.wine }, { offset: 1, color: to || P.gold }];
    return horizontal
      ? new echarts.graphic.LinearGradient(0, 0, 1, 0, stops)
      : new echarts.graphic.LinearGradient(0, 0, 0, 1, stops);
  }

  /* ---------- 坐标轴快捷构造 ---------- */
  function mergeAxis(type, extra) {
    extra = extra || {};
    var A = global.AXIS_STYLE || {};
    var out = Object.assign({}, A, extra);
    out.type = type;
    out.axisLabel = Object.assign({}, A.axisLabel || {}, extra.axisLabel || {});
    out.splitLine = extra.splitLine === false
      ? false
      : Object.assign({}, A.splitLine || {}, (extra.splitLine && typeof extra.splitLine === 'object') ? extra.splitLine : {});
    out.axisLine = Object.assign({}, A.axisLine || {}, extra.axisLine || {});
    out.axisTick = Object.assign({}, A.axisTick || {}, extra.axisTick || {});
    out.nameTextStyle = Object.assign({}, A.nameTextStyle || {}, extra.nameTextStyle || {});
    return out;
  }
  function categoryAxis(data, extra) {
    return mergeAxis('category', Object.assign({ data: data }, extra || {}));
  }
  function valueAxis(extra) {
    return mergeAxis('value', extra || {});
  }

  /* ---------- 公共 option ---------- */
  function commonOption(overrides) {
    overrides = overrides || {};
    var base = {
      animationDuration: 800,
      animationDurationUpdate: 500,
      animationEasing: 'cubicOut',
      animationEasingUpdate: 'cubicOut',
      color: global.SERIES_COLORS,
      textStyle: {
        fontFamily: '"Microsoft YaHei","PingFang SC","Segoe UI",sans-serif',
        color: P.text
      },
      tooltip: {
        confine: true,
        backgroundColor: 'rgba(27,26,37,.92)',
        borderWidth: 0,
        padding: [10, 12],
        textStyle: { color: P.white, fontSize: 12, lineHeight: 18 },
        extraCssText: 'border-radius:8px;box-shadow:0 6px 18px rgba(20,20,40,.18);'
      },
      grid: { left: 16, right: 20, top: 48, bottom: 12, containLabel: true },
      legend: {
        show: false,
        top: 0, left: 'center', icon: 'roundRect', itemWidth: 12, itemHeight: 8,
        itemGap: 16, type: 'scroll',
        textStyle: { color: P.muted, fontSize: 12 },
        pageIconColor: P.wine, pageIconInactiveColor: P.line,
        pageTextStyle: { color: P.muted }
      }
    };
    var out = Object.assign({}, base, overrides);
    ['tooltip', 'grid', 'textStyle'].forEach(function (k) {
      if (overrides[k] && typeof overrides[k] === 'object') {
        out[k] = Object.assign({}, base[k], overrides[k]);
      }
    });
    if (overrides.legend && typeof overrides.legend === 'object') {
      var lg = Object.assign({}, base.legend, overrides.legend);
      /* 覆盖层指定了对侧定位时，移除默认 left/top 避免定位冲突 */
      if ('right' in overrides.legend && !('left' in overrides.legend)) delete lg.left;
      if ('left' in overrides.legend && !('right' in overrides.legend)) delete lg.right;
      if ('bottom' in overrides.legend && !('top' in overrides.legend)) delete lg.top;
      if ('top' in overrides.legend && !('bottom' in overrides.legend)) delete lg.bottom;
      if (!('show' in overrides.legend)) lg.show = true;
      out.legend = lg;
    } else if (overrides.legend === undefined) {
      out.legend = Object.assign({}, base.legend);
    }
    if (prefersReducedMotion()) {
      out.animationDuration = 0;
      out.animationDurationUpdate = 0;
    }
    return out;
  }

  /* ---------- 空态 ---------- */
  function showEmpty(el, text) {
    var inst = echarts.getInstanceByDom(el);
    if (inst) {
      registry.delete(inst);
      if (ro) ro.unobserve(el);
      if (!inst.isDisposed()) inst.dispose();
    }
    el.classList.remove('is-loading');
    el.classList.add('chart-empty');
    el.innerHTML = '<div class="empty-inner"><span class="empty-ico">∅</span><p>' +
      escapeHtml(text || '暂无该分组数据') + '</p></div>';
  }

  function clearEmpty(el) {
    if (el.classList.contains('chart-empty')) {
      el.classList.remove('chart-empty');
      el.innerHTML = '';
    }
  }

  /* ---------- 实例注册 + resize 防抖 ---------- */
  var ro = null;
  if (typeof ResizeObserver !== 'undefined') {
    var roHandler = debounce(function (entries) {
      entries.forEach(function (entry) {
        var inst = echarts.getInstanceByDom(entry.target);
        if (inst && !inst.isDisposed() && entry.target.offsetWidth > 0) inst.resize();
      });
    }, 150);
    ro = new ResizeObserver(roHandler);
  }

  function resizeAll() {
    registry.forEach(function (inst) {
      if (!inst.isDisposed()) inst.resize();
    });
  }
  var onWinResize = debounce(resizeAll, 150);
  global.addEventListener('resize', onWinResize);
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(function () { resizeAll(); });
  }
  global.addEventListener('pagehide', function () {
    registry.forEach(function (inst) {
      if (!inst.isDisposed()) inst.dispose();
    });
    registry.clear();
  });

  /* ---------- 初始化 / 更新 ---------- */
  function hasData(option) {
    if (!option || !Array.isArray(option.series)) return false;
    return option.series.some(function (s) {
      if (!s) return false;
      var d = s.data;
      if (Array.isArray(d)) return d.length > 0;
      return !!d;
    });
  }

  function initChart(id, option, opts) {
    opts = opts || {};
    var el = typeof id === 'string' ? document.getElementById(id) : id;
    if (!el) return null;
    clearEmpty(el);
    if (!hasData(option)) {
      showEmpty(el, opts.emptyText || '暂无该分组数据');
      return null;
    }
    var inst = echarts.getInstanceByDom(el);
    var existed = !!inst;
    if (!inst) inst = echarts.init(el, null, { renderer: 'canvas' });
    try {
      inst.setOption(commonOption(option), { notMerge: true });
    } catch (err) {
      if (global.console) console.error(err);
      showEmpty(el, opts.errorText || '数据加载失败，请刷新重试');
      return null;
    }
    el.classList.remove('is-loading');
    if (existed) {
      /* 数据更新：容器 300ms 淡入（PRD 7.2 / 8.1） */
      el.classList.remove('is-refreshing');
      void el.offsetWidth;
      el.classList.add('is-refreshing');
    }
    if (!registry.has(inst)) {
      registry.add(inst);
      if (ro) ro.observe(el);
    }
    return inst;
  }

  function bindClick(inst, handler) {
    if (!inst) return;
    inst.off('click');
    if (handler) inst.on('click', handler);
  }

  function bindZrClick(inst, handler) {
    if (!inst) return;
    var zr = inst.getZr();
    if (inst.__zrClick) zr.off('click', inst.__zrClick);
    inst.__zrClick = handler;
    if (handler) zr.on('click', handler);
  }

  /* ---------- 数字滚动 ---------- */
  function countUp(el, target, opts) {
    if (!el) return;
    opts = opts || {};
    var decimals = opts.decimals || 0;
    var duration = opts.duration == null ? 1200 : opts.duration;
    function fmt(v) {
      var s = Number(v).toFixed(decimals);
      if (opts.thousands !== false) {
        var parts = s.split('.');
        parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ',');
        s = parts.join('.');
      }
      return (opts.prefix || '') + s + (opts.suffix || '');
    }
    if (el._countRaf) cancelAnimationFrame(el._countRaf);
    target = Number(target) || 0;
    if (duration <= 0 || prefersReducedMotion()) {
      el.textContent = fmt(target);
      return;
    }
    var start = null;
    function tick(now) {
      if (start === null) start = now;
      var t = Math.min(1, (now - start) / duration);
      var e = 1 - Math.pow(1 - t, 3);
      el.textContent = fmt(target * e);
      if (t < 1) el._countRaf = requestAnimationFrame(tick);
      else el.textContent = fmt(target);
    }
    el._countRaf = requestAnimationFrame(tick);
  }

  /* ---------- 迷你趋势线 SVG（KPI / 回测误差） ---------- */
  function svgSpark(values, opts) {
    opts = opts || {};
    var w = opts.width || 96, h = opts.height || 34, pad = opts.pad || 3;
    var color = opts.color || P.wine;
    var vals = (values || []).map(Number).filter(function (v) { return !isNaN(v); });
    if (vals.length < 2) return '';
    var min = Math.min.apply(null, vals), max = Math.max.apply(null, vals);
    var span = (max - min) || 1;
    var step = (w - pad * 2) / (vals.length - 1);
    var pts = vals.map(function (v, i) {
      return [pad + i * step, h - pad - ((v - min) / span) * (h - pad * 2)];
    });
    var line = pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' ');
    var area = 'M' + pts[0][0].toFixed(1) + ',' + (h - pad) + ' ' + pts.map(function (p) {
      return 'L' + p[0].toFixed(1) + ',' + p[1].toFixed(1);
    }).join(' ') + ' L' + pts[pts.length - 1][0].toFixed(1) + ',' + (h - pad) + ' Z';
    var last = pts[pts.length - 1];
    return '<svg viewBox="0 0 ' + w + ' ' + h + '" width="' + w + '" height="' + h + '" role="img" aria-label="' +
      escapeHtml(opts.label || '趋势') + '">' +
      (opts.area === false ? '' : '<path d="' + area + '" fill="' + color + '" opacity=".10"/>') +
      '<polyline points="' + line + '" fill="none" stroke="' + color + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>' +
      '<circle cx="' + last[0].toFixed(1) + '" cy="' + last[1].toFixed(1) + '" r="2.6" fill="' + color + '"/></svg>';
  }

  /* ---------- 入场动画 ---------- */
  function animateIn() {
    if (prefersReducedMotion()) return;
    var nodes = document.querySelectorAll('.content .card, .content .kpi, .content .metric, .content .model-note');
    Array.prototype.forEach.call(nodes, function (el, i) {
      if (el.closest && el.closest('.metric-row')) {
        // metric 卡由 JS 动态重建，单独由页面触发
      }
      el.style.setProperty('--i', Math.min(i, 7));
      el.classList.add('anim-in');
    });
  }

  function ready(fn) {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fn);
    else fn();
  }

  /* 整页空态：隐藏内容区其它模块，显示 #pageEmpty */
  function setPageEmpty(show) {
    var content = document.getElementById('content');
    var box = document.getElementById('pageEmpty');
    if (!content || !box) return;
    content.classList.toggle('is-empty', !!show);
    if (show) box.removeAttribute('hidden');
    else box.setAttribute('hidden', '');
  }

  function sample(list, max, scoreFn) {
    if (!list || list.length <= max) return list || [];
    var scored = list.slice().sort(function (a, b) { return (scoreFn ? scoreFn(b) : 0) - (scoreFn ? scoreFn(a) : 0); });
    var keep = scored.slice(0, Math.floor(max * 0.2));
    var keepSet = new Set(keep);
    var rest = list.filter(function (x) { return !keepSet.has(x); });
    var need = max - keep.length;
    var step = rest.length / need;
    var sampled = [];
    for (var i = 0; i < need; i++) sampled.push(rest[Math.floor(i * step)]);
    return keep.concat(sampled);
  }

  global.Chart = {
    init: initChart,
    commonOption: commonOption,
    bindClick: bindClick,
    bindZrClick: bindZrClick,
    countUp: countUp,
    svgSpark: svgSpark,
    animateIn: animateIn,
    ready: ready,
    setPageEmpty: setPageEmpty,
    resizeAll: resizeAll,
    debounce: debounce,
    showEmpty: showEmpty,
    clearEmpty: clearEmpty,
    categoryAxis: categoryAxis,
    valueAxis: valueAxis,
    mergeAxis: mergeAxis,
    grad: grad,
    hexA: hexA,
    fmtNum: fmtNum,
    fmtWan: fmtWan,
    fmtPct: fmtPct,
    truncate: truncate,
    escapeHtml: escapeHtml,
    sample: sample,
    prefersReducedMotion: prefersReducedMotion,
    registry: registry
  };
})(window);
