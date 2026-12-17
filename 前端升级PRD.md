# Coach 商品数据分析系统 · 前端体验升级 PRD 与设计说明

| 项 | 内容 |
|---|---|
| 文档版本 | v1.0 |
| 编写日期 | 2026-12-17 |
| 文档类型 | 设计说明 / 开发落地规范（配套 `前端升级建议稿`） |
| 适用范围 | `coach_web/dashboard` 下 6 个页面：总览 / 价格 / 品类 / 渠道 / 词云 / LSTM 预测 |
| 硬约束 | ① 保留酒红 `#7a1f2b` + 金 `#c5a880` + 深墨 `#1b1a25` 品牌色；② 不改造数据口径、不编造数据；③ 前端资源保持本地引入（`static/dashboard/js/`），不新增 CDN 依赖；④ 新增图表类型全部使用 ECharts 内置能力或已有 `echarts-wordcloud`，**不引入新库** |
| 关联代码 | `dashboard/templates/dashboard/*.html`、`static/dashboard/css/dashboard.css`、`dashboard/views.py`、`dashboard/models.py` |

---

## 1. 背景与目标

### 1.1 现状诊断

**已经成立、不要推翻的部分**

| 维度 | 现状 |
|---|---|
| 品牌调性 | 酒红 / 金 / 深墨三色准确，主区 `#f4f5f8` 浅灰底保证可读 |
| 信息架构 | 左侧深色导航 + 顶栏 + 卡片栅格，6 页分页清晰 |
| 图表底子 | 已有柱线双轴、环形饼图、漏斗、直方图、散点、堆叠柱、条形、词云、预测折线 |
| 基础交互 | tooltip、表格 hover、预测页 tab 切换、窗口 resize 均已有 |

**核心短板（"看起来像静态报表"的根因）**

1. **图表语言重复**：多数页面是"柱状 + 饼图 + 表格"，缺少交叉、分布、流向、排名、多指标画像类图表。
2. **交互停在"看图"**：只有单图 tooltip，没有跨图联动、点击下钻、图例联动、全局筛选。
3. **动效几乎为零**：全部使用 ECharts 默认动画；无入场、数字滚动、骨架屏、更新过渡。
4. **KPI 卡为写死数字**：无副指标图形，且**当前 `index.html` 中的 4 个 KPI 数值是硬编码文本，并未使用 `views.py` 已计算的 `kpi` 上下文**。
5. **色值散落硬编码**：饼图色板在 `index.html`、`category.html` 各写一遍；`#a3323f / #c56b5a / #d8a05a / #8e6fb0` 等未入 token；语义色（涨/跌）未定义。
6. **状态不同步**：预测页 `render('整体')` 只在内存中切换，刷新丢状态；无全局过滤；窄屏侧边栏不折叠。
7. **边界状态缺失**：无加载态、空态、长标题截断；tooltip 单位与口径不统一。

### 1.2 升级目标

> 在不改变酒红 / 金 / 深墨品牌色的前提下，把静态"图表报表"升级为**可探索、可联动、有动效反馈的数据分析工作台**：信息分层清晰，悬停有反馈，点击可下钻，图表类型匹配业务问题，整体质感精致、留白克制。

### 1.3 成功标准（可验收）

| 维度 | 验收口径 |
|---|---|
| 视觉一致性 | 全站模板内不再出现写死的十六进制色值；颜色只来自 CSS 变量或 `PALETTE` |
| 图表丰富度 | 新增热力图、气泡散点、箱线图、雷达图、桑基图、玫瑰图、sparkline、进度环共 8 种视觉语言；单页图表 ≤ 6 张 |
| 可交互 | 任意分析页切换全局筛选后，KPI 卡与图表在同一帧内联动刷新；预测页 tab 状态可刷新恢复、可分享、可后退 |
| 有反馈 | 卡片悬浮、表格行悬浮、图表 hover 均有 0.18s 过渡；首屏入场动画与数字滚动可见 |
| 兜底完备 | 筛选结果为空、接口无数据、窄屏（<1024px）均有明确形态 |

### 1.4 范围边界

- **本期做**：前端样式体系、图表配置抽离、筛选与联动、动效、响应式、空/加载态，以及支撑新图表所必需的 `views.py` 聚合字段扩展。
- **本期不做**：更换配色或整体视觉风格、重写后端数据管道、引入 Vue/React 等前端框架、引入新图表库、3D 图表、仪表盘堆砌。

---

## 2. 现状代码盘点（开发对照基线）

### 2.1 文件与职责

| 文件 | 职责 | 本期改动方向 |
|---|---|---|
| `dashboard/templates/dashboard/base.html` | 布局骨架：侧边栏、顶栏、`{% block content/scripts %}` | 新增筛选条占位、侧边栏金色选中条、汉堡按钮、公共脚本引入 |
| `static/dashboard/css/dashboard.css` | 全部样式，`:root` 已有 12 个变量 | 补齐 token、卡片三段结构、动效关键帧、断点与抽屉 |
| `static/dashboard/js/echarts.min.js` | ECharts 5 本地文件 | 不动 |
| `static/dashboard/js/echarts-wordcloud.min.js` | 词云插件 | 不动 |
| `dashboard/views.py` | 6 个视图：ORM 聚合 → JSON 注入模板 | 新增聚合字段；KPI 改为动态注入 |
| `dashboard/models.py` | `Product / MonthlySales / SalesForecast / ModelMetric` | 仅预测区间相关字段有扩展需要（见 9.5） |
| `dashboard/templates/dashboard/{index,price,category,channel,wordcloud,forecast}.html` | 每页 100–140 行，内联 CSS 图表格 | 改为调用公共配置，仅保留数据与页面专属逻辑 |

### 2.2 六页图表容器清单

| 页面 | 路由 | 模板 | 现有容器 ID（类型） | 注入数据变量 |
|---|---|---|---|---|
| 数据总览 | `/` | `index.html` | `#top10`（柱线双轴）、`#pie`（环形饼）、`#funnel`（漏斗）；KPI ×4（**硬编码**） | `top10_data` `pie_data` `funnel_data` `kpi`（**模板未使用**） |
| 价格分析 | `/price/` | `price.html` | `#hist`（直方柱）、`#scatter`（单色散点）、`#bandCnt`（柱）、`#bandShare`（柱）+ 结论表 `t-c0..t-r4` | `hist_data` `bands` `counts` `sales` `share` `scatter_data` |
| 品类分析 | `/category/` | `category.html` | `#catSales`（柱线双轴）、`#catPie`（环形饼）、`#subBar`（横向条）+ `#catTable` | `cats` `counts` `sales` `avg` `avg_price` `sub_names` `sub_sales` `sub_counts` |
| 渠道分析 | `/channel/` | `channel.html` | `#chSales`（柱）、`#chAvg`（柱 + `graphic` 文字标注）、`#stack`（堆叠柱）+ `#chTable` | `names` `counts` `sales` `avg` `avg_price` `stack_data` |
| 商品词云 | `/wordcloud/` | `wordcloud.html` | `#cloud`（wordCloud，随机取色）、`#kwBar`（横向条） | `cloud_data` `names` `counts` |
| LSTM 预测 | `/forecast/` | `forecast.html` | `#forecastChart`（历史实线 + 预测虚线 + `markArea` 预测区间）、`#metrics`（4 张指标卡，JS 拼接）、`#predTable` | `series_data` `metric_data` |

### 2.3 基线问题定位（开发改造时逐条销项）

