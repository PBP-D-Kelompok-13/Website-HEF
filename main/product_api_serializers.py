from rest_framework import serializers

from .models import Bookmark, Product

GATED_NONE_FIELDS = (
    "sugars_100g",
    "salt_100g",
    "fat_100g",
    "calories_100g",
    "kj_100g",
    "fiber_100g",
    "co2_kg",
    "co2_agriculture",
    "co2_processing",
    "co2_packaging",
    "co2_transport",
)

GATED_STR_FIELDS = (
    "sugars_level",
    "salt_level",
    "fat_level",
    "origin",
    "packaging",
    "ingredients",
    "allergens",
)


def can_manage_product(user, product):
    return bool(
        user
        and user.is_authenticated
        and (user.is_staff or product.created_by_id == user.id)
    )


class ProductAPISerializer(serializers.ModelSerializer):
    label_list = serializers.ReadOnlyField()
    eco_summary = serializers.ReadOnlyField()
    nutri_summary = serializers.ReadOnlyField()
    co2_parts = serializers.ReadOnlyField()
    is_saved = serializers.SerializerMethodField()
    can_manage = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "barcode",
            "name",
            "brand",
            "category",
            "quantity",
            "description",
            "image_url",
            "labels",
            "label_list",
            "eco_grade",
            "nutri_grade",
            "nova_group",
            "eco_summary",
            "nutri_summary",
            "sugars_100g",
            "sugars_level",
            "salt_100g",
            "salt_level",
            "fat_100g",
            "fat_level",
            "calories_100g",
            "kj_100g",
            "fiber_100g",
            "co2_kg",
            "co2_agriculture",
            "co2_processing",
            "co2_packaging",
            "co2_transport",
            "co2_parts",
            "origin",
            "packaging",
            "ingredients",
            "allergens",
            "is_saved",
            "can_manage",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance is not None:
            self.fields["barcode"].read_only = True

    def validate_barcode(self, value):
        code = (value or "").strip()
        if not code.isdigit() or not (8 <= len(code) <= 14):
            raise serializers.ValidationError("Barcode must be 8-14 digits.")
        return code

    def update(self, instance, validated_data):
        validated_data.pop("barcode", None)
        return super().update(instance, validated_data)

    def _request_user(self):
        request = self.context.get("request")
        return getattr(request, "user", None)

    def get_is_saved(self, obj):
        annotated = getattr(obj, "is_saved", None)
        if annotated is not None:
            return bool(annotated)
        user = self._request_user()
        if not user or not user.is_authenticated:
            return False
        return Bookmark.objects.filter(user=user, product=obj).exists()

    def get_can_manage(self, obj):
        return can_manage_product(self._request_user(), obj)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        user = self._request_user()
        if not user or not user.is_authenticated:
            for field in GATED_NONE_FIELDS:
                data[field] = None
            for field in GATED_STR_FIELDS:
                data[field] = ""
            data["co2_parts"] = []
        return data
