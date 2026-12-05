import re
from decimal import Decimal
from html import unescape

from django.urls import reverse
from django.utils.html import strip_tags
from rest_framework import serializers

from .models import SavedRecipe
from .recipe_validation import validate_recipe_photo


def recipe_nutrition(data):
    data = data if isinstance(data, dict) else {}
    nested = data.get("nutrition")
    nutrition = nested if isinstance(nested, dict) else data
    nutrients = nutrition.get("nutrients")
    breakdown = nutrition.get("caloricBreakdown")
    breakdown = breakdown if isinstance(breakdown, dict) else {}
    return {
        "nutrients": [
            {"name": item["name"], "amount": item.get("amount"), "unit": item.get("unit")}
            for item in (nutrients if isinstance(nutrients, list) else [])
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
    if any(steps):
        return [step for step in steps if step]
    lines = re.sub(r"</(?:li|p|div)>|<br\s*/?>", "\n", instructions, flags=re.IGNORECASE)
    return [text for line in lines.splitlines() if (text := plain_text(line))]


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
            url = reverse("api:recipe_photo", kwargs={"pk": recipe.pk})
            return self.context["request"].build_absolute_uri(url)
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


class AuthorIngredientSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    amount_g = serializers.DecimalField(
        min_value=Decimal("0.01"), max_value=Decimal("10000"), max_digits=8, decimal_places=2
    )


class AuthorRecipeSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120)
    description = serializers.CharField(max_length=4000, required=False, allow_blank=True)
    instructions = serializers.CharField(max_length=10000, required=False, allow_blank=True)
    servings = serializers.IntegerField(min_value=1, max_value=50)
    ingredient_items = serializers.JSONField()
    photo = serializers.FileField(required=False, validators=[validate_recipe_photo])
    remove_photo = serializers.BooleanField(required=False)
    action = serializers.ChoiceField(choices=("draft", "analyze"), required=False)

    def validate_ingredient_items(self, value):
        # Use a fresh root so a PATCH still requires complete rows when this field is supplied.
        ingredients = AuthorIngredientSerializer(data=value, many=True, min_length=1, max_length=30)
        ingredients.is_valid(raise_exception=True)
        return [
            {"name": item["name"], "amount_g": format(item["amount_g"], "f")}
            for item in ingredients.validated_data
        ]

    def validate(self, attrs):
        if attrs.get("remove_photo") and "photo" in attrs:
            raise serializers.ValidationError({"photo": "Upload or remove the photo in one request."})
        return attrs