| # | 位置 | 问题 |
|---|---|---|
| B1 | `index.html` L7–L27 | KPI 写死 `352 / 14.5 / 1,209 / 73.5`，与 `views.py` 传入的 `kpi` 脱节；筛选联动无法生效 |
| B2 | `index.html` L85、`category.html` L63、`channel.html` L85、`price.html` L84/99、`wordcloud.html` L41 | 色板 / 渐变硬编码，同一语义多页不同色 |
| B3 | 每个模板末尾 | `window.addEventListener('resize', ...)` 重复绑定、无防抖，窗口拖动时重复全量重绘 |
| B4 | `forecast.html` L128–L135 | `render('整体')` 固定初始值；tab 仅切 class，不写 URL |
| B5 | `base.html` L45 | 数据周期/来源说明放在侧边栏底部，信息层级低且与筛选条右侧的"更新时间 + 样本量"重复 |
| B6 | 全部模板 | 图表容器无加载骨架、无空态文案；`views.py` 聚合为空时前端直接渲染空坐标轴 |
| B7 | `channel.html` L78–L81 | 结论文字用 `graphic` 写进图表坐标系，窄屏/缩放时与图形重叠 |

---

## 3. 数据可用性与口径约束（决定哪些设计能做）

写方案前必须先对齐数据事实，否则会出现"图很好看但数是编的"。

**可用维度（`Product`，352 条快照，采集日 2026-09-22）**

| 维度 | 取值 | 可支撑的新图 |
|---|---|---|
| `category` | 包袋、香水、围巾丝巾、钱包卡包、手表、首饰、腰带、其他配饰、服饰、鞋靴（10 类） | 热力图、雷达图、玫瑰图、堆叠柱、桑基 |
| `channel` | 官方奥莱、平台自营、未知、海外代购、奥莱店、专柜渠道、官方旗舰（7 类） | 气泡散点、热力图、桑基、漏斗 |
| `price_band` | `0-500 / 500-1000 / 1000-2000 / 2000-3000 / 3000+`（5 档，`views.BAND_ORDER`） | 箱线图、堆叠柱、热力图、桑基 |
| `sub_category` | 托特、流浪、波士顿包、女士香水等 | 小分类 TOP10、下钻明细 |
| 数值字段 | `price`、`sales`（含 0 销量） | 直方图、散点、箱线图、占比环 |

**可用时间序列**

- `MonthlySales`：整体 / 包袋 / 香水 / 其他配饰 × 24 个月（96 条，按季节因子构造的月度序列）。
- `SalesForecast`：同上 4 个对象 × 未来 6 个月（24 条，仅 `predicted_sales`）。
- `ModelMetric`：4 个对象的 MAE / MAPE / RMSE / 样本数 / 轮次（汇总值）。

**三条必须遵守的约束**

1. **商品数据是单次截面快照**，没有历史快照。因此"时间范围"筛选器**不放全局筛选条**（放了也筛不出东西），只在预测页作为"预测窗口 / 对比对象"控件存在。
2. **KPI 卡不做虚假的同比/环比箭头**。商品指标没有上期值可对比，KPI 副指标改用**真实可算的结构指标**：占比环、分位条、集中度、动销率。只有预测页的指标卡与预测明细表存在可计算的环比 / 回测误差。
3. **预测置信区间与回测误差折线当前无现成数据**，需按 9.5 节扩展后端；在真实残差数据接入前，若用演示口径（如 `预测值 × (1 ± 1.28 × MAPE)`），必须在图注和脚注中明确标注"演示口径"。

---

## 4. 设计 Token 与色板规范

### 4.1 CSS 变量（`dashboard.css :root`）

保留现有变量，新增标注 ★ 的项：

```css
:root {
  /* 品牌 */
  --wine: #7a1f2b;
  --wine-dark: #5c1620;
  --wine-soft: #a3323f;        /* ★ 渐变浅端，替代散落的 #a3323f */
  --gold: #c5a880;
  --gold-soft: #d8a05a;        /* ★ 渐变暖端，替代 #d8a05a */
  --gold-line: rgba(197,168,128,.55); /* ★ 卡片悬浮描边 */
  --ink: #1b1a25;
  --ink-2: #252333;
  /* 中性 */
  --bg: #f4f5f8;
  --card: #ffffff;
  --text: #2b2b33;
  --muted: #8a8a99;
  --line: #ececf1;
  --text-on-dark: #cfcddb;     /* ★ 侧栏文字 */
  /* 语义 */
  --blue: #3b6fb6;             /* 中性信息 / 预测 / 对照系列 */
  --green: #2f9e6e;            /* 正向：增长、动销好 */
  --orange: #e08a3c;           /* 过渡 / 第三档警示 */
  --red: #c0392b;              /* ★ 负向：下滑、零动销、警戒 */
  /* 形状与阴影 */
  --radius-card: 12px;         /* ★ */
  --radius-tag: 10px;          /* ★ */
  --shadow-card: 0 2px 10px rgba(20,20,40,.05);      /* ★ */
  --shadow-hover: 0 8px 22px rgba(20,20,40,.10);     /* ★ */
  --ease: cubic-bezier(.22,.61,.36,1);               /* ★ ease-out 通用 */
  --dur-fast: .18s;            /* ★ hover */
  --dur-mid: .30s;             /* ★ 筛选刷新 / 淡入 */
}
```

### 4.2 JS 色板单一来源（`static/dashboard/js/theme.js`）

```js
// 与 CSS 变量一一对应，全站唯一色板来源
const PALETTE = {
  wine: '#7a1f2b', wineDark: '#5c1620', wineSoft: '#a3323f',
  gold: '#c5a880', goldSoft: '#d8a05a',
  blue: '#3b6fb6', green: '#2f9e6e', orange: '#e08a3c', red: '#c0392b',
  ink: '#1b1a25', muted: '#8a8a99', line: '#ececf1', text: '#2b2b33',
};
// 多系列取色顺序（不超过 10 项时按序取；超出走循环 + 降低透明度，不另造新色）
const SERIES_COLORS = [
  PALETTE.wine, PALETTE.gold, PALETTE.blue, PALETTE.green, PALETTE.orange,
  PALETTE.wineSoft, PALETTE.goldSoft, PALETTE.muted, '#8e6fb0', '#5aa9c2',
];
// 品类固定色映射：全站同品类同色（饼图、散点、堆叠、热力图文字色均引用它）
const CATEGORY_COLOR = {
  '包袋': PALETTE.wine, '香水': PALETTE.gold, '围巾丝巾': PALETTE.blue,
  '钱包卡包': PALETTE.green, '手表': PALETTE.orange, '首饰': '#8e6fb0',
  '腰带': '#5aa9c2', '其他配饰': PALETTE.muted, '服饰': '#b05a6f', '鞋靴': '#6b5b48',
};
// 价格带 5 档固定色序：从低到高 酒红→浅红→橙→金→蓝（与渠道堆叠柱一致）
const BAND_COLOR = {
  '0-500': PALETTE.gold, '500-1000': PALETTE.orange, '1000-2000': PALETTE.wine,
  '2000-3000': PALETTE.wineSoft, '3000+': PALETTE.blue,
};
```

### 4.3 用色规则

1. **语义色只表语义**：`--green / --red` 只用于涨跌、正负向、动销状态；不作为普通系列色（价格带柱的绿色渐变改为 `--blue` 或 `--gold`，避免"绿色=好"的误读）。
2. **同一实体全站同色**：品类用 `CATEGORY_COLOR`，价格带用 `BAND_COLOR`，预测系列固定 `--blue`，历史系列固定 `--wine`。
3. **单系列默认酒红**，多系列按 `SERIES_COLORS` 顺序取。
4. **禁止**：3D 柱/饼、霓虹发光、彩虹色板、在同一张图里使用超过 7 个高饱和色。
5. 重点高亮统一用 `emphasis: { focus: 'series' }`（单系列图用 `focus: 'self'`），其余系列 `blur` 置灰，不额外加发光。

---

## 5. 布局与信息架构

### 5.1 全局筛选条（P0 骨架，P1 全量联动）

