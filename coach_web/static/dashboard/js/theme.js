/* ========== Coach 数据分析系统 · 全站唯一色板与语义色 ==========
 * 与 dashboard.css :root 变量一一对应；模板内不再写死十六进制色值。
 */
(function (global) {
  'use strict';

  var PALETTE = {
    wine: '#7a1f2b',
    wineDark: '#5c1620',
    wineSoft: '#a3323f',
    gold: '#c5a880',
    goldSoft: '#d8a05a',
    blue: '#3b6fb6',
    green: '#2f9e6e',
    orange: '#e08a3c',
    red: '#c0392b',
    ink: '#1b1a25',
    ink2: '#252333',
    text: '#2b2b33',
    muted: '#8a8a99',
    line: '#ececf1',
    card: '#ffffff',
    bg: '#f4f5f8',
    white: '#ffffff',
    zebra: '#fafafa',
    blueLight: '#9db8d8',
    grayLine: '#c9c7d3',
    grayBlue: '#b9c9de',
    goldDark: '#8a6d3b',
    heatDark: '#5a4a53',
    /* 热力图 低 → 高 渐变色阶 */
    heatRange: ['#f6f1ef', '#e8d3bd', '#c5a880', '#a3323f', '#7a1f2b']
  };

  /* 多系列默认取色顺序（≤10 项按序取） */
  var SERIES_COLORS = [
    PALETTE.wine, PALETTE.gold, PALETTE.blue, PALETTE.green, PALETTE.orange,
    PALETTE.wineSoft, PALETTE.goldSoft, PALETTE.muted, '#8e6fb0', '#5aa9c2'
  ];

  /* 品类固定色：全站同品类同色 */
  var CATEGORY_COLOR = {
    '包袋': PALETTE.wine,
    '香水': PALETTE.gold,
    '围巾丝巾': PALETTE.blue,
    '钱包卡包': PALETTE.green,
    '手表': PALETTE.orange,
    '首饰': '#8e6fb0',
    '腰带': '#5aa9c2',
    '其他配饰': PALETTE.muted,
    '服饰': '#b05a6f',
    '鞋靴': '#6b5b48',
    '未分类': '#b9b7c8'
  };

  /* 价格带固定色：低 → 高：金 → 橙 → 酒红 → 浅红 → 蓝 */
  var BAND_COLOR = {
    '0-500': PALETTE.gold,
    '500-1000': PALETTE.orange,
    '1000-2000': PALETTE.wine,
    '2000-3000': PALETTE.wineSoft,
    '3000+': PALETTE.blue
  };

  /* 词云分组固定色 */
  var GROUP_COLOR = {
    '包型背法': PALETTE.wine,
    '系列': PALETTE.blue,
    '材质颜色': PALETTE.gold,
    '其他': '#8e8e9c'
  };

  /* 通用坐标轴 / 分割线样式 */
  var AXIS_STYLE = {
    axisLine: { lineStyle: { color: PALETTE.line } },
    axisTick: { show: false },
    axisLabel: { color: PALETTE.muted, fontSize: 11 },
    nameTextStyle: { color: PALETTE.muted, fontSize: 11 },
    splitLine: { lineStyle: { color: '#f0f0f4', type: 'dashed' } }
  };

  global.PALETTE = PALETTE;
  global.SERIES_COLORS = SERIES_COLORS;
  global.CATEGORY_COLOR = CATEGORY_COLOR;
  global.BAND_COLOR = BAND_COLOR;
  global.GROUP_COLOR = GROUP_COLOR;
  global.AXIS_STYLE = AXIS_STYLE;
})(window);
