from django.contrib import admin

from .models import Batch, Product, MonthlySales, SalesForecast, ModelMetric


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ('month', 'source_file', 'raw_count', 'clean_count', 'overwritten', 'imported_at')
    search_fields = ('month', 'source_file')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('pid', 'name', 'price', 'sales', 'price_band',
                    'category', 'sub_category', 'channel', 'batch_month', 'crawl_date')
    list_filter = ('batch_month', 'category', 'channel', 'price_band')
    search_fields = ('pid', 'name')
    list_per_page = 30


@admin.register(MonthlySales)
class MonthlySalesAdmin(admin.ModelAdmin):
    list_display = ('target', 'month', 'sales')
    list_filter = ('target',)


@admin.register(SalesForecast)
class SalesForecastAdmin(admin.ModelAdmin):
    list_display = ('target', 'month', 'predicted_sales', 'model_name')
    list_filter = ('target', 'model_name')


@admin.register(ModelMetric)
class ModelMetricAdmin(admin.ModelAdmin):
    list_display = ('target', 'mae', 'mape', 'rmse', 'sample_count', 'epochs')