**位置**：`base.html` 顶栏下方、`<main class="content">` 顶部，`position: sticky; top: 62px`，白底、底部 1px `--line` 分隔，高度 52px。

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ 品类 [全部 ▾]  渠道 [全部 ▾]  价格带 [全部 ▾]   [重置]     数据更新 2026-09-22 · 样本 352 款 │
└──────────────────────────────────────────────────────────────────────────────┘
```

| 控件 | 选项来源 | 多选 | 默认 | 作用范围 |
|---|---|---|---|---|
| 品类 | `Product.category` 去重（10 类） | 否（单选 + "全部"） | 全部 | 总览 / 价格 / 品类 / 渠道 / 词云 |
| 渠道 | `Product.channel` 去重（7 类） | 否 | 全部 | 总览 / 价格 / 品类 / 渠道 |
| 价格带 | `views.BAND_ORDER` | 否 | 全部 | 总览 / 价格 / 品类 / 渠道 |
| 时间范围 | **不提供**（见第 3 节） | — | — | 预测页内的窗口控件单独处理 |
| 右侧标签 | 服务端注入：采集日期 + 当前筛选后的样本量 | — | — | 所有页 |

- 半联动说明：**品类页**选品类后等价于聚焦该品类；**渠道页**选渠道后同理；词云页仅品类/渠道筛选影响词频统计。
- 筛选切换后：所有订阅图表以 300ms 淡入更新（`notMerge: false`），KPI 数字重新滚动，样本量标签同步变化。
- 筛选结果为空时整块内容区显示空态（见 8.4），筛选条仍可操作。
- 原 `base.html` 侧边栏底部 `.sidebar-footer` 的静态数据说明移除，信息合并到筛选条右侧标签；侧边栏底部只保留版本号。

### 5.2 卡片栅格规范

- 沿用 `.grid` 体系：`.g-1`（全宽）、`.g-2`（1:1）、`.g-3`（1:1:1，仅 KPI 类）、`.g-21`（2:1）。
- 栅格间距、卡片外边距统一 **18px**；卡片内边距 **18px 20px**；同排卡片 `align-items: stretch` 顶边对齐，图表区用固定高度类（`.chart: 340px`、`.chart.tall: 400px`、`.chart.short: 300px`）保证不参差。
- **同一页面最多 6 张图**；次级结论下沉到表格或 `<details>` 折叠区。

**卡片三段结构（所有图表卡片统一 DOM）**

```html
<section class="card">
  <header class="card-hd">
    <h3>标题</h3>
    <div class="card-tools"><!-- 图例 / 维度切换 / 提示，可选 --></div>
  </header>
  <div id="chartId" class="chart"></div>
  <footer class="card-ft">口径 / 样本量 / 单位</footer>
</section>
```

### 5.3 视觉规格

| 元素 | 规格 |
|---|---|
| 卡片 | 白底、`border: 1px solid var(--line)`、`border-radius: 12px`、`box-shadow: var(--shadow-card)` |
| 卡片悬浮 | `transform: translateY(-2px)`、`box-shadow: var(--shadow-hover)`、`border-color: var(--gold-line)`，过渡 `var(--dur-fast) var(--ease)` |
| 标题栏 | 左侧 3px 酒红竖条（保留现有 `h3` 实现并改为 `.card-hd h3`），标题 15px / 700 / `--ink`；右上角工具区与标题基线对齐；标题栏下间距 14px |
| KPI 大数字 | 30px / 700 / `--ink` / `font-variant-numeric: tabular-nums` |
| 指标名 | 13px `--muted` |
| 正文 / 表格 | 14px / 13px，表格数字列右对齐并 `tabular-nums` |
| 脚注 | 12px `--muted`，固定在卡片底部（`margin-top: auto`） |
| 坐标轴 | 轴标签 11px `#8a8a99`；轴线 `#ececf1`；`splitLine` 虚线 `#f0f0f4`，不抢主数据 |
| 图表距标题 | 14px（由卡片结构保证） |
| 侧边栏 | 保留深色渐变 `--ink → #15141d`；可叠加 `rgba(197,168,128,.04)` 细噪点纹理（可选，不强制） |

### 5.4 导航与状态

- 当前项 `.menu-item.on` 保留酒红渐变，增加 `border-left: 3px solid var(--gold)`（用 `box-shadow: inset 3px 0 0 var(--gold)` 实现，避免布局位移），文字白色。
- 非当前项 hover：`background: rgba(255,255,255,.06)`、文字 `#fff`，过渡 0.18s。
- 分组标题 `.menu-group` 保留。
- **窄屏抽屉**：`<1024px` 时侧边栏 `transform: translateX(-100%)`，顶栏左侧出现汉堡按钮，展开加遮罩层，点遮罩或菜单项关闭；主区 `margin-left: 0`。

### 5.5 响应式断点

| 断点 | 布局 |
|---|---|
| ≥1200px | 侧栏 232px 固定；KPI 4 列；`.g-2 / .g-21` 保持双栏 |
| 1024–1200px | KPI 2 列；`.g-2 / .g-21` 单栏；图表高度随卡片自适应（`tall → 360px`） |
| <1024px | 侧栏抽屉化；内容区左右 padding 16px；KPI 2 列（<640px 单列）；筛选条下拉横向滚动 |

---

## 6. 图表体系与选型

### 6.1 选型原则

- 一个业务问题对应一种最合适的视觉语言：**结构占比**用环形/玫瑰，**交叉密度**用热力图，**排名**用横向条，**二维定位**用气泡散点，**分布形态**用直方/箱线，**多指标画像**用雷达，**流向**用桑基，**趋势与不确定性**用折线 + 区间带。
- 同一页面相同视觉语言 ≤ 2 次。
- 所有图表必须配置：`emphasis`、自定义 `tooltip`、统一 `animationDuration: 800`、`animationEasing: 'cubicOut'`、空态、脚注口径。

### 6.2 分页图表清单

> 图例：`保留` = 现有图仅按规范改造样式与交互；`升级` = 现有容器上替换/增强为新的视觉方案；`新增` = 新容器与后端口径。

#### 6.2.1 数据总览 `/`

| 容器 ID | 状态 | 图表 | 数据来源（字段） | 关键配置 | 交互 |
|---|---|---|---|---|---|
| KPI ×4 | 升级 | 数字滚动 + 副指标微图 | `views.index` 的 `kpi`（**必须绑定，不能硬编码**） | 见 6.3.7 | 悬浮显示口径说明 |
| `#top10` | 保留 + 规范 | 柱线双轴 | `top10_data`（names/sales/prices） | 柱酒红渐变→金、线 `--blue`；`xAxis` 标签 `width:72, overflow:'truncate'` | 点柱 → 高亮并在 tooltip 显示完整标题；hover `focus:'series'` |
| `#catHeat`（新） | 新增 | 品类 × 渠道热力图 | 352 条聚合 `category × channel` 销售额或款数（可切指标） | `visualMap` 连续色（浅灰 → 酒红，`inRange.color: ['#f4f1f0','#e6c9a8','#c5a880','#7a1f2b']`）；`series.type:'heatmap'`；`grid` 留出左 80 标签宽度 | hover 显示"品类 / 渠道 / 销量 / 占比 / 款数"；点击格子作为全局"品类+渠道"筛选 |
| `#pie` | 保留 + 规范 | 环形饼 | `pie_data` | 强制使用 `CATEGORY_COLOR`；`radius: ['46%','72%']`；中心显示总销量 | 点扇区 → 设置全局品类筛选；图例 hover 高亮 |
| `#funnel` | 保留 + 规范 | 渠道销量漏斗 | `funnel_data` | `sort: 'descending'`；颜色取 `BAND_COLOR` 同族雅色 | 点层 → 跳转 `/channel/?ch=xxx` |

> 说明：原建议稿的"漏斗旁补 TOP10 横向条形"与 `#top10` 信息重复，本期不单独增加；热力图占用一个全宽位（`.g-21` 放在 `#top10` 下方、漏斗上方，或与漏斗同排）。总览最终图表数：4（TOP10、热力图、环形、漏斗），未超 6。

