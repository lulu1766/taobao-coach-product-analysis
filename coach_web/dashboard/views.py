# -*- coding: utf-8 -*-
"""视图层：从数据库取数 -> 组装 JSON 数据契约 -> 渲染 ECharts 页面

前端升级后：
- 分析页（总览/价格/品类/渠道/词云）统一注入商品明细 COACH_PRODUCTS，
  由 static/dashboard/js/store.js 在前端做筛选与聚合，保证单一数据口径；
- 词云页额外注入关键词统计与 关键词 -> 商品ID 映射；
- 预测页继续注入月度序列与模型指标，并补充置信区间（按回测 MAPE 近似估算）。
"""
import json
import re
from collections import Counter, defaultdict

import jieba
from django.db.models import Avg, Count, Sum
from django.shortcuts import render

from .models import Product, MonthlySales, SalesForecast, ModelMetric

BAND_ORDER = ['0-500', '500-1000', '1000-2000', '2000-3000', '3000+']
TARGETS = ['整体', '包袋', '香水', '其他配饰']

CHANNEL_ROLES = {
    '官方奥莱': '爆款主阵地，以少胜多',
    '平台自营': '第二增长极，香水引流',
    '未知': '待识别第三方店铺',
    '海外代购': '长尾分散，动销低',
    '奥莱店': '折扣分销补充',
    '专柜渠道': '少量高价标杆',
    '官方旗舰': '品牌形象窗口',
}


def _j(v):
    return json.dumps(v, ensure_ascii=False)


