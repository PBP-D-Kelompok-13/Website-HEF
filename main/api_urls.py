from django.urls import path
from rest_framework.authtoken import views as authtoken_views
from .comparison_api import compare_products
from .ingredient_api_views import IngredientDetail, IngredientList
from .product_api_views import (
    ProductBookmarkToggleAPIView,
    ProductDetailAPIView,
    ProductListAPIView,
    ProductLookupAPIView,
)

from .api_views import (
    api_change_password,
    api_deactivate_account,
    api_logout,
    api_reactivate_account,
    api_register,
    user_details,
)
from .recipe_api_views import SavedRecipeDetail, SavedRecipeList, SavedRecipePhoto
from .recipe_discovery_api import (
    BookmarkRecipe,
    DiscoverRecipes,
    RecipeIngredientSuggestions,
    SpoonacularRecipeDetail,
)
from .product_search_history_api import ProductSearchHistoryAPIView

app_name = "api"
urlpatterns = [
    # === DRF API ENDPOINTS ===
    path("auth/register/", api_register, name="api_register"),
    path("auth/reactivate/", api_reactivate_account, name="api_reactivate_account"),
    path("auth/token/", authtoken_views.obtain_auth_token, name="api_token_auth"),
    path("auth/logout/", api_logout, name="api_logout"),

    path("user/", user_details, name="user_details"),
    path(
        "user/product-search-history/",
        ProductSearchHistoryAPIView.as_view(),
        name="product_search_history",
    ),
    path("user/password/", api_change_password, name="api_change_password"),
    path("user/deactivate/", api_deactivate_account, name="api_deactivate_account"),

    path("recipes/discover/", DiscoverRecipes.as_view(), name="recipe_discover"),
    path(
        "recipes/ingredient-suggestions/",
        RecipeIngredientSuggestions.as_view(),
        name="recipe_ingredient_suggestions",
    ),
    path(
        "recipes/spoonacular/<int:spoonacular_id>/",
        SpoonacularRecipeDetail.as_view(),
        name="recipe_spoonacular_detail",
    ),
    path(
        "recipes/spoonacular/<int:spoonacular_id>/save/",
        BookmarkRecipe.as_view(),
        name="recipe_spoonacular_save",
    ),
    path("recipes/", SavedRecipeList.as_view(), name="recipe_list"),
    path("recipes/<int:pk>/photo/", SavedRecipePhoto.as_view(), name="recipe_photo"),
    path("recipes/<int:pk>/", SavedRecipeDetail.as_view(), name="recipe_detail"),
    path("ingredients/", IngredientList.as_view(), name="ingredient_list"),
    path("ingredients/<int:pk>/", IngredientDetail.as_view(), name="ingredient_detail"),
    path("comparisons/", compare_products, name="compare_products"),
    path("products/", ProductListAPIView.as_view(), name="product_list"),
    path(
        "products/lookup/<str:barcode>/",
        ProductLookupAPIView.as_view(),
        name="product_lookup",
    ),
    path(
        "products/<str:barcode>/bookmark/",
        ProductBookmarkToggleAPIView.as_view(),
        name="product_bookmark",
    ),
    path("products/<str:barcode>/", ProductDetailAPIView.as_view(), name="product_detail"),
]