#### 6.2.2 价格分析 `/price/`

| 容器 ID | 状态 | 图表 | 数据来源 | 关键配置 | 交互 |
|---|---|---|---|---|---|
| `#hist` | 保留 + 规范 | 100 元一档直方图 | `hist_data` | 可加 `brush`（见下） | 见框选联动 |
| `#scatter` | 升级 | 气泡散点：x=售价，y=销量，大小=销量（或固定），颜色=品类 | 扩展 `scatter_data` 为 `{price, sales, category, name}` | `series.type:'scatter'`，按品类拆成多个 series 以着色；`symbolSize: v => clamp(6, sqrt(sales)/k, 26)`；`opacity .65` | hover 显示商品名/价格/销量/品类；点击商品在右侧列表定位 |
| `#bandCatStack`（新，替换原 `#bandCnt`） | 升级 | 价格带 × 品类 堆叠柱（款数） | 聚合 `price_band × category` | `stack:'total'`；颜色用 `CATEGORY_COLOR`；`yAxis` 单位"款" | 图例点击切换品类显隐，并联动同页表格统计 |
| `#bandShare` | 保留 + 规范 | 各价格带销量占比 | `bands/sales/share` | 去掉绿色渐变，改 `SERIES_COLORS[0]` 或 `--blue` 渐变；标签带 `%` | 点击柱 → 全局价格带筛选 |
| `#salesBox`（新） | 新增 | 价格带 × 销量箱线图（仅动销商品） | `views.price` 新增 5 档销量的 `[min, Q1, median, Q3, max]` | `series.type:'boxplot'`；`markPoint` 标出均值；`yAxis` 用对数或截断极端值并在脚注说明 | hover 显示五数概括与样本量 |
| 结论表 | 升级 | 联动过滤 | `bandData` | 表头数字列右对齐 + `tabular-nums`；hover 左侧 2px 金条 | 盒选 / 筛选后只展示对应区间；无数据行显示 `—` |

**框选联动**：在 `#hist` 与 `#scatter` 开启 `toolbox.feature.brush`（或自定义 `dataZoom` + 区间选择）。brush 结束事件取价格区间 `[min, max]`，写入本地筛选状态 → 过滤 `#salesBox` 输入、高亮 `#scatter` 内未命中点（`opacity .15`）、刷新结论表。空白处点击或"重置"清除框选。

#### 6.2.3 品类分析 `/category/`

| 容器 ID | 状态 | 图表 | 数据来源 | 关键配置 | 交互 |
|---|---|---|---|---|---|
| `#catSales` | 保留 + 规范 | 柱线双轴：总销量 + 平均单品销量 | `cats/counts/sales/avg/avg_price` | 柱 `SERIES_COLORS[0]`，线 `--gold`；柱顶标签万位缩写 | hover `focus:'series'`；点击柱 → 下钻面板列出该品类 TOP5 商品 |
| `#catPie` | 升级 | **南丁格尔玫瑰图**（款数占比） | `cats/counts` | `roseType: 'radius'`（或 `'area'`，按款数差距选 `radius` 更稳妥）；`roseType` 半径按数值映射，颜色 `CATEGORY_COLOR` | 点击扇区 → 全局品类筛选 / 高亮 `#catSales` |
| `#catRadar`（新） | 新增 | 品类效率雷达（销量、款数、平均单价、动销率、平均单品销量） | `views.category` 新增每品类 5 维指标并做 `max` 归一 | `radar.indicator` 5 维带 `max`；默认展示 TOP3 品类，其余在图例中可勾选（最多同屏 4 条线，避免糊成一团） | 图例勾选叠加对比；hover 显示原始值而非归一值 |
| `#subBar` | 保留 + 规范 | 小分类销量 TOP10 横向条 | `sub_names/sub_sales/sub_counts` | 金→酒红横向渐变；`label.position:'right'` | 点击条 → 展示该小分类 TOP 商品明细或跳转词云页 |

> 雷达图注意：5 个指标量纲不同，必须在 tooltip 显示**未归一化的原始值 + 单位**，雷达只负责形状对比；动销率 = 销量 > 0 的款数 / 该品类款数。

#### 6.2.4 渠道分析 `/channel/`

| 容器 ID | 状态 | 图表 | 数据来源 | 关键配置 | 交互 |
|---|---|---|---|---|---|
| `#chSales` | 保留 + 规范 | 各渠道销量柱 | `names/sales` | 酒红→金渐变；柱顶标签 | 点击柱 → 渠道下钻（同页 TOP 商品折叠区或跳转 `?ch=`） |
| `#chAvg` | 保留 + 规范 | 各渠道平均单品销量 | `names/avg` | **移除 `graphic` 文字标注**，结论移到卡片脚注/徽标；颜色放宽为 `--blue` 单色 | hover 显示与大盘均值的倍数差 |
| `#chBubble`（新） | 新增 | 渠道动销效率气泡图：x=款数，y=平均单品销量，气泡大小=总销量，颜色=渠道 | `names/counts/avg/sales` | `series.type:'scatter'`；每渠道一个 series 以独立着色 + 图例；`symbolSize` 按总销量开方缩放；`label.show` 显示渠道名；加 `markLine`（大盘平均款数 / 大盘平均销量）切成四个象限并标注"走量型 / 精品型 / 长尾型 / 待观察" | hover 显示四指标；点击气泡 → 渠道筛选 |
| `#stack` | 保留 + 规范 | 渠道 × 价格带款数堆叠柱 | `stack_data` | 颜色强制 `BAND_COLOR`（低→高：金→橙→酒红→浅红→蓝） | 图例点击联动气泡图淡出对应渠道 |
| `#chSankey`（新） | 新增 | 渠道 → 价格带 → 品类 流向桑基图 | 352 条按三段聚合（款数或销量，默认款数） | `series.type:'sankey'`；节点名加前缀防重名：`渠道:官方奥莱` / `价格带:1000-2000` / `品类:包袋`；`nodeWidth: 14`、`nodeGap: 10`、`layoutIterations: 32`；`lineStyle.color: 'gradient'`、`opacity: .35`；`emphasis.focus: 'adjacency'` | hover 高亮流向；点击节点作为全局筛选条件 |
| `#chTable` | 升级 | 渠道解读表 | `names/counts/sales/avg/avg_price` + `roles` | 角色列用 `.tag-gold`；平均销量列加相对大盘倍数 | 行 hover 高亮对应气泡/柱 |

> 桑基图若三段聚合后链接过密（>40 条），按值域合并小流量为"其他"节点，保持可读。

#### 6.2.5 商品词云 `/wordcloud/`

| 容器 ID | 状态 | 图表/模块 | 数据来源 | 关键配置 | 交互 |
|---|---|---|---|---|---|
| `#cloud` | 升级 | 词云 | `cloud_data` 扩展为 `{name, value(词频), avgSales, count}` | **取消 `Math.random()` 随机取色**：按关键词所属分组（系列词 / 包型背法词 / 材质颜色词 / 其他）固定取 `SERIES_COLORS` 前三色 + `PALETTE.gold`；`sizeRange: [14, 60]` | 点击关键词 → 右侧条形图高亮该词、下方表格过滤出命中商品；再次点击或点空白取消 |
| `#kwBar` | 升级 | 关键词 TOP15：词频 vs 平均销量对比 | `views.wordcloud` 扩展：每个词统计命中商品的 `avg_sales` 与 `hit_count` | 双轴组合：词频用横向条（`--wine`），平均销量用同轴横向刻度点/线（`--gold`）或按指标切换的分组条；`tooltip` 同时给出词频、命中款数、平均销量、总销量 | 与词云双向高亮；点击条 → 同上联动 |
| `#kwTable`（新） | 新增 | 关键词明细表（TOP30） | 同上 + 示例商品标题 | 列：关键词、分组、出现次数、命中款数、平均销量、词频排名 vs 平均销量排名（差值用 `--green/--red` 箭头） | 行 hover 高亮词云对应词；筛选后空态 |

