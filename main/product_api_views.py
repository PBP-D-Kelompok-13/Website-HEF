from rest_framework import generics
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny

from .models import Product
from .product_api_serializers import ProductAPISerializer


class ProductPagination(PageNumberPagination):
    page_size = 6
    page_size_query_param = "page_size"
    max_page_size = 50


class ProductListAPIView(generics.ListAPIView):
    serializer_class = ProductAPISerializer
    pagination_class = ProductPagination
    permission_classes = [AllowAny]

    def get_queryset(self):
        params = self.request.query_params
        query = params.get("q", "").strip()
        category = params.get("category", "all").strip()
        eco = params.get("eco", "").strip().lower()
        nutri = params.get("nutri", "").strip().lower()
        saved_only = (
            params.get("saved") == "1" and self.request.user.is_authenticated
        )
        sort = params.get("sort", "eco").strip()
        if sort not in {"eco", "name", "newest"}:
            sort = "eco"

        return (
            Product.objects.search(query)
            .filter_by(
                category=category,
                eco=eco,
                nutri=nutri,
                saved_by=self.request.user if saved_only else None,
                sort=sort,
            )
            .with_saved_flag(self.request.user)
        )


class ProductDetailAPIView(generics.RetrieveAPIView):
    serializer_class = ProductAPISerializer
    permission_classes = [AllowAny]
    lookup_field = "barcode"

    def get_queryset(self):
        return Product.objects.with_saved_flag(self.request.user)
