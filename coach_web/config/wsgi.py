import os
import sys
import tempfile
import hashlib
from pathlib import Path

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')


def _bootstrap():
    """启动自检：迁移数据库、空库时导入 fixture、无账号时创建管理员。

    云平台（Railway 等）容器每次部署都是新实例，SQLite 可能是新建的空库；
    这里做一次幂等初始化，保证站点启动后即可登录、有数据可看。
    已存在的表、批次与账号不会被覆盖。
    """
    import django

    django.setup()

    from django.conf import settings
    from django.contrib.auth import get_user_model
    from django.core.management import call_command

    lock_name = 'coach_bootstrap_%s.lock' % hashlib.md5(str(settings.BASE_DIR).encode('utf-8')).hexdigest()[:12]
    lock = open(Path(tempfile.gettempdir()) / lock_name, 'w')
    locked = False
    try:
        try:
            import fcntl  # 仅 POSIX；Windows 本地开发无需加锁
            fcntl.flock(lock, fcntl.LOCK_EX)
            locked = True
        except Exception:
            pass

        call_command('migrate', interactive=False, verbosity=0)

        from dashboard.models import Batch, Product

        if not Product.objects.exists() and not Batch.objects.exists():
            fixture = Path(settings.BASE_DIR) / 'dashboard' / 'fixtures' / 'coach_data.json'
            if fixture.exists():
                call_command('loaddata', 'coach_data', verbosity=0)

        User = get_user_model()
        if not User.objects.exists():
            User.objects.create_superuser(
                username=os.environ.get('DJANGO_SUPERUSER_USERNAME', 'lx'),
                email=os.environ.get('DJANGO_SUPERUSER_EMAIL', ''),
                password=os.environ.get('DJANGO_SUPERUSER_PASSWORD', '123456'),
            )
    except Exception as exc:  # pragma: no cover - 初始化失败不应阻止进程启动
        print('[bootstrap] skipped: %s: %s' % (type(exc).__name__, exc), file=sys.stderr)
    finally:
        try:
            if locked:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_UN)
        except Exception:
            pass
        lock.close()


_bootstrap()

application = get_wsgi_application()