> "叫好不叫座"识别口径：词频排名靠前（≤10）但平均销量排名靠后（>30）的关键词打上 `低频高效 / 高频低效` 标签。**注意**：一个标题命中多个词，平均销量是"命中商品"的均值，脚注需注明非独立归因。

#### 6.2.6 LSTM 销量预测 `/forecast/`

| 模块 | 状态 | 内容 | 数据来源 | 关键配置 | 交互 |
|---|---|---|---|---|---|
| `.tabs` | 升级 | 预测对象切换 | `TARGETS = ['整体','包袋','香水','其他配饰']` | 选中项写 URL `?target=包袋`（`history.replaceState` 或 `pushState`，支持 `popstate` 后退）；首屏读取 `URLSearchParams`，非法值回落"整体" | tab 切换用 300ms 淡出淡入 |
| `#forecastChart` | 升级 | 历史实线 + 预测虚线 + **置信区间带** + **大促标记点** | 现有 `series_data`；新增 `pred_lower / pred_upper`（见 9.5） | 区间带用 `custom` 或两个 `line` + `stack` 透明填充实现（ECharts 无原生 band，推荐 `line` 堆叠法：`lower` 透明 + `upper-lower` 浅蓝 `rgba(59,111,182,.14)`）；大促 `markPoint` 标注在历史段 11 月/6 月/2 月（数据中已有季节因子节点）；`markArea` 保留"预测区间"底纹 | tooltip 同时显示历史值、预测值、上下界、环比；图例可切"置信区间" |
| `#metrics` | 升级 | 4 张指标卡 + 回测误差迷你折线 | `metric_data` + 新增 `backtest` 序列（如暂缺则只显示数字，不画假线） | 数字用 `tabular-nums` + 滚动；MAE/MAPE/RMSE 卡内右下角放迷你折线（6 个回测月绝对误差）；MAPE 卡附达标阈值色条 | hover 迷你折线显示逐月误差 |
| `#smallMultiples`（新） | 新增 | 4 序列同屏小倍数 | `series_data` 全部 4 个 target | 一个容器内 2×2 网格：每格用 `grid` 数组布局的 4 个 `grid + xAxis + yAxis + series`（同容器多 grid）；当前选中对象描边酒红，其余灰；共享 y 轴刻度便于比较 | 点击任意小图 → 等同切换 tab 并更新 URL |
| `#predTable` | 保留 + 规范 | 未来 6 个月预测明细 | `pred_months/pred_sales` | 环比涨跌色改用 `--green/--red`；`tabular-nums`；加"置信下界 / 上界"列（如有） | 行 hover 高亮图中对应点 |
| 模型说明 / 口径说明 | 保留 | `.model-note` | — | 口径说明中补充置信区间计算口径（真实残差 or 演示口径） | — |

### 6.3 新增图表实现要点

1. **热力图**（`heatmap`）：`xAxis.category = 渠道`，`yAxis.category = 品类`；数据 `[xIdx, yIdx, value]`；`visualMap: { min:0, max:动态, calculable:false, orient:'horizontal', right:10, top:0, inRange:{color:['#f6f1ef','#e8d3bd','#c5a880','#a3323f','#7a1f2b']} }`；`label.show: true` 且值 > 0 时显示（小于阈值隐藏避免糊）；空格显示 `—` 并在 tooltip 说明"无样本"。
2. **气泡散点**（`scatter`）：第三维用 `symbolSize` 映射，务必加图例说明大小含义（脚注或 `graphic` 右上角小字）；用 `visualMap` 或拆 series 着色，二选一（拆 series 可让图例直接筛选）。
3. **箱线图**（`boxplot`）：`views.py` 或前端 store 计算五数 `[min, Q1, median, Q3, max]`（排序后取 25/50/75 分位，线性插值）；极端值（如 20000 件的爆款）会让箱体压扁，y 轴建议 `log` 或脚注说明"含爆款极值"。
4. **雷达图**（`radar`）：每维 `max` 取全品类最大值 × 1.1；`splitArea` 交替 `#fafafa / #fff`；`splitLine` `--line`；最多同屏 4 条系列；图例可勾选。
5. **桑基图**（`sankey`）：节点全局唯一命名（加层前缀）；`links` 值默认款数或销量（卡片右上角切指标）；`emphasis.focus: 'adjacency'`；`data` 中每个节点指定颜色（渠道用 `SERIES_COLORS`，价格带用 `BAND_COLOR`，品类用 `CATEGORY_COLOR` 半透明）。
6. **玫瑰图**（`pie` + `roseType: 'radius'`）：半径差异会被方根压缩，适合"放大长尾差异"但不适合精确比较，因此 tooltip 必须给出原始款数与占比。
7. **Sparkline**（KPI 内嵌）：轻量迷你折线。两种实现均可：① ECharts 实例（`grid: {left:0,right:0,top:4,bottom:0}`、无坐标轴、`symbol:'none'`、线宽 1.5、`areaStyle` 同色 8% 透明）；② 内联 SVG `<polyline>`（更省实例，推荐）。数据：仅"累计销量"类 KPI 可接 `MonthlySales` 近 12 个月；无时间序列的 KPI（价格中位数、零动销率、集中度）**不画 sparkline**，改画**进度环**或**分位条**。
8. **进度环**（KPI 副指标）：用 CSS `conic-gradient(var(--wine) calc(var(--p)*1%), var(--line) 0)` 的 44px 圆环 + 中心百分比，不占用 ECharts 实例；语义：动销率 / TOP10 集中度 / 目标价位占比。

### 6.4 明确不做

- 3D 柱、3D 饼、地图、水球图、仪表盘堆叠。
- 同一页面图表超过 6 张；为凑数把表格数据再画一遍。
- 与数据事实不符的"同比/环比"、"时间范围全局筛选"。

---

## 7. 交互规范

### 7.1 悬停反馈

| 对象 | 反馈 | 实现 |
|---|---|---|
| 柱 / 点 / 扇区 / 格子 | 当前项高亮，同系列其余淡出 | ECharts `emphasis: { focus: 'series' }`；`blur: { itemStyle: { opacity: .25 } }` |
| 图例项 | 悬停高亮对应系列，点击切换显隐 | ECharts 自带；监听 `legendselectchanged` 驱动同页其他图 |
| 卡片 | 上浮 2px、阴影加深、淡金描边 | `.card:hover`（见 5.3），过渡 0.18s |
| KPI 卡 | 同上浮 + 右上角装饰圆微放大 | 同上 |
| 导航项 | 背景微亮、文字转白；当前项左侧 3px 金条 | CSS transition 0.18s |
| 表格行 | 底色 `#fcf9f8`，左缘 2px 金色竖条 | `tr:hover td { background:#fcf9f8 }` + `tr:hover td:first-child { box-shadow: inset 2px 0 0 var(--gold) }` |
| 按钮 / tab | 边框转酒红、文字转酒红；选中酒红底白字 | 现有 `.tab` 样式加 `var(--ease)` |
| 词云词条 | 放大 1.08 + 阴影；其余词透明度 0.35 | `emphasis.textStyle` + 点击状态由 store 控制 |

### 7.2 跨图联动与下钻

**状态模型（单一数据源 store）**

```js
// static/dashboard/js/store.js
const store = {
  filter: { category: null, channel: null, band: null, priceRange: null, keyword: null },
  subscribe(fn) { /* 注册回调，筛选变化时调用 */ },
  set(patch) { /* Object.assign + 通知所有订阅者 + 同步 URL query */ },
  reset() { /* 清空全部筛选 */ },
};
```

**联动规则**

