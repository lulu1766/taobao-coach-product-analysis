# -*- coding: utf-8 -*-
"""
数据清洗管线
============
把原 python/02、04、06、07、09 脚本里的规则集中为可复用函数：
输入上传的原始表（xlsx/csv），输出标准化 DataFrame + 清洗报告。

内部字段：pid / name / price / sales / location / channel / category /
          sub_category / platform / crawl_date / url
"""
from __future__ import annotations

import hashlib
import io
import re
from datetime import date
from pathlib import Path

import pandas as pd

ALLOWED_EXTENSIONS = ('.csv', '.xlsx', '.xls')
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


class CleaningError(ValueError):
    """文件解析或清洗失败；消息可直接展示给用户。"""


# ---------- 列名别名映射（内部字段 -> 原始表可能出现的列名）----------
COLUMN_ALIASES = {
    'pid': ['产品id', '产品ID', '产品编号', '商品id', '商品ID', '商品编号', 'pid', 'id',
            'item_id', 'itemid', '编号'],
    'name': ['产品名称', '商品名称', '标题', '商品标题', 'name', 'title', '品名'],
    'price': ['售价', '售价(元)', '价格', '原价', 'price', 'price_final', 'price_raw',
              'price_original', '单价'],
    'sales': ['销量', '销量(件)', '销量件数', '月销量', '已售', 'sales', 'sales_raw',
              'sales_count', 'sales_monthly', '付款人数'],
    'location': ['发货地', '所在地', '地区', 'location', '地区发货'],
    'channel': ['渠道', '销售渠道', '店铺类型', 'channel', 'shop_type'],
    'category': ['分类', '品类', 'category', '分类名称'],
    'sub_category': ['小分类', '二级分类', 'sub_category', '子分类'],
    'platform': ['平台', 'platform', '来源', 'source'],
    'crawl_date': ['时间', '采集日期', '上架时间', 'crawl_time', 'crawl_date', '日期'],
    'url': ['链接', 'url', '商品链接', '地址'],
}

FIELD_LABELS = {
    'pid': '产品ID', 'name': '商品标题', 'price': '售价', 'sales': '销量',
    'location': '发货地', 'channel': '渠道', 'category': '品类',
    'sub_category': '小分类', 'platform': '平台', 'crawl_date': '采集日期', 'url': '商品链接',
}

# 缺列即报错的必要字段；其余字段缺失时按规则推断或填默认值
REQUIRED_FIELDS = ['name', 'price', 'sales']

PRICE_MIN, PRICE_MAX = 0, 10000

PRICE_BINS = [0, 500, 1000, 2000, 3000, float('inf')]
PRICE_LABELS = ['0-500', '500-1000', '1000-2000', '2000-3000', '3000+']

# 标题清洗
_BRACKET_RE = re.compile(r'[【\[](.*?)[】\]]')
_BRACKET_KEEP = ['自营', '官方旗舰', '旗舰', '奥莱']
_DECOR_RE = re.compile(r'[★☆◆◇■□●○▲△▼▽※㊣☀☁☂✦✧❤♥♡]')
_PROMO_WORDS = [
    '爆款推荐', '限时秒杀', '限时特惠', '限时促销', '限时', '热销爆款', '热卖爆款',
    '热销', '热卖', '新品上市', '新品', '新款', '爆款', '秒杀', '特惠', '促销',
    '包邮赠品', '包邮', '赠品', '明星同款', '七夕礼物', '圣诞情人节礼物', '情人节礼物',
    '生日礼物', '送礼物', '520礼物女', '520礼物', '官方授权', '官方正品', '正品保障',
    '正品保证', '正品',
]
_PROMO_RE = re.compile('|'.join(_PROMO_WORDS))
_SPACE_RE = re.compile(r'\s+')
_WAN_RE = re.compile(r'(\d+(?:\.\d+)?)\s*万')
_NUM_RE = re.compile(r'\d+(?:\.\d+)?')

_BRAND_RE = re.compile(r'(?<![a-z])coach(?![a-z])')
_BOOK_NOISE = ['coaching', "coach's", "coach''s", 'playbook', 'leadership',
               ' guide', 'karriere', 'dich selbst', 'asking', 'the person']
_OTHER_BRANDS = ['adidas', '阿迪达斯', 'nike', '耐克']

