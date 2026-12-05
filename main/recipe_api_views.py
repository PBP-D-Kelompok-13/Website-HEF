from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import IsAuthenticated

from .models import SavedRecipe
from .recipe_api_serializers import (
    SavedRecipeDetailSerializer,
    SavedRecipeQuerySerializer,
    SavedRecipeSerializer,
)


class SavedRecipePagination(LimitOffsetPagination):
    default_limit = 20
    max_limit = 50


class OwnerRecipeMixin:
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return SavedRecipe.objects.filter(user=self.request.user)


class SavedRecipeList(OwnerRecipeMixin, ListAPIView):
    serializer_class = SavedRecipeSerializer
    pagination_class = SavedRecipePagination
    ordering = {"newest": ("-created_at", "-pk"), "oldest": ("created_at", "pk"), "title": ("title", "pk")}

    def get_queryset(self):
        params = SavedRecipeQuerySerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        options = params.validated_data
        queryset = super().get_queryset()
        if options.get("query"):
            queryset = queryset.filter(title__icontains=options["query"])
        if options.get("source"):
            queryset = queryset.filter(source=options["source"])
        return queryset.order_by(*self.ordering[options["sort"]])


class SavedRecipeDetail(OwnerRecipeMixin, RetrieveAPIView):
    serializer_class = SavedRecipeDetailSerializer