| 触发源 | 写入 store | 响应方 |
|---|---|---|
| 全局筛选条任一控件 | `category / channel / band` | 全页 KPI + 所有图表 + 表格 + 样本量标签 |
| 总览环形饼扇区 | `category` | 筛选条显示该品类；热力图聚焦对应行；漏斗/表格重算 |
| 总览热力图格子 | `category` + `channel` | 筛选条同步 |
| 渠道页柱/气泡 | `channel` | 筛选条同步；堆叠柱、桑基、表格联动 |
| 价格页直方图框选 / 散点框选 | `priceRange = [min, max]` | 散点高亮、箱线图/结论表按区间过滤；不改全局价格带下拉（二者互斥，框选时价格带下拉置灰） |
| 词云点击关键词 | `keyword` | 词云高亮、`#kwBar` 高亮该词、`#kwTable` 过滤命中商品 |
| 任意位置"重置"或点击图表空白 | 清空对应字段 | 恢复全量数据 |

- 下钻（P1）：`#subBar`、`#chSales` 点击后在卡片下方展开/跳转到"TOP5 商品明细"抽屉（`<aside class="drawer">`），内容为 `name / price / sales / channel / price_band`，来源即内嵌商品数据集。
- 所有筛选变化后的更新统一走 `applyFilter()`：先计算过滤后数据 → `chart.setOption(option, { notMerge: false })` → 300ms 淡入 → 空数据时切换空态。

### 7.3 Tooltip 规范

- 统一由 `commonOption()` 提供基础 `tooltip` 配置，各图通过 `valueFormatter` / `formatter` 回调补充口径。
- 内容固定三段：**名称（完整，不截断）** → **数值 + 单位**（千分位）→ **占比 / 对比基准 / 样本量**。
- 坐标轴 trigger 的图：`axisPointer: { type: 'shadow' }`（柱/条类）或 `'line'`（折线类）；`confine: true` 防止溢出卡片。
- 长标题：图表轴标签与表格单元格用 `width + overflow: 'truncate'`（或 CSS `text-overflow: ellipsis`）截断到 16–20 字，tooltip / `title` 属性显示全称。
- 单位约定：销量 `件`（≥1 万显示 `x.x 万件`）、价格 `元`、占比 `%`（保留 1 位）、效率 `件/款`。

### 7.4 URL 状态同步

| 参数 | 页面 | 示例 | 说明 |
|---|---|---|---|
| `target` | `/forecast/` | `/forecast/?target=包袋` | tab 选中项；`popstate` 可后退；默认"整体"不写参数 |
| `category` `channel` `band` | 分析页 | `/?category=包袋&band=1000-2000` | 全局筛选可选同步；便于分享与答辩演示直接打开指定视图 |

使用 `history.replaceState` 更新分析页筛选（避免污染历史栈），`pushState` 用于预测页 tab 切换，保证"后退"可回到上一个预测对象。

---

## 8. 动效与状态反馈

### 8.1 动效参数表

| 场景 | 效果 | 参数 |
|---|---|---|
| 卡片入场 | 淡入 + 上移，依次 stagger | `opacity 0→1`、`translateY(12px→0)`、时长 420ms、`var(--ease)`、相邻卡片延迟 80ms（`animation-delay: calc(var(--i) * 80ms)`，`--i` 由 CSS `nth-child` 或 JS 设置），上限 8 张 |
| KPI 数字滚动 | 0 → 目标值 | 1200ms，`easeOutCubic`（`1-(1-t)^3`），`requestAnimationFrame`；`tabular-nums` 防抖；小数位按原值精度；千分位格式化 |
| 图表系列动画 | 统一 | `animationDuration: 800`、`animationEasing: 'cubicOut'`、`animationDelay: i => i * 60`（多系列） |
| 数据更新（筛选 / 联动） | 不瞬切 | `setOption(opt, { notMerge: false })` + 容器 `.is-refreshing` 300ms 淡入（opacity 0→1） |
| 卡片 / 导航 / 表格 hover | 见 7.1 | 180ms `var(--ease)` |
| 抽屉 / 侧栏展开 | 滑入 | `transform` 240ms `var(--ease)` |
| 加载骨架屏 | 灰块微光扫过 | 图表容器 `.chart-skeleton`（`--line` 底 + 1.4s 线性渐变扫光），数据就绪后替换为图表并淡入 300ms |
| 预测页切换 | 淡出 150ms → 重绘 → 淡入 150ms | 或直接使用图表动画 + 指标数字滚动 |

> 无障碍：`@media (prefers-reduced-motion: reduce)` 下关闭入场动画、数字滚动改为直接显示目标值、关闭骨架扫光。

### 8.2 加载与初始化时序

1. 首屏：卡片先渲染骨架（或 HTML 静态骨架），`DOMContentLoaded` 后按页初始化图表。
2. 多图页面使用 `requestAnimationFrame` 分批初始化，优先首屏可见卡片；不可见卡片（`<details>` 折叠区）在展开时再 `initChart`。
3. 字体加载完成后再 resize 一次（`document.fonts.ready.then(resizeAll)`），避免轴标签换行导致布局偏移。

### 8.3 空态

- **整页空态**（筛选无结果）：卡片区替换为 `.empty-state`——线性插画/品牌图形占位（CSS 绘制圆环 + 放大镜式图标即可，无需图片资源）+ 主文案"暂无符合当前筛选条件的商品数据" + 副文案"试试放宽品类 / 渠道 / 价格带条件" + "重置筛选"按钮（调用 `store.reset()`）。
- **单图空态**（某维度无数据，如某渠道无销量）：图表容器内居中显示"暂无该分组数据" + 口径说明；不留白框。
- **表格空态**：表体保留表头，一行居中"暂无数据"。
- **错误态**（数据解析失败）：卡片内显示"数据加载失败，请刷新重试"，不白屏。

### 8.4 长标题与溢出

- 图表轴标签：`axisLabel: { width: 72, overflow: 'truncate' }`；tooltip 与 `title` 显示全名。
- 表格商品名列：`max-width: 260px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis`，`title` 属性放全名。
- 预测页标题 `#chartTitle`：超出两行截断并 `title` 提示。

---

## 9. 工程架构改造

### 9.1 目标文件结构

```
coach_web/static/dashboard/
├── css/dashboard.css          # 仅样式；补 token、卡片三段、动效、断点
└── js/
    ├── echarts.min.js         # 不动
    ├── echarts-wordcloud.min.js # 不动
    ├── theme.js               # ★ PALETTE / SERIES_COLORS / CATEGORY_COLOR / BAND_COLOR
    ├── chart.js               # ★ initChart 注册器 + commonOption() + 空态 + 数字滚动
    ├── store.js               # ★ 筛选 store + URL 同步 + 内嵌商品数据的过滤/聚合
    └── pages/                 # ★ 各页专属脚本（也可先内联在模板 scripts 块，调用 chart.js）
        ├── index.js  price.js  category.js  channel.js  wordcloud.js  forecast.js
```

> 渐进落地建议：先建 `theme.js` + `chart.js`（P0），模板内联脚本改为调用公共函数；页面脚本拆分为独立文件可作为 P1 顺手完成，避免一次性大改。

### 9.2 `commonOption()` 约定

```js
// chart.js
function commonOption(overrides = {}) {
  return Object.assign({
    animationDuration: 800,
    animationEasing: 'cubicOut',
    color: SERIES_COLORS,
    textStyle: { fontFamily: '"Microsoft YaHei","PingFang SC","Segoe UI",sans-serif', color: '#2b2b33' },
    tooltip: {
      confine: true,
      backgroundColor: 'rgba(27,26,37,.92)',
      borderWidth: 0,
      textStyle: { color: '#fff', fontSize: 12 },
      extraCssText: 'border-radius:8px;box-shadow:0 6px 18px rgba(20,20,40,.18);padding:10px 12px;',
    },
    grid: { left: 56, right: 24, top: 44, bottom: 44, containLabel: true },
    legend: { top: 0, icon: 'roundRect', itemWidth: 12, itemHeight: 8, textStyle: { color: '#8a8a99', fontSize: 12 } },
  }, overrides);
}
```

