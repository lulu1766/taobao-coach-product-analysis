/* ========== Coach 数据分析系统 · 全局筛选状态 + 前端聚合 ==========
 * 数据来源：window.COACH_PRODUCTS（服务端注入的 352 条商品明细）
 * 状态：{ category, channel, band, priceRange, keyword }
 * - query(ignore) 按需忽略某些维度（用于跨图联动时保留全貌并高亮选中项）
 * - set(patch) 更新筛选 → 同步筛选条 → 同步 URL → 通知所有订阅者
 */
(function (global) {
  'use strict';

  var ALL = Array.isArray(global.COACH_PRODUCTS) ? global.COACH_PRODUCTS : [];
  var OPTIONS = global.COACH_FILTERS || { category: [], channel: [], band: [] };
  var META = global.COACH_META || { updated: '', total: ALL.length };
  var FILTER_KEYS = ['category', 'channel', 'band'];
  var listeners = [];

  var byId = {};
  ALL.forEach(function (p) { byId[p.pid] = p; });

  var filter = { category: null, channel: null, band: null, priceRange: null, keyword: null };

  /* URL 初始状态 */
  try {
    var params = new URLSearchParams(global.location.search);
    FILTER_KEYS.forEach(function (k) {
      var v = params.get(k);
      if (v) filter[k] = v;
    });
  } catch (e) { /* 忽略 */ }

  function round1(v) { return Math.round(v * 10) / 10; }

  function quantile(sorted, q) {
    if (!sorted.length) return 0;
    var pos = (sorted.length - 1) * q;
    var lo = Math.floor(pos);
    var hi = Math.min(lo + 1, sorted.length - 1);
    return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
  }

  function query(ignore) {
    if (ignore && !Array.isArray(ignore) && Array.isArray(ignore.ignore)) ignore = ignore.ignore;
    ignore = ignore || [];
    var ig = new Set(ignore);
    return ALL.filter(function (p) {
      for (var i = 0; i < FILTER_KEYS.length; i++) {
        var k = FILTER_KEYS[i];
        var field = k === 'band' ? 'price_band' : k;
        if (!ig.has(k) && filter[k] && p[field] !== filter[k]) return false;
      }
      if (!ig.has('priceRange') && filter.priceRange) {
        if (p.price < filter.priceRange[0] || p.price > filter.priceRange[1]) return false;
      }
      if (!ig.has('keyword') && filter.keyword) {
        var map = global.COACH_KEYWORD_MAP;
        if (map && map[filter.keyword]) {
          if ((map[filter.keyword] || []).indexOf(p.pid) === -1) return false;
        } else if (p.name.toLowerCase().indexOf(String(filter.keyword).toLowerCase()) === -1) {
          return false;
        }
      }
      return true;
    });
  }

  function filtered() { return query([]); }

  function kpi(list) {
    var n = list.length;
    if (!n) {
      return {
        total_cnt: 0, total_sales: 0, avg_price: 0, median_price: 0, p25: 0, p75: 0,
        min_price: 0, max_price: 0, zero_cnt: 0, zero_pct: 0, active_cnt: 0,
        active_rate: 0, avg_sales: 0, top10_sales: 0, top10_pct: 0, cat_cnt: 0, ch_cnt: 0
      };
    }
    var sales = list.map(function (p) { return p.sales; });
    var prices = list.map(function (p) { return p.price; }).sort(function (a, b) { return a - b; });
    var totalSales = sales.reduce(function (a, b) { return a + b; }, 0);
    var top10Sales = sales.slice().sort(function (a, b) { return b - a; }).slice(0, 10)
      .reduce(function (a, b) { return a + b; }, 0);
    var zero = sales.filter(function (s) { return s === 0; }).length;
    var active = n - zero;
    return {
      total_cnt: n,
      total_sales: totalSales,
      avg_price: Math.round(prices.reduce(function (a, b) { return a + b; }, 0) / n),
      median_price: Math.round(quantile(prices, 0.5)),
      p25: Math.round(quantile(prices, 0.25)),
      p75: Math.round(quantile(prices, 0.75)),
      min_price: prices[0],
      max_price: prices[n - 1],
      zero_cnt: zero,
      zero_pct: round1(zero / n * 100),
      active_cnt: active,
      active_rate: round1(active / n * 100),
      avg_sales: Math.round(totalSales / n),
      top10_sales: top10Sales,
      top10_pct: totalSales ? round1(top10Sales / totalSales * 100) : 0,
      cat_cnt: new Set(list.map(function (p) { return p.category; })).size,
      ch_cnt: new Set(list.map(function (p) { return p.channel; })).size
    };
  }

  /* 分组聚合：keyFn -> 值 */
  function groupSum(list, keyFn, valFn) {
    var m = {};
    list.forEach(function (p) {
      var k = keyFn(p);
      m[k] = (m[k] || 0) + (valFn ? valFn(p) : 1);
    });
    return m;
  }

  /* ---------- 状态变更 ---------- */
  function hasActive() {
    return !!(filter.category || filter.channel || filter.band || filter.priceRange || filter.keyword);
  }

  function syncUrl() {
    try {
      var url = new URL(global.location.href);
      FILTER_KEYS.forEach(function (k) {
        if (filter[k]) url.searchParams.set(k, filter[k]);
        else url.searchParams.delete(k);
      });
      global.history.replaceState(null, '', url.pathname + (url.searchParams.toString() ? '?' + url.searchParams.toString() : '') + url.hash);
    } catch (e) { /* 忽略 */ }
  }

  function emit() {
    listeners.forEach(function (fn) {
      try { fn(filter); } catch (e) { if (global.console) console.error(e); }
    });
  }

  function set(patch) {
    Object.keys(patch || {}).forEach(function (k) {
      if (!(k in filter)) return;
      var v = patch[k];
      filter[k] = (v === '' || v === undefined) ? null : v;
    });
    syncFilterBar();
    syncUrl();
    emit();
  }

  function reset() {
    filter.category = null;
    filter.channel = null;
    filter.band = null;
    filter.priceRange = null;
    filter.keyword = null;
    syncFilterBar();
    syncUrl();
    emit();
  }

  function onChange(fn) { if (typeof fn === 'function') listeners.push(fn); }

  /* ---------- 筛选条 UI ---------- */
  var els = {};

  function fillSelect(sel, options, placeholder) {
    if (!sel) return;
    sel.innerHTML = '';
    var o0 = document.createElement('option');
    o0.value = '';
    o0.textContent = placeholder;
    sel.appendChild(o0);
    (options || []).forEach(function (name) {
      var o = document.createElement('option');
      o.value = name;
      o.textContent = name;
      sel.appendChild(o);
    });
  }

  function chip(text, onClear, title) {
    var span = document.createElement('span');
    span.className = 'filter-chip';
    span.title = title || ('点击移除：' + text);
    span.innerHTML = '<span>' + Chart.escapeHtml(text) + '</span><button type="button" aria-label="移除筛选">×</button>';
    span.querySelector('button').addEventListener('click', onClear);
    return span;
  }

  function syncFilterBar() {
    if (!els.bar) return;
    if (els.category) els.category.value = filter.category || '';
    if (els.channel) els.channel.value = filter.channel || '';
    if (els.band) {
      els.band.value = filter.band || '';
      els.band.disabled = !!filter.priceRange;
      els.band.title = filter.priceRange ? '当前已按直方图框选价格区间筛选，清除框选后可切换价格带' : '';
    }
    if (els.reset) els.reset.disabled = !hasActive();

    if (els.chips) {
      els.chips.innerHTML = '';
      if (filter.priceRange) {
        els.chips.appendChild(chip('价格区间：¥' + Chart.fmtNum(filter.priceRange[0]) + '–¥' + Chart.fmtNum(filter.priceRange[1]),
          function () { set({ priceRange: null }); }));
      }
      if (filter.keyword) {
        els.chips.appendChild(chip('关键词：' + filter.keyword, function () { set({ keyword: null }); }));
      }
    }

    if (els.meta) {
      var count = filtered().length;
      var total = META.total || ALL.length;
      els.meta.innerHTML = '<span class="meta-dot"></span>数据更新 ' + Chart.escapeHtml(META.updated || '—') +
        ' · 样本 <b>' + count + '</b>' + (count !== total ? ' / ' + total : '') + ' 款';
    }
  }

  function initFilterBar() {
    els.bar = document.getElementById('filterBar');
    if (!els.bar) return;
    els.category = document.getElementById('fCategory');
    els.channel = document.getElementById('fChannel');
    els.band = document.getElementById('fBand');
    els.reset = document.getElementById('filterReset');
    els.meta = document.getElementById('filterMeta');
    els.chips = document.getElementById('filterChips');

    fillSelect(els.category, OPTIONS.category, '全部品类');
    fillSelect(els.channel, OPTIONS.channel, '全部渠道');
    fillSelect(els.band, OPTIONS.band, '全部价格带');

    if (els.category) els.category.addEventListener('change', function () { set({ category: this.value || null }); });
    if (els.channel) els.channel.addEventListener('change', function () { set({ channel: this.value || null }); });
    if (els.band) els.band.addEventListener('change', function () { set({ band: this.value || null }); });
    if (els.reset) els.reset.addEventListener('click', reset);

    syncFilterBar();
  }

  /* 浏览器前进/后退同步（仅分析页筛选参数） */
  global.addEventListener('popstate', function () {
    var changed = false;
    try {
      var p = new URLSearchParams(global.location.search);
      FILTER_KEYS.forEach(function (k) {
        var v = p.get(k) || null;
        if (filter[k] !== v) { filter[k] = v; changed = true; }
      });
    } catch (e) { /* 忽略 */ }
    if (changed) { syncFilterBar(); emit(); }
  });

  initFilterBar();

  global.Store = {
    all: ALL,
    options: OPTIONS,
    meta: META,
    filter: filter,
    byId: byId,
    query: query,
    filtered: filtered,
    kpi: kpi,
    quantile: quantile,
    groupSum: groupSum,
    set: set,
    reset: reset,
    onChange: onChange,
    hasActive: hasActive,
    syncFilterBar: syncFilterBar
  };
})(window);
