from html import unescape

from django.utils.html import strip_tags
from rest_framework import serializers

from .models import SavedRecipe


def recipe_nutrition(data):
    data = data or {}
    nutrition = data.get("nutrition") or data
    breakdown = nutrition.get("caloricBreakdown") or {}
    return {
        "nutrients": [
            {"name": item["name"], "amount": item.get("amount"), "unit": item.get("unit")}
            for item in nutrition.get("nutrients") or []
            if isinstance(item, dict) and item.get("name")
        ],
        "caloric_breakdown": {
            "carbs": breakdown.get("percentCarbs"),
            "protein": breakdown.get("percentProtein"),
            "fat": breakdown.get("percentFat"),
        },
    }


def plain_text(value):
    return unescape(strip_tags(value or "")).strip()


def recipe_steps(instructions, analyzed=None):
    steps = [
        plain_text(item.get("step"))
        for group in analyzed or []
        for item in group.get("steps", [])
    ]
    return [step for step in steps if step] or [
        text for line in instructions.splitlines() if (text := plain_text(line))
    ]


class SavedRecipeQuerySerializer(serializers.Serializer):
    query = serializers.CharField(max_length=120, required=False, allow_blank=True)
    source = serializers.ChoiceField(choices=SavedRecipe.Source.choices, required=False)
    sort = serializers.ChoiceField(choices=("newest", "oldest", "title"), default="newest")


class SavedRecipeSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    nutrition = serializers.SerializerMethodField()
    health_score = serializers.DecimalField(
        max_digits=5, decimal_places=2, coerce_to_string=False, read_only=True
    )

    class Meta:
        model = SavedRecipe
        fields = (
            "id", "source", "spoonacular_id", "title", "servings", "ready_in_minutes",
            "health_score", "diets", "nutrition", "image_url", "is_draft", "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_image_url(self, recipe):
        if recipe.image_url:
            return recipe.image_url
        if recipe.photo:
            return self.context["request"].build_absolute_uri(recipe.photo.url)
        return None

    def get_nutrition(self, recipe):
        return recipe_nutrition(recipe.nutrition)


class SavedRecipeDetailSerializer(SavedRecipeSerializer):
    ingredient_items = serializers.SerializerMethodField()
    instruction_steps = serializers.SerializerMethodField()

    class Meta(SavedRecipeSerializer.Meta):
        fields = SavedRecipeSerializer.Meta.fields + (
            "description", "ingredient_items", "instructions", "instruction_steps", "source_url",
        )
        read_only_fields = fields

    def get_ingredient_items(self, recipe):
        if recipe.ingredient_items:
            return recipe.ingredient_items
        return [
            {"name": line.strip(), "amount_g": None}
            for line in recipe.ingredients.splitlines()
            if line.strip()
        ]

    def get_instruction_steps(self, recipe):
        if recipe.source == SavedRecipe.Source.OWN:
            return [line.strip() for line in recipe.instructions.splitlines() if line.strip()]
        return recipe_steps(recipe.instructions, (recipe.nutrition or {}).get("analyzedInstructions"))
