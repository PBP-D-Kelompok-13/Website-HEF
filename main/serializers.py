from django.utils.html import strip_tags
from rest_framework import serializers

from main.models import CustomUser

class CustomUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = [
            "id", "username", "email", "date_of_birth"
        ]
