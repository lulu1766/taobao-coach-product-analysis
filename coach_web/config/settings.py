"""Django 配置 —— Coach 淘宝商品数据分析可视化系统

数据库零配置：默认使用 SQLite（开箱即跑，数据由 fixture 导入）。
如需切换 MySQL：设置环境变量 USE_MYSQL=1，并通过 DB_USER/DB_PASSWORD 等传入连接信息。
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get('SECRET_KEY', 'coach-analysis-django-lstm-echarts-demo-secret-key')
DEBUG = os.environ.get('DEBUG', 'False') == 'True'
# 演示模式：任意账号密码均可进入（默认开启，便于演示；正式使用请设置 DEMO_MODE=0 关闭）
DEMO_MODE = os.environ.get('DEMO_MODE', '1').lower() not in ('0', 'false', 'no', 'off')

ALLOWED_HOSTS = [h.strip() for h in os.environ.get('ALLOWED_HOSTS', '127.0.0.1,localhost').split(',') if h.strip()]
# Railway 会自动注入公网域名，避免忘记配置 ALLOWED_HOSTS 导致 400
_railway_host = (os.environ.get('RAILWAY_PUBLIC_DOMAIN') or '').strip()
if _railway_host and _railway_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(_railway_host)
CSRF_TRUSTED_ORIGINS = [
    f'https://{h}' for h in ALLOWED_HOSTS if h not in ('127.0.0.1', 'localhost')
]
# Railway / Render 等平台在反向代理后终止 TLS，需信任代理转发的协议头，否则登录等 POST 会被 CSRF 拦截
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'dashboard',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

# 认证跳转：未登录访问受保护页面跳登录页；登录后回首页；登出回登录页
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'index'
LOGOUT_REDIRECT_URL = 'login'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'dashboard.context_processors.demo_mode',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# 数据库：默认 SQLite（零配置）；USE_MYSQL=1 时切换 MySQL
if os.environ.get('USE_MYSQL') == '1':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ.get('DB_NAME', 'coach_db'),
            'USER': os.environ.get('DB_USER', 'root'),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', '127.0.0.1'),
            'PORT': os.environ.get('DB_PORT', '3306'),
            'OPTIONS': {'charset': 'utf8mb4'},
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            # 云平台可挂载 Volume 后通过 DB_PATH 指向持久化文件
            'NAME': os.environ.get('DB_PATH') or (BASE_DIR / 'db.sqlite3'),
        }
    }

LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = False

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_STORAGE = 'whitenoise.storage.CompressedStaticFilesStorage'

