from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import (
    api_view, authentication_classes, permission_classes,
)
from rest_framework.response import Response

from main.serializers import (
    CustomUserRegistrationSerializer,
    CustomUserSerializer,
)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def api_register(request):
    serializer = CustomUserRegistrationSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = serializer.save()
    return Response(
        CustomUserSerializer(user).data,
        status=status.HTTP_201_CREATED,
    )

@api_view(["POST"])
@authentication_classes([TokenAuthentication])
@permission_classes([IsAuthenticated])
def api_logout(request):
    request.auth.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_details(request):
    serializer = CustomUserSerializer(request.user)
    return Response(serializer.data)
