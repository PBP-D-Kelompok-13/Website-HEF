from rest_framework import generics, serializers
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated

from .models import Ingredient


class IngredientAPISerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ["id", "name", "category", "quantity",
                  "expiration_date", "image", "created_at"]
        read_only_fields = ["id", "created_at"]


class _IngredientBase:
    serializer_class = IngredientAPISerializer
    authentication_classes = [TokenAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Ingredient.objects.filter(user=self.request.user)


class IngredientList(_IngredientBase, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class IngredientDetail(_IngredientBase, generics.RetrieveUpdateDestroyAPIView):
    pass