# 渠道规则
OVERSEAS_LOCATIONS = {
    '美国', '香港', '澳门', '台湾', '加拿大', '葡萄牙', '日本', '韩国', '法国', '英国',
    '意大利', '德国', '西班牙', '荷兰', '澳大利亚', '新西兰', '欧洲', '俄罗斯',
}
KW_PLATFORM = ['自营', 'farfetch', '发发奇', '天猫国际', '考拉', '京东国际', '得物']
KW_OFFICIAL = ['旗舰店', '官网', '官方店', '官方旗舰', '蔻驰官方', 'coach官方']
KW_OUTLET = ['奥莱', 'outlet', '奥特莱斯']
KW_COUNTER = ['专柜']
KW_DAIGOU = ['代购', '直邮', '直购', '海外', '保税', '免税', '现货美国', '美国现货']

# 品类规则（顺序即优先级）
CATEGORY_RULES = [
    ('香水', ['香水', '淡香', '浓香', '香氛', 'parfum', 'toilette', 'edp', 'edt', 'cologne']),
    ('手表', ['手表', '腕表', '三眼表', 'boyfriend系列']),
    ('首饰', ['项链', '手链', '手镯', '耳环', '耳钉', '耳饰', '戒指', '锁骨', '吊坠', '首饰', '饰品']),
    ('腰带', ['腰带', '皮带', '针扣', '腰带女', '腰带男']),
    ('围巾丝巾', ['围巾', '丝巾', '披肩']),
    ('鞋靴', ['凉鞋', '拖鞋', '板鞋', '运动鞋', '高跟鞋', '平底鞋', '单鞋', '靴子', '短靴', '长靴',
              'sneaker', '鞋', '靴']),
    ('服饰', ['t恤', '卫衣', '外套', '夹克', '茄克', '风衣', '大衣', '棉服', '羽绒服', '衬衫',
              '连衣裙', '半身裙', '半裙', 'miniskirt', 'skirt', '裙子', '长裤', '短裤',
              '牛仔裤', '运动裤', '毛衣', '针织衫', '帽衫', 'polo', '服饰', '上衣']),
    ('钱包卡包', ['钱包', '卡包', '零钱包', '钱夹', '钥匙包', 'wristlet', '手拿包小号', '信封包']),
    ('包袋', ['托特', 'tote', '手袋', '单肩', '斜挎', '斜跨', '手提', '腋下', '手拎', '背包',
             '双肩', '水桶', '流浪', '麻将包', '贝壳包', '马鞍包', '法棍', '月牙', '半月',
             '波士顿', 'hobo', '托包', '包包', '女包', '男包', '包袋', 'bag', '包']),
    ('其他配饰', ['挂件', '挂饰', '钥匙扣', 'charm', '眼镜', '墨镜', '太阳镜', '帽子', '手套']),
]

# 小分类规则
SUB_RULES = {
    '包袋': [
        ('托特包', ['托特', 'tote']), ('波士顿包', ['波士顿', 'boston']),
        ('水桶包', ['水桶']), ('流浪包', ['流浪']), ('麻将包', ['麻将']),
        ('双肩包', ['双肩', '背包']), ('法棍包', ['法棍']), ('马鞍包', ['马鞍']),
        ('贝壳包', ['贝壳']), ('腰包', ['腰包', '胸包']), ('信封包', ['信封包']),
        ('月牙包', ['月牙', '半月']), ('hobo包', ['hobo']), ('腋下包', ['腋下']),
        ('单肩包', ['单肩']), ('斜挎包', ['斜挎', '斜跨']), ('手提包', ['手提', '手拎']),
    ],
    '钱包卡包': [
        ('钱包', ['钱包', '钱夹']), ('卡包', ['卡包', '证件包']),
        ('零钱包', ['零钱包']), ('手拿包', ['手拿包', '手挽', '腕包', 'wristlet']),
    ],
    '香水': [
        ('香水礼盒', ['礼盒', '套装']), ('香水小样', ['小样', 'q版']),
        ('男士香水', ['男士', '男香']), ('女士香水', ['女士', '女香']),
    ],
    '服饰': [
        ('T恤', ['t恤', '短袖']), ('卫衣', ['卫衣', '帽衫']),
        ('外套夹克', ['外套', '夹克', '茄克']), ('风衣大衣', ['风衣', '大衣', '棉服', '羽绒服']),
        ('裤装', ['裤', '短裤', '长裤', '牛仔裤']), ('裙装', ['裙', '半身裙', '连衣裙', 'miniskirt']),
        ('针织毛衣', ['毛衣', '针织衫']),
    ],
    '首饰': [
        ('手链', ['手链']), ('手镯', ['手镯']), ('耳钉', ['耳钉', '耳环', '耳饰']),
        ('项链', ['项链', '锁骨', '吊坠']), ('戒指', ['戒指']),
    ],
    '手表': [('女士手表', ['女士', '女表']), ('男士手表', ['男士', '男表'])],
    '围巾丝巾': [('围巾', ['围巾', '围脖']), ('丝巾', ['丝巾']), ('披肩', ['披肩'])],
    '腰带': [('女士腰带', ['女士', '女']), ('男士腰带', ['男士', '男'])],
    '其他配饰': [('墨镜', ['墨镜', '太阳镜']), ('眼镜', ['眼镜', '镜架'])],
    '鞋靴': [
        ('凉鞋', ['凉鞋']), ('高跟鞋', ['高跟']), ('单鞋', ['单鞋', '玛丽珍', '芭蕾']),
        ('运动鞋', ['运动', '帆布', '板鞋', '休闲鞋']),
    ],
}


