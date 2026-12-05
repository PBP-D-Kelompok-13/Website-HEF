from django.urls import path
from .api_views import (
    api_deactivate_account,
    api_change_password,
    api_logout,
    api_reactivate_account,
    api_register,
    user_details,
)
from rest_framework.authtoken import views as authtoken_views
from .recipe_api_views import SavedRecipeDetail, SavedRecipeList, SavedRecipePhoto

app_name = "api"
urlpatterns = [
    # === DRF API ENDPOINTS ===
    path("auth/register/", api_register, name="api_register"),
    path("auth/reactivate/", api_reactivate_account, name="api_reactivate_account"),
    path("auth/token/", authtoken_views.obtain_auth_token, name="api_token_auth"),
    path("auth/logout/", api_logout, name="api_logout"),

    path("user/", user_details, name="user_details"),
    path("user/password/", api_change_password, name="api_change_password"),
    path("user/deactivate/", api_deactivate_account, name="api_deactivate_account"),
    path("recipes/", SavedRecipeList.as_view(), name="recipe_list"),
    path("recipes/<int:pk>/photo/", SavedRecipePhoto.as_view(), name="recipe_photo"),
    path("recipes/<int:pk>/", SavedRecipeDetail.as_view(), name="recipe_detail"),
]