- 各页只传 `series / xAxis / yAxis / 数据`，通过 `commonOption({...})` 覆盖差异项；**不允许各页再手写 tooltip 底色、grid、动画参数**。
- 提供工厂函数减少重复：`axisCategory(data, opt)`、`axisValue(opt)`、`gradientBar(top, bottom)`、`fmtWan(v)`、`fmtPct(v)`、`truncate(str, n)`，统一放在 `chart.js` 或 `theme.js`。

### 9.3 图表实例注册器 `initChart`

```js
function initChart(id, option, opts = {}) {
  const el = typeof id === 'string' ? document.getElementById(id) : id;
  if (!el) return null;
  showSkeleton(el);                          // 初始化前骨架
  const inst = echarts.init(el, null, { renderer: 'canvas' });
  const hasData = option && option.series && option.series.some(s =>
    Array.isArray(s.data) ? s.data.length : (s.data && Object.keys(s.data).length));
  if (!hasData) { showEmpty(el, opts.emptyText || '暂无该分组数据'); return inst; }
  inst.setOption(commonOption(option));
  registry.add(inst);
  return inst;
}
```

- **resize 防抖 150ms**：全局只绑定一次 `window.resize` → 150ms 防抖 → `registry.resizeAll()`；再配合 `ResizeObserver` 监听内容区宽度变化（侧栏抽屉开关、折叠区展开）。
- **销毁**：`registry.disposeAll()` 在 `pagehide` / SPA 式切换时调用；重复初始化同一容器前先 `echarts.getInstanceByDom(el)?.dispose()`。
- **主题**：不使用 ECharts 内置 theme JSON，统一以 `commonOption` + `PALETTE` 控制，避免两套颜色来源。
- **数字滚动**：`countUp(el, target, { duration: 1200, decimals, suffix })`，读取 `data-target`，支持 `prefers-reduced-motion` 直出。

### 9.4 数据与状态方案（推荐：内嵌商品明细 + 前端 store）

数据量评估：`Product` 仅 352 条，每条前端所需字段（`pid, name, price, sales, price_band, category, sub_category, channel`）约 100–150 字节，总量 < 60KB JSON。因此推荐：

1. `views.base_context()` 统一注入 `window.COACH_PRODUCTS = [...]`（仅分析页；预测页不需要），以及 `window.COACH_META = { updated: '2026-09-22', total: 352 }`。
2. `store.js` 持有全部原始记录；**所有聚合（热力图、堆叠、箱线、雷达、气泡、桑基、筛选后 KPI）在前端按当前 filter 计算**，筛选切换零网络请求，天然支持跨图联动与框选。
3. 服务端 `views.py` 可保留现有聚合字段用于首屏直出（防止 JS 失败时空白），或改为仅注入明细 + 预测数据；两者取其一，**不要维护两份口径**——建议统一以 `store.js` 的聚合函数为准，`views.py` 只负责取数、关键词统计、预测数据与元信息。
4. 预测页数据（`series_data`、`metric_data`、新增区间/回测字段）保持服务端注入，因为依赖模型表。

> 备选方案（当数据量增长到数千条以上）：新增 JSON 接口 `/api/products/?category=&channel=&band=`，`store.js` 改为 `fetch` 拉取；接口契约与本方案字段一致即可平滑迁移。

### 9.5 后端数据契约变更（`views.py`）

| 视图 | 新增 / 调整 | 字段示例 |
|---|---|---|
| 公共 | 新增 `base_context()`：商品明细 + 元信息；KPI 动态计算 | `COACH_PRODUCTS: [{pid,name,price,sales,price_band,category,sub_category,channel}]` |
| `index` | KPI 返回**全部绑定的真实值**（模板不再写死）：总数、总销量、均价/中位数、零动销率、TOP10 集中度、动销率、品类数、渠道数；新增热力图首屏聚合（若不采用前端聚合） | `kpi = {total_cnt, total_sales, median_price, avg_price, zero_pct, active_rate, top10_pct, cat_cnt, ch_cnt}` |
| `price` | 散点补 `category`；新增箱线五数；价格带 × 品类聚合 | `boxstats: {bands:[...], data:[[min,q1,med,q3,max],...], counts:[...]}`；`scatter: [[price, sales, category, name], ...]` |
| `category` | 每品类新增 `active_rate`（动销率）、雷达 5 维最大值 | `radar: {indicators:[{name,max}...], values: {品类:[...]}}` |
| `channel` | 新增气泡所需字段（已有 count/avg/sales 可直接算）；新增桑基 links（或前端由明细聚合） | `sankey: {nodes:[{name,color}], links:[{source,target,value}]}` |
| `wordcloud` | 每个关键词新增 `avg_sales`、`hit_count`、分组 `group`；新增 `keyword→pids` 映射（或前端按标题匹配）；TOP15 条形数据同步 | `cloud_data: [{name, value, avg_sales, hit_count, group}]`；`kw_top: [{name, freq, hit_count, avg_sales, total_sales}]` |
| `forecast` | `SalesForecast` 增加 `lower_bound / upper_bound` 或由后端计算；增加逐月回测序列；或 `ModelMetric` 增加 `residual_std` | `payload[t] += {pred_lower, pred_upper, backtest_months, backtest_actual, backtest_pred}` |

**预测置信区间口径（二选一，写入图注）**

- 方案 A（推荐，真实）：由 walk-forward 回测残差计算 σ，区间 = `预测值 ± 1.28σ`（约 80%）或 `± 1.96σ`（95%）；需要在 `lstm_forecast.py` 保存回测残差时一并落库。
- 方案 B（过渡，演示）：`预测值 × (1 ± 1.28 × MAPE/100)`，图注与脚注明确写"区间为按回测 MAPE 估算的近似带，非模型采样输出"。

### 9.6 性能与可访问性

- **采样**：单图数据点 > 500 时按步长抽样（如散点按销量分层抽样 500 个并保留 TOP50 爆款）；当前 352 条全量渲染无压力。
- **实例数量**：单页 ECharts 实例 ≤ 6；sparkline 用 SVG，进度环用 CSS，不额外占实例。
- **事件节流**：resize 防抖 150ms；brush 事件在 `brushEnd` 才写入 store。
- **可访问性**：
  - 每张图表容器加 `role="img"` 与 `aria-label`（由标题 + 关键结论生成），并提供已有数据表格作为文字版兜底；
  - 颜色之外用标签、位置、形状区分系列（玫瑰图/饼图有图例，散点按品类有图例，箱线有 x 轴分类）；
  - 预测涨跌色块同时带 `+/-` 符号与箭头，不只靠红绿；
  - tab 支持键盘左右切换（`role="tablist"`、`aria-selected`），筛选下拉原生 `<select>` 保证键盘与读屏可用；
  - 焦点可见：`:focus-visible { outline: 2px solid var(--gold); outline-offset: 2px; }`。

---

## 10. 验收标准

### P0（先做，立刻提升质感）

- [ ] 全站模板与 CSS 无散落硬编码色值（`grep -n "#[0-9a-fA-F]\{3,6\}" templates/` 仅剩 `{{ }}` 变量与允许的语义内联样式）。
- [ ] `theme.js` / `chart.js` 落地，6 页全部通过 `initChart` + `commonOption` 初始化；`resize` 全局仅一处绑定且带 150ms 防抖。
- [ ] 总览页 4 个 KPI 数字与服务端 `kpi` 一致，且有滚动动画 + 至少 2 个副指标图形（进度环/分位条），无时间序列的指标不出现假 sparkline / 假环比。
- [ ] 卡片悬浮、表格行 hover、导航选中金条、tab hover 均有 0.18s 过渡；首屏卡片 stagger 入场。
- [ ] 所有 tooltip 带单位与千分位；长标题在轴/表中截断，tooltip 显示全称。
- [ ] `prefers-reduced-motion` 下动效关闭。

