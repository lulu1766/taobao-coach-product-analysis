# -*- coding: utf-8 -*-
from django.conf import settings


def demo_mode(request):
    """向模板注入演示模式开关，用于展示提示并隐藏改密入口。"""
    return {'demo_mode': getattr(settings, 'DEMO_MODE', False)}
