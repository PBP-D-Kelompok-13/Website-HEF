from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from .models import SavedRecipe
from .recipe_api_serializers import (
    SavedRecipeDetailSerializer,
    plain_text,
    recipe_nutrition,
    recipe_steps,
)
from .recipe_api_views import OwnerRecipeMixin, RecipeProviderUnavailable, call_spoonacular
from .services.recipe_analyzer import (
    RECIPE_MAX_OFFSET,
    RECIPE_PAGE_SIZE,
    get_spoonacular_recipe,
    search_spoonacular_ingredients,
    search_spoonacular_recipes,
    spoonacular_ingredient_items,
    spoonacular_saved_defaults,
)


class DiscoverQuerySerializer(serializers.Serializer):
    query = serializers.CharField(max_length=120, allow_blank=True, default="")
    diet = serializers.ChoiceField(
        choices=("vegetarian", "vegan", "gluten free"), allow_blank=True, default=""
    )
    max_ready_time = serializers.IntegerField(min_value=1, max_value=1440, required=False)
    offset = serializers.IntegerField(min_value=0, max_value=RECIPE_MAX_OFFSET, default=0)
    sort = serializers.ChoiceField(choices=("popularity", "healthiness", "time"), default="popularity")


class IngredientQuerySerializer(serializers.Serializer):
    query = serializers.CharField(max_length=80, allow_blank=True, default="")


class RecipeDiscoveryThrottle(UserRateThrottle):
    scope = "recipe-discovery"
    rate = "30/min"


class RecipeSuggestionThrottle(UserRateThrottle):
    scope = "recipe-suggestions"
    rate = "60/min"


class SpoonacularRecipeView(OwnerRecipeMixin, APIView):
    throttle_classes = (RecipeDiscoveryThrottle,)

    def get_queryset(self):
        return super().get_queryset().filter(source=SavedRecipe.Source.SPOONACULAR)


def external_recipe(item, saved_id):
    return {
        "spoonacular_id": item["id"],
        "source": SavedRecipe.Source.SPOONACULAR,
        "title": item.get("title") or "Recipe",
        "category": (item.get("cuisines") or item.get("dishTypes") or ["Recipe"])[0].title(),
        "servings": item.get("servings") or 1,
        "ready_in_minutes": item.get("readyInMinutes"),
        "health_score": item.get("healthScore"),
        "diets": item.get("diets") or [],
        "image_url": item.get("image") or None,
        "nutrition": recipe_nutrition(item.get("nutrition")),
        "saved_id": saved_id,
    }


def get_external_recipe(spoonacular_id):
    result = call_spoonacular(get_spoonacular_recipe, recipe_id=spoonacular_id, resource=True)
    if not isinstance(result, dict) or result.get("id") != spoonacular_id:
        raise RecipeProviderUnavailable()
    return result


class DiscoverRecipes(SpoonacularRecipeView):
    def get(self, request):
        params = DiscoverQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        options = params.validated_data
        payload = call_spoonacular(
            search_spoonacular_recipes,
            query=options["query"],
            diet=options["diet"],
            max_ready_time=options.get("max_ready_time"),
            offset=options["offset"],
            sort=options["sort"],
        )
        if not isinstance(payload, dict):
            raise RecipeProviderUnavailable()
        items = payload.get("results")
        total = payload.get("totalResults")
        if not isinstance(items, list) or not isinstance(total, int) or any(
            not isinstance(item, dict) or not isinstance(item.get("id"), int) for item in items
        ):
            raise RecipeProviderUnavailable()

        saved = dict(
            self.get_queryset().filter(spoonacular_id__in=[item["id"] for item in items])
            .values_list("spoonacular_id", "pk")
        )
        next_offset = options["offset"] + RECIPE_PAGE_SIZE
        more_results = bool(items) and next_offset < total and next_offset <= RECIPE_MAX_OFFSET
        return Response({
            "count": total,
            "offset": options["offset"],
            "next_offset": next_offset if more_results else None,
            "results": [external_recipe(item, saved.get(item["id"])) for item in items],
        })


class SpoonacularRecipeDetail(SpoonacularRecipeView):
    def get(self, request, spoonacular_id):
        if not 0 < spoonacular_id <= 2**63 - 1:
            raise NotFound()
        data = get_external_recipe(spoonacular_id)
        saved_id = self.get_queryset().filter(spoonacular_id=spoonacular_id).values_list("pk", flat=True).first()
        instructions = data.get("instructions") or ""
        detail = external_recipe(data, saved_id)
        detail.update({
            "description": plain_text(data.get("summary")),
            "ingredient_items": spoonacular_ingredient_items(data),
            "instructions": plain_text(instructions),
            "instruction_steps": recipe_steps(instructions, data.get("analyzedInstructions")),
            "source_url": data.get("sourceUrl") or "",
        })
        return Response(detail)


class BookmarkRecipe(SpoonacularRecipeView):
    def post(self, request, spoonacular_id):
        if not 0 < spoonacular_id <= 2**63 - 1:
            raise NotFound()
        recipe = self.get_queryset().filter(spoonacular_id=spoonacular_id).first()
        created = False
        if recipe is None:
            data = get_external_recipe(spoonacular_id)
            recipe, created = self.get_queryset().get_or_create(
                user=request.user,
                source=SavedRecipe.Source.SPOONACULAR,
                spoonacular_id=spoonacular_id,
                defaults=spoonacular_saved_defaults(data),
            )
        serializer = SavedRecipeDetailSerializer(recipe, context={"request": request})
        return Response(serializer.data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class RecipeIngredientSuggestions(SpoonacularRecipeView):
    throttle_classes = (RecipeSuggestionThrottle,)

    def get(self, request):
        params = IngredientQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        query = params.validated_data["query"]
        if len(query) < 2:
            return Response({"results": []})
        payload = call_spoonacular(search_spoonacular_ingredients, query=query)
        if not isinstance(payload, list):
            raise RecipeProviderUnavailable()
        return Response({"results": [
            {"name": item["name"].strip()}
            for item in payload[:8]
            if isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"].strip()
        ]})
