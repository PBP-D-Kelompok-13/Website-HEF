from django.urls import path
from .api_views import *
from rest_framework.authtoken import views as authtoken_views

app_name = "api"
urlpatterns = [
    # === DRF API ENDPOINTS ===
    path("auth/token/", authtoken_views.obtain_auth_token, name="api_token_auth"),
    path("auth/logout/", api_logout, name="api_logout"),

    path("user/", user_details, name="user_details"),
]