def _norm_col(c):
    """列名归一化：去空格/全角括号，统一小写。"""
    s = str(c).strip().lower()
    s = s.replace('（', '(').replace('）', ')').replace('\u3000', '')
    return re.sub(r'\s+', '', s)


_ALIAS_TO_FIELD = {}
for _field, _aliases in COLUMN_ALIASES.items():
    for _a in _aliases:
        _ALIAS_TO_FIELD[_norm_col(_a)] = _field


def _blank(v):
    if v is None:
        return True
    try:
        if pd.isna(v):
            return True
    except (TypeError, ValueError):
        pass
    return str(v).strip() == '' or str(v).strip().lower() == 'nan'


# ---------- 上传文件读取 ----------
def _extract_table(grid, filename=''):
    """从原始网格（无表头读取）中定位表头行，返回带列名的 DataFrame。"""
    if grid is None or grid.empty:
        raise CleaningError('文件为空，没有可读取的数据')
    best_idx, best_hits = None, 0
    for i in range(min(len(grid), 8)):
        row = grid.iloc[i]
        hits = sum(1 for v in row if not _blank(v) and _norm_col(v) in _ALIAS_TO_FIELD)
        if hits > best_hits:
            best_idx, best_hits = i, hits
    if best_idx is None or best_hits < 1:
        raise CleaningError(
            '未识别到表头行：请确认文件前几行包含「商品标题 / 售价 / 销量」等列名')
    header = []
    seen = {}
    for j, v in enumerate(grid.iloc[best_idx]):
        name = str(v).strip() if not _blank(v) else f'未命名列{j + 1}'
        if name in seen:
            seen[name] += 1
            name = f'{name}_{seen[name]}'
        else:
            seen[name] = 1
        header.append(name)
    df = grid.iloc[best_idx + 1:].copy()
    df.columns = header
    df = df.dropna(how='all')
    if len(df) == 0:
        raise CleaningError('表头之后没有数据行，请检查文件内容')
    return df.reset_index(drop=True)


def read_upload_table(file):
    """读取上传的 CSV/Excel（自动识别编码、首行或双行表头）。"""
    name = getattr(file, 'name', '') or ''
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise CleaningError(f'仅支持 .csv / .xlsx / .xls 文件，当前文件：{name or "未命名"}')
    data = file.read()
    if not data:
        raise CleaningError('上传的文件内容为空')
    if len(data) > MAX_UPLOAD_BYTES:
        raise CleaningError('文件过大（超过 10MB），请拆分后再上传')
    if ext == '.csv':
        text = None
        for enc in ('utf-8-sig', 'gbk', 'gb18030', 'utf-8'):
            try:
                text = data.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise CleaningError('CSV 编码无法识别，请另存为 UTF-8 或 GBK 编码后重试')
        try:
            grid = pd.read_csv(io.StringIO(text), header=None, dtype=object)
        except Exception as e:  # noqa: BLE001
            raise CleaningError(f'CSV 解析失败：{e}')
    else:
        try:
            grid = pd.read_excel(io.BytesIO(data), header=None, sheet_name=0)
        except Exception as e:  # noqa: BLE001
            raise CleaningError(f'Excel 解析失败：{e}')
    return _extract_table(grid, name)


# ---------- 字段映射 ----------
def _match_sources(df):
    col_map = {_norm_col(c): c for c in df.columns}
    sources = {}
    for internal, aliases in COLUMN_ALIASES.items():
        src = None
        for a in aliases:
            key = _norm_col(a)
            if key in col_map:
                src = col_map[key]
                break
        sources[internal] = src
    return sources


