from django.core.exceptions import ValidationError
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .comparison_selection import validate_comparison
from .models import Product


class ComparisonProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ("barcode", "name", "brand", "quantity", "image_url", "eco_grade", "nutri_grade")


@api_view(["GET"])
@permission_classes([AllowAny])
def compare_products(request):
    """Return the selected Discover products in the order of the mobile slots."""
    try:
        codes = validate_comparison(request.query_params.getlist("barcode"))
    except ValidationError as error:
        return Response({"detail": error.messages}, status=status.HTTP_400_BAD_REQUEST)

    products = Product.objects.in_bulk(codes, field_name="barcode")
    if any(code not in products for code in codes):
        return Response({"detail": "A selected product is no longer available."},
                        status=status.HTTP_404_NOT_FOUND)

    ordered = [products[code] for code in codes]
    return Response({"results": ComparisonProductSerializer(ordered, many=True).data})