def _quantile(sorted_vals, q):
    """线性插值分位数（sorted_vals 需已升序）"""
    if not sorted_vals:
        return 0
    pos = (len(sorted_vals) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def _kpi(products):
    """基于商品明细计算核心 KPI（与服务端初始渲染、前端 store.js 保持同一公式）"""
    n = len(products)
    if n == 0:
        return {
            'total_cnt': 0, 'total_sales': 0, 'sales_wan': 0, 'avg_price': 0, 'median_price': 0,
            'p25': 0, 'p75': 0, 'min_price': 0, 'max_price': 0, 'zero_cnt': 0,
            'zero_pct': 0, 'active_cnt': 0, 'active_rate': 0, 'avg_sales': 0,
            'top10_sales': 0, 'top10_pct': 0, 'cat_cnt': 0, 'ch_cnt': 0,
        }
    sales = [p['sales'] for p in products]
    prices = sorted(p['price'] for p in products)
    total_sales = sum(sales)
    top10_sales = sum(sorted(sales, reverse=True)[:10])
    zero_cnt = sum(1 for s in sales if s == 0)
    active_cnt = n - zero_cnt
    return {
        'total_cnt': n,
        'total_sales': total_sales,
        'sales_wan': round(total_sales / 10000, 1),
        'avg_price': round(sum(prices) / n),
        'median_price': round(_quantile(prices, 0.5)),
        'p25': round(_quantile(prices, 0.25)),
        'p75': round(_quantile(prices, 0.75)),
        'min_price': prices[0],
        'max_price': prices[-1],
        'zero_cnt': zero_cnt,
        'zero_pct': round(zero_cnt / n * 100, 1),
        'active_cnt': active_cnt,
        'active_rate': round(active_cnt / n * 100, 1),
        'avg_sales': round(total_sales / n),
        'top10_sales': top10_sales,
        'top10_pct': round(top10_sales / total_sales * 100, 1) if total_sales else 0,
        'cat_cnt': len({p['category'] for p in products}),
        'ch_cnt': len({p['channel'] for p in products}),
    }


def _analysis_ctx(extra=None):
    """分析页公共上下文：商品明细（前端筛选/聚合的单一数据源）+ 筛选选项 + 元信息"""
    qs = list(Product.objects.all().order_by('-sales', 'pid'))
    products = [{
        'pid': p.pid, 'name': p.name, 'price': p.price, 'sales': p.sales,
        'price_band': p.price_band, 'category': p.category,
        'sub_category': p.sub_category, 'channel': p.channel,
    } for p in qs]

    def _ordered(field):
        agg = Counter()
        for p in products:
            agg[p[field]] += p['sales']
        return [k for k, _ in sorted(agg.items(), key=lambda kv: (-kv[1], kv[0]))]

    updated = max((p.crawl_date for p in qs), default=None)
    updated_str = updated.strftime('%Y-%m-%d') if updated else ''
    ctx = {
        'show_filters': True,
        'products_json': _j(products),
        'filters_json': _j({
            'category': _ordered('category'),
            'channel': _ordered('channel'),
            'band': BAND_ORDER,
        }),
        'meta_json': _j({'updated': updated_str, 'total': len(products)}),
        'meta': {'updated': updated_str, 'total': len(products)},
        'kpi': _kpi(products),
    }
    if extra:
        ctx.update(extra)
    return ctx


# ------------------------------ 数据总览 ------------------------------
def index(request):
    ctx = _analysis_ctx({'active': 'index'})
    rows = list(MonthlySales.objects.filter(target='整体').order_by('month'))
    trend = [{'month': r.month.strftime('%Y-%m'), 'sales': round(r.sales)}
             for r in rows[-12:]]
    ctx['sales_trend_json'] = _j(trend)
    return render(request, 'dashboard/index.html', ctx)


# ------------------------------ 价格分析 ------------------------------
def price(request):
    ctx = _analysis_ctx({'active': 'price'})
    return render(request, 'dashboard/price.html', ctx)


# ------------------------------ 品类分析 ------------------------------
def category(request):
    ctx = _analysis_ctx({'active': 'category'})
    return render(request, 'dashboard/category.html', ctx)


# ------------------------------ 渠道分析 ------------------------------
def channel(request):
    ctx = _analysis_ctx({'active': 'channel', 'roles_json': _j(CHANNEL_ROLES)})
    return render(request, 'dashboard/channel.html', ctx)


# ------------------------------ 标题词云 ------------------------------
STOP_WORDS = {
    'COACH', 'Coach', 'coach', '蔻驰', '女士', '女款', '官方', '正品', '新款',
    '代购', '美国', '直邮', '现货', '款', '女', '系列', '旗舰店', '官网',
    'OUTLET', 'outlet', 'Outlet', '同名', '专享', '淘客', '自营', '发货',
    '链接', '商品', 'https', 'http', 'com', '详情', '图片', '品牌',
}

# 关键词分组（用于词云固定着色与分组图例）
BAG_WORDS = {
    '单肩', '单肩包', '斜挎', '斜挎包', '手提', '手提包', '托特', '托特包',
    '腋下', '腋下包', '波士顿', '波士顿包', '流浪', '流浪包', '水桶', '水桶包',
    '链条', '购物袋', '麻将', '麻将包', '双肩', '双肩包', '背包', '法棍', '法棍包',
    '贝壳', '贝壳包', '邮差', '邮差包', '手拿', '手拿包', '腰包', '马鞍', '马鞍包',
    '子母', '子母包', 'hobo包', '月牙', '月牙包', '翻盖', '抽绳', '女包', '包包',
}
MATERIAL_WORDS = {
    '老花', '印花', '皮革', '真皮', '牛皮', '牛仔', '织物', '漆皮', '帆布',
    '羊皮', '亮片', '刺绣', '金属', '铆钉', '格纹', '条纹', '拼色', '纯色',
}


def _keyword_group(word):
    if word.isascii():
        return '系列'
    if word in BAG_WORDS:
        return '包型背法'
    if word in MATERIAL_WORDS:
        return '材质颜色'
    return '其他'


def wordcloud(request):
    ctx = _analysis_ctx({'active': 'wordcloud'})
    products = list(Product.objects.values('pid', 'name', 'sales'))
    freq = Counter()
    hits = defaultdict(list)
    sales_sum = Counter()
    for p in products:
        words = set()
        for w in re.findall(r'[A-Za-z]{3,}', p['name']):
            if w not in STOP_WORDS:
                words.add(w)
        for w in jieba.cut(p['name']):
            w = w.strip()
            if len(w) >= 2 and w not in STOP_WORDS and not w.isascii():
                words.add(w)
        for w in words:
            freq[w] += 1
            hits[w].append(p['pid'])
            sales_sum[w] += p['sales']

    top = freq.most_common(80)
    avg_sorted = sorted(top, key=lambda x: (-(sales_sum[x[0]] / freq[x[0]]), -x[1]))
    avg_rank = {w: i + 1 for i, (w, _) in enumerate(avg_sorted)}

    items = []
    for i, (w, c) in enumerate(top):
        hc = len(hits[w])
        items.append({
            'name': w,
            'value': c,
            'hit_count': hc,
            'avg_sales': round(sales_sum[w] / hc) if hc else 0,
            'total_sales': sales_sum[w],
            'group': _keyword_group(w),
            'rank_freq': i + 1,
            'rank_avg': avg_rank[w],
        })
    keyword_map = {w: hits[w] for w, _ in top}
    ctx.update({
        'wordcloud_json': _j(items),
        'keyword_map_json': _j(keyword_map),
    })
    return render(request, 'dashboard/wordcloud.html', ctx)


# ------------------------------ LSTM 销量预测 ------------------------------
def forecast(request):
    metrics = {m.target: m for m in ModelMetric.objects.all()}
    payload = {}
    for t in TARGETS:
        hist = list(MonthlySales.objects.filter(target=t).order_by('month'))
        pred = list(SalesForecast.objects.filter(target=t).order_by('month'))
        m = metrics.get(t)
        # 置信区间：按回测 MAPE 近似估算（约 80% 置信水平），图注中明确口径
        factor = round(1.28 * float(m.mape) / 100, 4) if m else 0.0
        pred_sales = [round(p.predicted_sales) for p in pred]
        payload[t] = {
            'hist_months': [h.month.strftime('%Y-%m') for h in hist],
            'hist_sales': [round(h.sales) for h in hist],
            'pred_months': [p.month.strftime('%Y-%m') for p in pred],
            'pred_sales': pred_sales,
            'pred_lower': [max(0, round(v * (1 - factor))) for v in pred_sales],
            'pred_upper': [round(v * (1 + factor)) for v in pred_sales],
            # 逐月回测残差尚未落库；有数据后按 [{month, actual, pred}] 注入即可显示迷你折线
            'backtest': None,
        }

    metric_list = []
    for t in TARGETS:
        m = metrics.get(t)
        if not m:
            continue
        metric_list.append({
            'target': m.target, 'mae': m.mae, 'mape': m.mape,
            'rmse': m.rmse, 'samples': m.sample_count, 'epochs': m.epochs,
        })

    nodes = {
        '10': '国庆/秋冬上新', '11': '双11 大促', '12': '双12/圣诞礼赠',
        '01': '年货节', '02': '春节淡季', '03': '38 节预热',
    }
    interval_note = (
        '置信区间口径：按回测 MAPE 近似估算（预测值 × (1 ± 1.28 × MAPE)），'
        '约对应 80% 置信水平，用于表达预测不确定性，非模型采样输出。'
    )
    return render(request, 'dashboard/forecast.html', {
        'active': 'forecast',
        'show_filters': False,
        'series_data': _j(payload),
        'metric_data': _j(metric_list),
        'targets_json': _j(TARGETS),
        'nodes_json': _j(nodes),
        'interval_note_json': _j(interval_note),
        'interval_note': interval_note,
    })