def _resolve_columns(df):
    sources = _match_sources(df)
    missing = [f for f in REQUIRED_FIELDS if sources.get(f) is None]
    if missing:
        parts = []
        for f in missing:
            aliases = '、'.join(COLUMN_ALIASES[f][:6])
            parts.append(f'{FIELD_LABELS[f]}（可识别列名：{aliases} 等）')
        have = '、'.join(str(c) for c in df.columns if not _blank(c))[:200] or '无'
        raise CleaningError('缺少必要的列：' + '；'.join(parts) + '。当前表头：' + have)
    out = pd.DataFrame(index=df.index)
    for internal in COLUMN_ALIASES:
        src = sources.get(internal)
        out[internal] = df[src] if src is not None else pd.NA
    missing_optional = [f for f in COLUMN_ALIASES if f not in REQUIRED_FIELDS and sources.get(f) is None]
    return out, missing_optional


def resolve_columns(df):
    """把原始列名映射到内部字段（缺必要列时抛 CleaningError）。"""
    out, _ = _resolve_columns(df)
    return out


# ---------- 清洗规则 ----------
def _bracket_repl(m):
    inner = m.group(1)
    if any(k in inner for k in _BRACKET_KEEP):
        return inner
    return ''


def clean_title(title):
    if pd.isna(title):
        return None
    s = str(title)
    s = _BRACKET_RE.sub(_bracket_repl, s)
    s = _DECOR_RE.sub('', s)
    s = _PROMO_RE.sub('', s)
    s = s.upper()
    s = _SPACE_RE.sub(' ', s).strip()
    return s if s else None


def is_coach(title):
    if not title or pd.isna(title):
        return False
    t = str(title).lower()
    if '蔻驰' in t:
        return True
    if not _BRAND_RE.search(t):
        return False
    if any(k in t for k in _BOOK_NOISE + _OTHER_BRANDS):
        return False
    return True


def clean_price(price):
    if _blank(price):
        return None
    try:
        p = float(str(price).replace('¥', '').replace('￥', '').replace(',', '').strip())
    except (ValueError, TypeError):
        return None
    if p <= PRICE_MIN or p > PRICE_MAX:
        return None
    return p


def clean_sales(sales):
    if _blank(sales):
        return 0
    s = str(sales).strip()
    if s in {'暂无', '无', '-'}:
        return 0
    m = _WAN_RE.search(s)
    if m:
        return int(float(m.group(1)) * 10000)
    m = _NUM_RE.search(s)
    if m:
        return int(float(m.group(0)))
    return 0


def infer_channel(title, location):
    t = str(title).lower() if not _blank(title) else ''
    loc = str(location).strip() if not _blank(location) else ''
    is_overseas = loc in OVERSEAS_LOCATIONS

    if any(k in t for k in KW_PLATFORM):
        return '平台自营'
    has_official = any(k in t for k in KW_OFFICIAL)
    has_outlet = any(k in t for k in KW_OUTLET)
    if has_official and has_outlet:
        return '官方奥莱'
    if has_official:
        return '官方旗舰'
    if has_outlet:
        return '奥莱店'
    if any(k in t for k in KW_COUNTER):
        return '海外代购' if is_overseas else '专柜渠道'
    if any(k in t for k in KW_DAIGOU):
        return '海外代购'
    if is_overseas:
        return '海外代购'
    return '未知'


def classify_category(title):
    if _blank(title):
        return '未分类'
    t = str(title).lower()
    for cat, kws in CATEGORY_RULES:
        if any(kw in t for kw in kws):
            return cat
    return '未分类'


def classify_sub(title, big_cat):
    if _blank(title):
        return '未分类'
    t = str(title).lower()
    rules = SUB_RULES.get(big_cat)
    if not rules:
        return str(big_cat)
    for sub, kws in rules:
        if any(kw in t for kw in kws):
            return sub
    return f'{big_cat}-其他'


def price_band_of(p):
    if p is None or pd.isna(p):
        return '未知'
    for (lo, hi), lab in zip(zip(PRICE_BINS[:-1], PRICE_BINS[1:]), PRICE_LABELS):
        if lo <= p < hi:
            return lab
    return '未知'


def _clean_pid(v):
    if _blank(v):
        return ''
    s = str(v).strip()
    if s.endswith('.0') and s[:-2].isdigit():
        s = s[:-2]
    return s.replace(' ', '')


def _parse_date(v):
    if _blank(v):
        return date.today()
    d = pd.to_datetime(v, errors='coerce')
    if pd.isna(d):
        return date.today()
    return d.date()


