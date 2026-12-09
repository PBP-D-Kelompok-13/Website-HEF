from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import ProductSearchHistory


class ProductSearchHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductSearchHistory
        fields = ["id", "query", "searched_at"]
        read_only_fields = ["id", "searched_at"]

    def validate_query(self, value):
        query = value.strip()
        if not query:
            raise serializers.ValidationError("Enter a search query.")
        return query


class ProductSearchHistoryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        history = ProductSearchHistory.objects.filter(user=request.user)[:10]
        return Response(
            {"results": ProductSearchHistorySerializer(history, many=True).data}
        )

    def post(self, request):
        serializer = ProductSearchHistorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        history_item = serializer.save(user=request.user)
        return Response(
            ProductSearchHistorySerializer(history_item).data,
            status=status.HTTP_201_CREATED,
        )
