from django.urls import path

from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('price/', views.price, name='price'),
    path('category/', views.category, name='category'),
    path('channel/', views.channel, name='channel'),
    path('wordcloud/', views.wordcloud, name='wordcloud'),
    path('forecast/', views.forecast, name='forecast'),
    # 账号
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/password/', views.password_change_view, name='password_change'),
    # 数据导入
    path('import/', views.import_view, name='import'),
]