def _stable_pid(name):
    h = hashlib.sha1(str(name).encode('utf-8')).hexdigest()[:12].upper()
    return 'H' + h


def clean_dataframe(raw_df):
    """主入口：输入原始 DataFrame，返回 (clean_df, stats)。缺必要列时抛 CleaningError。"""
    if raw_df is None or len(raw_df) == 0:
        raise CleaningError('文件中没有可处理的数据行')
    df, missing_optional = _resolve_columns(raw_df)
    n_raw = len(df)

    # 原始空值统计（标题或售价为空）
    empty_count = 0
    for _, r in df.iterrows():
        if _blank(r['name']) or _blank(r['price']):
            empty_count += 1

    # 标题清洗 + 品牌校验
    df['name'] = df['name'].apply(clean_title)
    title_empty = df['name'].isna()
    removed_empty_title = int(title_empty.sum())
    df = df[~title_empty].copy()

    coach_mask = df['name'].apply(is_coach)
    removed_non_coach = int((~coach_mask).sum())
    df = df[coach_mask].copy()

    # 价格
    df['price'] = df['price'].apply(clean_price)
    bad_price = df['price'].isna()
    removed_bad_price = int(bad_price.sum())
    df = df[~bad_price].copy()

    # 销量
    df['sales'] = df['sales'].apply(clean_sales).astype(int)

    # 去重：优先 url，其次 pid，再次标题；重复时保留销量最大的一条
    dedup_keys = []
    for _, r in df.iterrows():
        u = '' if _blank(r['url']) else str(r['url']).strip()
        p = _clean_pid(r['pid'])
        if u:
            dedup_keys.append('u:' + u)
        elif p:
            dedup_keys.append('p:' + p)
        else:
            dedup_keys.append('n:' + str(r['name']))
    df['_dedup_key'] = dedup_keys
    df = df.sort_values('sales', ascending=False, kind='stable')
    before = len(df)
    df = df.drop_duplicates(subset='_dedup_key', keep='first')
    removed_duplicate = int(before - len(df))
    df = df.sort_index(kind='stable').drop(columns=['_dedup_key']).copy()

    # 渠道：原始有值沿用，缺失按规则推断
    loc_vals = df['location'].map(lambda v: '' if _blank(v) else str(v).strip())
    title_vals = df['name'].astype(str)
    df['channel'] = [
        str(v).strip() if not _blank(v) else infer_channel(t, l)
        for v, t, l in zip(df['channel'], title_vals, loc_vals)
    ]

    # 品类：原始有值沿用，缺失按规则推断
    df['category'] = [
        str(v).strip() if not _blank(v) else classify_category(t)
        for v, t in zip(df['category'], title_vals)
    ]

    # 小分类：原始有值沿用，缺失按规则推断
    df['sub_category'] = [
        str(v).strip() if not _blank(v) else classify_sub(t, c)
        for v, t, c in zip(df['sub_category'], title_vals, df['category'])
    ]

    # 价格带
    df['price_band'] = df['price'].apply(price_band_of)

    # 平台 / 日期兜底
    df['platform'] = [str(v).strip() if not _blank(v) else '淘宝' for v in df['platform']]
    df['crawl_date'] = df['crawl_date'].apply(_parse_date)

    # 发货地兜底
    df['location'] = loc_vals.reindex(df.index).fillna('')
    df['location'] = [str(v) if str(v) else '未知' for v in df['location']]

    # pid 兜底 + 同批次内唯一化
    pids = []
    used = set()
    for _, r in df.iterrows():
        p = _clean_pid(r['pid']) or _stable_pid(r['name'])
        p = p[:20]
        if p in used:
            n = 2
            while f'{p[:17]}-{n}' in used:
                n += 1
            p = f'{p[:17]}-{n}'
        used.add(p)
        pids.append(p)
    df['pid'] = pids

    df['price'] = df['price'].astype(int)
    df['sales'] = df['sales'].astype(int)

    stats = {
        'raw_count': int(n_raw),
        'empty_count': int(empty_count),
        'removed_empty_title': int(removed_empty_title),
        'removed_non_coach': int(removed_non_coach),
        'removed_bad_price': int(removed_bad_price),
        'removed_duplicate': int(removed_duplicate),
        'removed_total': int(n_raw - len(df)),
        'final_count': int(len(df)),
        'missing_optional': [FIELD_LABELS[f] for f in missing_optional],
    }
    return df.reset_index(drop=True), stats
