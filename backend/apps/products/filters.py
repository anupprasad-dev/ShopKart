from django.db.models import Q
from django_filters import rest_framework as filters

from .models import Product


class ProductFilter(filters.FilterSet):
    # category=<slug> also matches products in its sub categories
    category = filters.CharFilter(method="filter_category")
    min_price = filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = filters.NumberFilter(field_name="price", lookup_expr="lte")
    brand = filters.CharFilter(field_name="brand", lookup_expr="iexact")
    store = filters.CharFilter(field_name="seller__store__slug")
    in_stock = filters.BooleanFilter(method="filter_in_stock")
    min_rating = filters.NumberFilter(field_name="rating_average", lookup_expr="gte")

    class Meta:
        model = Product
        fields = []

    def filter_category(self, queryset, name, value):
        return queryset.filter(Q(category__slug=value) | Q(category__parent__slug=value))

    def filter_in_stock(self, queryset, name, value):
        return queryset.filter(stock__gt=0) if value else queryset.filter(stock=0)