### P1（核心增值）

- [ ] 全局筛选条（品类/渠道/价格带）可切换，切换后 KPI、所有图表、表格、样本量标签同步刷新并带 300ms 淡入；重置可用。
- [ ] 总览：品类 × 渠道热力图可 hover、可点击联动筛选。
- [ ] 价格页：散点按品类着色 + 销量映射点大小；价格带 × 品类堆叠柱替换原款数柱；箱线图展示五数；直方图框选可过滤结论表并高亮散点。
- [ ] 品类页：玫瑰图替换环形饼；雷达图默认 TOP3 且 tooltip 显示原始值。
- [ ] 渠道页：气泡图带四象限参考线与大小图例；桑基图可 hover 高亮流向；原 `graphic` 标注移除。
- [ ] 词云页：点击关键词联动条形与表格；条形展示词频 vs 平均销量；无随机取色。
- [ ] 预测页：`?target=` 可刷新恢复、可分享、可后退；置信区间带（带口径标注）与大促标记点；小倍数 2×2 可点击切换；指标卡回测迷你折线（有数据时）。
- [ ] 点击总览扇区 / 热力图 / 渠道柱后 store 状态一致，再次点击空白或重置可恢复。
- [ ] 空数据状态、空筛选状态页面不报错、不出现空白框。

### P2（打磨）

- [ ] 加载骨架屏、单图空态、表格空态、错误态齐全。
- [ ] `<1024px` 侧栏抽屉 + 汉堡按钮 + 遮罩，筛选条可横向滚动；1024–1200px、≥1200px 栅格符合 5.5。
- [ ] 图表容器 `role="img"` + `aria-label`；tab 键盘可操作；`:focus-visible` 样式生效。
- [ ] 散点 >500 点采样逻辑就绪；页面切换/`pagehide` 时图表实例销毁。
- [ ] 全站工具栏、脚注、表格数字对齐、`tabular-nums` 统一。

---

## 11. 路线图与任务拆分

| 优先级 | 任务 | 涉及文件 | 产出 | 预估 |
|---|---|---|---|---|
| P0-1 | token 补齐 + 卡片三段结构 + hover/入场动效 CSS | `dashboard.css`、`base.html` | 样式底座 | 0.5 人日 |
| P0-2 | `theme.js` + `chart.js`（commonOption / initChart / 注册器 / countUp / 空态） | 新增 2 个 JS | 公共骨架 | 1 人日 |
| P0-3 | 6 页迁移到公共配置，清除硬编码色值与重复 resize | 6 个模板 | 统一基线 | 1 人日 |
| P0-4 | KPI 动态绑定 + 副指标微图（进度环 / sparkline） | `views.py`、`index.html`、`dashboard.css` | 总览 KPI 升级 | 0.5 人日 |
| P1-1 | 公共上下文注入商品明细 + `store.js` 前端聚合 + 筛选条 + URL 同步 | `views.py`、`base.html`、`store.js`、`dashboard.css` | 全局筛选与联动底座 | 1.5 人日 |
| P1-2 | 总览热力图 + 联动；价格页散点升级 / 堆叠柱 / 箱线 / brush | `index.html`、`price.html`、`chart.js` | 总览 + 价格页 | 1.5 人日 |
| P1-3 | 品类玫瑰图 + 雷达图；渠道气泡图 + 桑基图（含 TOP 下钻） | `category.html`、`channel.html` | 品类 + 渠道页 | 1.5 人日 |
| P1-4 | 词云分组着色 + 关键词销量聚合 + 联动条形/表格 | `views.py`、`wordcloud.html` | 词云页 | 1 人日 |
| P1-5 | 预测页 URL 状态 + 区间带 + 大促标记 + 小倍数 + 回测残差数据（或演示口径标注） | `forecast.html`、`views.py`、`ml/lstm_forecast.py`、`models.py`（如落库） | 预测页 | 1.5–2 人日 |
| P2-1 | 骨架屏、空态、错误态、响应式抽屉、可访问性、采样与实例销毁 | 全部前端文件 | 打磨项 | 1 人日 |

**依赖关系**：P0-2 → 全部后续；P1-1 → P1-2/P1-3/P1-4；P1-5 的区间带真实数据依赖是否重跑 LSTM 回测（若暂不重跑，先按方案 B 演示口径并标注）。

---

## 12. 风险与待确认事项

| # | 风险 / 待确认 | 影响 | 应对 |
|---|---|---|---|
| R1 | 置信区间与回测折线需要真实残差数据，需重跑/扩展 `lstm_forecast.py` | 预测页 P1-5 工作量 | 先按方案 B 演示口径上线并显式标注；若确认要真实残差再排期重跑 |
| R2 | 词云"平均销量"是命中商品均值，标题多词命中导致归因不独立 | 结论解读可能误导 | 脚注 + 表格列出命中款数与示例标题；话术用"命中商品平均销量" |
| R3 | 前端聚合与后端已有聚合双口径漂移 | 数字对不上 | 9.4 明确以 `store.js` 单一口径为准，删除模板内写死数字 |
| R4 | 箱线图受 20000 件爆款极值挤压 | 可视性差 | y 轴 log 或脚注说明；优先考虑按销量中位数/分位描述 |
| R5 | 桑基图链接过多 | 可读性差 | 小流量合并"其他"；默认按款数，可切销量 |
| R6 | 全站前端改动面大，6 页同步改造易回归 | 交付风险 | 按 P0 公共底座先迁移一页（建议总览）验证，再批量推广；每页验收对照第 10 节 |
| R7 | 数据快照仅一期，"时间范围"预期落差 | 需求误解 | 文档第 3 节与筛选条说明中明确不提供全局时间筛选；后续若有多期快照再启用 |

---

## 附录 A　与原始建议稿的差异修正（基于现有代码与数据）

| 原建议 | 本 PRD 处理 | 原因 |
|---|---|---|
| 全局筛选含"时间范围" | **移除**，仅预测页保留对象/窗口切换 | 商品数据为单次截面快照，无时间维度可筛 |
| KPI 卡加"同比/环比箭头" | 改为进度环 / 分位条 / 集中度等真实可算副指标；仅预测页出现环比与回测误差 | 快照数据无上期值，避免造数 |
| 所有 KPI 内嵌 sparkline | 仅销量类 KPI 使用 `MonthlySales` 画迷你折线；其余用进度环/分位条 | 无时间序列的指标没有趋势可画 |
| 总览漏斗旁补 TOP10 横向条形 | 不增加，改为新增热力图 | 与现有 `#top10` 信息重复，且总览图表数需控制 |
| 直方图与散点框选联动过滤右侧表格 | 保留并落地为 `brush → store.priceRange → 散点高亮 + 表格/箱线过滤` | 现有右侧为结论表而非商品列表，以结论表按价格带/区间更新实现 |
| 预测页 tab 写入 URL | 保留，`pushState` + `popstate`；分析页全局筛选用 `replaceState` | 预测 tab 需要"后退"，筛选频繁变更不宜污染历史栈 |
| 桑基/雷达/热力"均为内置无需额外库" | 确认：ECharts 5 内置；词云已有本地插件；本 PRD 不新增任何依赖 | 与仓库本地资源现状一致 |
| 雷达图、箱线图等未说明数据来源 | 补齐每张图的字段来源与 `views.py` 扩展点（9.5） | 保证"开发可直接照做" |

## 附录 B　汇报用一句话

> 前端基于 ECharts 搭建数据分析工作台，沿用品牌酒红金配色；通过全局筛选与跨图联动支持多维下钻，图表类型覆盖分布、交叉、结构流向与趋势预测，配入场动画、数字滚动和悬停高亮反馈，并对空态、加载和响应式做了兜底处理。
