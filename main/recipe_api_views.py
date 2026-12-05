from collections.abc import Mapping

import requests
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.http import FileResponse
from rest_framework import status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView, get_object_or_404
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from .models import SavedRecipe
from .recipe_api_serializers import (
    AuthorRecipeSerializer,
    SavedRecipeDetailSerializer,
    SavedRecipeQuerySerializer,
    SavedRecipeSerializer,
)
from .recipe_validation import analysis_ingredient_lines, ingredient_text
from .services.recipe_analyzer import analyze_with_spoonacular


class SavedRecipePagination(LimitOffsetPagination):
    default_limit = 20
    max_limit = 50


class OwnerRecipeMixin:
    permission_classes = (IsAuthenticated,)

    def get_queryset(self):
        return SavedRecipe.objects.filter(user=self.request.user)


class RecipeProviderUnavailable(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_detail = "Spoonacular is unavailable right now. Please try again shortly."


class RecipeConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This recipe has changed. Refresh it before editing again."


class RecipeAnalysisThrottle(UserRateThrottle):
    scope = "recipe-analysis"
    rate = "20/min"


def call_spoonacular(operation, *, resource=False, **kwargs):
    try:
        return operation(**kwargs)
    except requests.HTTPError as exc:
        if resource and exc.response is not None and exc.response.status_code == 404:
            raise NotFound("Spoonacular recipe not found.") from exc
        raise RecipeProviderUnavailable() from exc
    except (ImproperlyConfigured, requests.RequestException, ValueError) as exc:
        raise RecipeProviderUnavailable() from exc


class RecipeAuthorMixin:
    def get_serializer_class(self):
        if self.request.method in {"POST", "PUT", "PATCH"}:
            return AuthorRecipeSerializer
        return super().get_serializer_class()

    def get_throttles(self):
        throttles = super().get_throttles()
        if self.request.method in {"POST", "PUT", "PATCH"}:
            throttles.append(RecipeAnalysisThrottle())
        return throttles

    def save_authored_recipe(self, request, recipe, *, partial=False):
        serializer = self.get_serializer(data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data.copy()
        action = values.pop("action", "draft" if recipe.is_draft else "analyze")
        if values.pop("remove_photo", False):
            recipe.photo = None

        for field, value in values.items():
            setattr(recipe, field, value)
        if "ingredient_items" in values:
            recipe.ingredients = ingredient_text(recipe.ingredient_items)
            if len(recipe.ingredients) > SavedRecipe._meta.get_field("ingredients").max_length:
                raise ValidationError({"ingredient_items": "The combined ingredient text is too long."})

        recipe.is_draft = action == "draft"
        recipe.nutrition = {}
        recipe.health_score = None
        recipe.diets = []
        if not recipe.is_draft:
            ingredients = analysis_ingredient_lines(recipe.ingredient_items)
            analysis = call_spoonacular(
                analyze_with_spoonacular,
                title=recipe.title,
                ingredients=ingredients or recipe.ingredients,
                instructions=recipe.instructions,
                servings=recipe.servings,
            )
            if not isinstance(analysis, Mapping) or not isinstance(analysis.get("nutrition"), Mapping):
                raise RecipeProviderUnavailable()
            recipe.nutrition = analysis
            recipe.health_score = analysis.get("healthScore")
            recipe.diets = analysis.get("diets") or []

        if recipe.pk is None:
            recipe.save()
        else:
            with transaction.atomic():
                current = self.get_queryset().select_for_update().filter(pk=recipe.pk).first()
                if current is None or current.updated_at != recipe.updated_at:
                    raise RecipeConflict()
                recipe.save()

        return SavedRecipeDetailSerializer(recipe, context=self.get_serializer_context()).data


class SavedRecipeList(RecipeAuthorMixin, OwnerRecipeMixin, ListCreateAPIView):
    serializer_class = SavedRecipeSerializer
    pagination_class = SavedRecipePagination
    ordering = {"newest": ("-created_at", "-pk"), "oldest": ("created_at", "pk"), "title": ("title", "pk")}

    def create(self, request, *args, **kwargs):
        recipe = SavedRecipe(user=request.user, source=SavedRecipe.Source.OWN)
        return Response(self.save_authored_recipe(request, recipe), status=status.HTTP_201_CREATED)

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


class SavedRecipeDetail(RecipeAuthorMixin, OwnerRecipeMixin, RetrieveUpdateDestroyAPIView):
    serializer_class = SavedRecipeDetailSerializer

    def update(self, request, *args, **kwargs):
        recipe = self.get_object()
        if recipe.source != SavedRecipe.Source.OWN:
            raise PermissionDenied("Only recipes you created can be edited.")
        return Response(self.save_authored_recipe(request, recipe, partial=kwargs.get("partial", False)))


class SavedRecipePhoto(OwnerRecipeMixin, APIView):
    def get(self, request, pk):
        recipe = get_object_or_404(self.get_queryset(), pk=pk)
        if not recipe.photo:
            raise NotFound()
        try:
            photo = recipe.photo.open("rb")
        except FileNotFoundError as exc:
            raise NotFound() from exc
        signature = photo.read(8)
        photo.seek(0)
        if signature.startswith(b"\xff\xd8\xff"):
            content_type = "image/jpeg"
        elif signature.startswith(b"\x89PNG\r\n\x1a\n"):
            content_type = "image/png"
        else:
            photo.close()
            raise NotFound()
        return FileResponse(photo, content_type=content_type, headers={"Cache-Control": "private, no-store"})
