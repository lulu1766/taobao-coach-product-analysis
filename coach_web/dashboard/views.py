# -*- coding: utf-8 -*-
"""视图层：账号认证 + 数据导入 + 看板取数 -> 组装 JSON -> 渲染 ECharts 页面"""
import json
import re
from collections import Counter, defaultdict
from datetime import date

import jieba
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .cleaning import CleaningError, clean_dataframe, read_upload_table
from .models import Batch, ModelMetric, MonthlySales, Product, SalesForecast

User = get_user_model()

BAND_ORDER = ['0-500', '500-1000', '1000-2000', '2000-3000', '3000+']
TARGETS = ['整体', '包袋', '香水', '其他配饰']
MONTH_RE = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')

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
    if not sorted_vals:
        return 0
    pos = (len(sorted_vals) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


# ------------------------------ 批次 ------------------------------
def _batch_months():
    """全部批次月份（新到旧）；Batch 表为空时回退商品表已有月份。"""
    rows = list(Batch.objects.values_list('month', flat=True).order_by('-month'))
    if not rows:
        rows = list(Product.objects.values_list('batch_month', flat=True)
                    .distinct().order_by('-batch_month'))
    return rows


def _resolve_batch(request):
    """解析请求指定的批次；非法或缺失时回退最新一期。"""
    months = _batch_months()
    req = request.GET.get('batch') or request.POST.get('batch')
    current = req if req in months else (months[0] if months else '')
    return current, months


# ------------------------------ 认证 ------------------------------
def _safe_next(request, next_url):
    """仅允许站内 next 跳转，防止开放重定向。"""
    if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return next_url
    return reverse('index')


DEMO_USERNAME = 'demo_guest'


def _demo_login(request):
    """演示模式：任意账号密码都登录到同一个演示账号，输入内容仅作为显示名。"""
    raw = (request.POST.get('username') or '').strip()
    display = re.sub(r'[\x00-\x1f\x7f]', '', raw)[:30].strip() or '演示用户'
    user, created = User.objects.get_or_create(
        username=DEMO_USERNAME,
        defaults={'is_active': True, 'is_staff': False, 'is_superuser': False},
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=['password'])
    elif not user.is_active:
        user.is_active = True
        user.save(update_fields=['is_active'])
    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    request.session['demo_display_name'] = display
    return user


def login_view(request):
    next_url = request.POST.get('next') or request.GET.get('next') or ''
    if request.user.is_authenticated:
        return redirect(_safe_next(request, next_url))
    if request.method == 'POST':
        if settings.DEMO_MODE:
            _demo_login(request)
            return redirect(_safe_next(request, next_url))
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        if not username or not password:
            messages.error(request, '请输入用户名和密码')
        elif not User.objects.filter(username=username).exists():
            messages.error(request, '账号不存在，请检查用户名是否正确')
        else:
            user = authenticate(request, username=username, password=password)
            if user is None:
                messages.error(request, '密码错误，请重新输入')
            else:
                login(request, user)
                return redirect(_safe_next(request, next_url))
    return render(request, 'dashboard/login.html', {'active': 'login', 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def profile_view(request):
    user = request.user
    if user.is_superuser:
        role = '超级管理员'
    elif user.is_staff:
        role = '管理员'
    else:
        role = '普通用户'
    return render(request, 'dashboard/profile.html', {
        'active': 'profile',
        'profile_user': user,
        'display_name': request.session.get('demo_display_name') or user.first_name or user.username,
        'role': role,
    })


@login_required
def password_change_view(request):
    user = request.user
    if settings.DEMO_MODE and user.username == DEMO_USERNAME:
        messages.info(request, '演示模式下任意账号密码均可直接进入，无需修改密码')
        return redirect('profile')
    if request.method == 'POST':
        old = request.POST.get('old_password', '')
        new = request.POST.get('new_password', '')
        confirm = request.POST.get('confirm', '')
        if not user.check_password(old):
            messages.error(request, '原密码不正确')
        elif len(new) < 6:
            messages.error(request, '新密码至少 6 位')
        elif new != confirm:
            messages.error(request, '两次输入的新密码不一致')
        elif new == old:
            messages.error(request, '新密码不能与原密码相同')
        else:
            user.set_password(new)
            user.save()
            update_session_auth_hash(request, user)
            messages.success(request, '密码修改成功')
            return redirect('profile')
    return render(request, 'dashboard/password_change.html', {
        'active': 'profile',
        'profile_user': user,
    })


# ------------------------------ 数据导入 ------------------------------
def _save_batch(df, raw_count, month, source_file, note=''):
    """覆盖同批次：事务内先删旧批次与旧商品，再写入新数据。返回 (batch, count, overwritten)。"""
    with transaction.atomic():
        overwritten = (Batch.objects.filter(month=month).exists()
                       or Product.objects.filter(batch_month=month).exists())
        Batch.objects.filter(month=month).delete()
        Product.objects.filter(batch_month=month).delete()
        batch = Batch.objects.create(
            month=month, source_file=(source_file or '')[:255], raw_count=raw_count,
            clean_count=len(df), overwritten=overwritten, note=(note or '')[:255])
        products = [
            Product(
                pid=str(r['pid']), name=str(r['name'])[:300], price=int(r['price']),
                sales=int(r['sales']), price_band=str(r['price_band']),
                category=str(r['category']), sub_category=str(r['sub_category']),
                location=str(r['location'])[:30], channel=str(r['channel']),
                platform=str(r['platform'])[:20], crawl_date=r['crawl_date'],
                batch_month=month,
            )
            for _, r in df.iterrows()
        ]
        Product.objects.bulk_create(products, batch_size=100)
    return batch, len(products), overwritten


@login_required
def import_view(request):
    months = _batch_months()
    default_month = date.today().strftime('%Y-%m')
    result = None
    if request.method == 'POST':
        month = (request.POST.get('month') or '').strip() or default_month
        note = (request.POST.get('note') or '').strip()
        file = request.FILES.get('file')
        if not MONTH_RE.match(month):
            messages.error(request, '批次月份格式应为 YYYY-MM（如 2026-12）')
        elif not file:
            messages.error(request, '请选择要上传的数据表（.csv / .xlsx / .xls）')
        else:
            try:
                raw_df = read_upload_table(file)
                clean_df, stats = clean_dataframe(raw_df)
                if len(clean_df) == 0:
                    messages.error(request, '清洗后无有效数据行，未入库（请检查表头与内容）')
                else:
                    batch, cnt, overwritten = _save_batch(
                        clean_df, stats['raw_count'], month, file.name, note)
                    months = _batch_months()
                    result = {
                        'month': month, 'file': file.name, 'raw': stats['raw_count'],
                        'clean': cnt, 'stats': stats, 'overwritten': overwritten,
                        'batch_id': batch.pk,
                    }
                    if overwritten:
                        messages.success(request, f'批次 {month} 已覆盖更新：{cnt} 条已入库')
                    else:
                        messages.success(request, f'导入成功：{cnt} 条已入库（批次 {month}）')
            except CleaningError as e:
                messages.error(request, str(e))
            except Exception as e:  # noqa: BLE001
                messages.error(request, f'文件解析或清洗失败：{type(e).__name__}: {e}')

    batches = Batch.objects.all()
    return render(request, 'dashboard/import.html', {
        'active': 'import',
        'batches': batches,
        'result': result,
        'default_month': default_month,
        'latest_batch': months[0] if months else '',
    })


# ------------------------------ 看板公共上下文 ------------------------------
def _kpi(products):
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


def _analysis_ctx(request, extra=None):
    current_batch, months = _resolve_batch(request)
    qs = list(Product.objects.filter(batch_month=current_batch).order_by('-sales', 'pid'))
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
        'batch_months': months,
        'current_batch': current_batch,
    }
    if extra:
        ctx.update(extra)
    return ctx


# ------------------------------ 数据总览 ------------------------------
@login_required
def index(request):
    ctx = _analysis_ctx(request, {'active': 'index'})
    rows = list(MonthlySales.objects.filter(target='整体').order_by('month'))
    trend = [{'month': r.month.strftime('%Y-%m'), 'sales': round(r.sales)}
             for r in rows[-12:]]
    ctx['sales_trend_json'] = _j(trend)
    return render(request, 'dashboard/index.html', ctx)


# ------------------------------ 价格分析 ------------------------------
@login_required
def price(request):
    ctx = _analysis_ctx(request, {'active': 'price'})
    return render(request, 'dashboard/price.html', ctx)


# ------------------------------ 品类分析 ------------------------------
@login_required
def category(request):
    ctx = _analysis_ctx(request, {'active': 'category'})
    return render(request, 'dashboard/category.html', ctx)


# ------------------------------ 渠道分析 ------------------------------
@login_required
def channel(request):
    ctx = _analysis_ctx(request, {'active': 'channel', 'roles_json': _j(CHANNEL_ROLES)})
    return render(request, 'dashboard/channel.html', ctx)


# ------------------------------ 标题词云 ------------------------------
STOP_WORDS = {
    'COACH', 'Coach', 'coach', '蔻驰', '女士', '女款', '官方', '正品', '新款',
    '代购', '美国', '直邮', '现货', '款', '女', '系列', '旗舰店', '官网',
    'OUTLET', 'outlet', 'Outlet', '同名', '专享', '淘客', '自营', '发货',
    '链接', '商品', 'https', 'http', 'com', '详情', '图片', '品牌',
}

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


@login_required
def wordcloud(request):
    ctx = _analysis_ctx(request, {'active': 'wordcloud'})
    current_batch = ctx['current_batch']
    products = list(Product.objects.filter(batch_month=current_batch).values('pid', 'name', 'sales'))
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
@login_required
def forecast(request):
    metrics = {m.target: m for m in ModelMetric.objects.all()}
    payload = {}
    for t in TARGETS:
        hist = list(MonthlySales.objects.filter(target=t).order_by('month'))
        pred = list(SalesForecast.objects.filter(target=t).order_by('month'))
        m = metrics.get(t)
        factor = round(1.28 * float(m.mape) / 100, 4) if m else 0.0
        pred_sales = [round(p.predicted_sales) for p in pred]
        payload[t] = {
            'hist_months': [h.month.strftime('%Y-%m') for h in hist],
            'hist_sales': [round(h.sales) for h in hist],
            'pred_months': [p.month.strftime('%Y-%m') for p in pred],
            'pred_sales': pred_sales,
            'pred_lower': [max(0, round(v * (1 - factor))) for v in pred_sales],
            'pred_upper': [round(v * (1 + factor)) for v in pred_sales],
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
