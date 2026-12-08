from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import (
    SAFE_METHODS,
    AllowAny,
    BasePermission,
    IsAuthenticated,
    IsAuthenticatedOrReadOnly,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Bookmark, Product
from .product_api_serializers import ProductAPISerializer, can_manage_product
from .services.open_food_facts import fetch_and_save_product


class ProductPagination(PageNumberPagination):
    page_size = 6
    page_size_query_param = "page_size"
    max_page_size = 50


class IsProductOwnerOrStaff(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return can_manage_product(request.user, obj)


class ProductListAPIView(generics.ListCreateAPIView):
    serializer_class = ProductAPISerializer
    pagination_class = ProductPagination
    permission_classes = [IsAuthenticatedOrReadOnly]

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

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class ProductDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProductAPISerializer
    permission_classes = [IsProductOwnerOrStaff]
    lookup_field = "barcode"

    def get_queryset(self):
        return Product.objects.with_saved_flag(self.request.user)


class ProductLookupAPIView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, barcode):
        barcode = (barcode or "").strip()
        if not barcode.isdigit() or not (8 <= len(barcode) <= 14):
            return Response(
                {"detail": "Please enter a valid barcode (8-14 digits)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        product = (
            Product.objects.with_saved_flag(request.user)
            .filter(barcode=barcode)
            .first()
        )
        if product is not None:
            serializer = ProductAPISerializer(
                product, context={"request": request}
            )
            return Response(serializer.data, status=status.HTTP_200_OK)

        if not request.user.is_authenticated:
            return Response(
                {"detail": "Please log in to import new products."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        product = fetch_and_save_product(barcode, user=request.user)
        if product is None:
            return Response(
                {"detail": f"Barcode {barcode} was not found on Open Food Facts."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ProductAPISerializer(
            product, context={"request": request}
        )
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ProductBookmarkToggleAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, barcode):
        product = get_object_or_404(Product, barcode=barcode)
        bookmark, created = Bookmark.objects.get_or_create(
            user=request.user, product=product
        )
        if created:
            message = f"Saved {product.name}."
        else:
            bookmark.delete()
            message = f"Removed {product.name} from saved."
        return Response(
            {"saved": created, "barcode": product.barcode, "message": message},
            status=status.HTTP_200_OK,
        )
