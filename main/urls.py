from .comparison_views import (
    compare_add,
    compare_remove,
    compare_clear,
    compare_product_picker,
    compare_save,
    compare_saved_list,
    compare_saved_detail,
    compare_saved_edit,
    compare_saved_delete,
)
from django.urls import path
from .views import *
from .api_views import *

app_name = "main"

urlpatterns = [
    path("", show_landing_page, name="show_landing_page"),

    path('register/', register_account, name='register_account'),
    path('login/', login_account, name='login_account'),
    path("logout/", logout_account, name="logout_account"),

    path("profile/", show_profile_page, name="show_profile_page"),
    path("profile/delete/", delete_account, name="delete_account"),
    path("profile/details/", show_profile_details, name="show_profile_details"),
    path("profile/edit/", edit_profile_details, name="edit_profile_details"),
    path("profile/change-password/", change_password, name="change_password"),
    path("reactivate/", reactivate_account, name="reactivate_account"),
    path("profile/deactivate/", deactivate_account, name="deactivate_account"),

    path("recipes/", recipe_discover, name="recipe_discover"),
    path("recipes/ingredient-suggestions/", recipe_ingredient_suggestions, name="recipe_ingredient_suggestions"),
    path("recipes/saved/", recipe_list, name="recipe_saved_list"),
    path("recipes/spoonacular/<int:spoonacular_id>/", recipe_spoonacular_detail, name="recipe_spoonacular_detail"),
    path("recipes/spoonacular/<int:spoonacular_id>/save/", recipe_save_spoonacular, name="recipe_save_spoonacular"),
    path("recipes/new/", recipe_create, name="recipe_create"),
    path("recipes/<int:pk>/", recipe_detail, name="recipe_detail"),
    path("recipes/<int:pk>/edit/", recipe_update, name="recipe_update"),
    path("recipes/<int:pk>/delete/", recipe_delete, name="recipe_delete"),
    path("compare/", show_compare, name="show_compare"),
    path("compare/add/", compare_add, name="compare_add"),
    path("compare/save/", compare_save, name="compare_save"),
    path("compare/remove/", compare_remove, name="compare_remove"),
    path(
            "compare/products/",
            compare_product_picker,
            name="compare_product_picker",
    ),
    path("compare/clear/", compare_clear, name="compare_clear"),
    path(
        "compare/saved/",
        compare_saved_list,
        name="compare_saved_list",
    ),
    path(
        "compare/saved/<int:pk>/",
        compare_saved_detail,
        name="compare_saved_detail",
    ),
    path(
        "compare/saved/<int:pk>/edit/",
        compare_saved_edit,
        name="compare_saved_edit",
    ),
    path(
        "compare/saved/<int:pk>/delete/",
        compare_saved_delete,
        name="compare_saved_delete",
    ),
    path("pantry/", show_inventory, name="show_inventory"),
    path("pantry/add/", add_ingredient, name="add_ingredient"),
    path("pantry/edit/<int:pk>/", edit_ingredient, name="edit_ingredient"),
    path("pantry/delete/<int:pk>/", delete_ingredient, name="delete_ingredient"),
    path("api/pantry/", get_ingredients_json, name="get_ingredients_json"),
    path("discover/", discover, name="discover"),
    path("discover/new/", product_create, name="product_create"),
    path("products/lookup/<str:barcode>/", lookup_product, name="lookup_product"),
    path("products/<str:barcode>/", product_detail, name="product_detail"),
    path("products/<str:barcode>/edit/", product_edit, name="product_edit"),
    path("products/<str:barcode>/delete/", product_delete, name="product_delete"),
    path("products/<str:barcode>/bookmark/", toggle_bookmark, name="toggle_bookmark"),
    path("api/products/", products_json, name="products_json"),
    path("api/products/<str:barcode>/", product_json, name="product_json"),

    # === DRF API ENDPOINTS ===
    path("api/user/", user_details, name="user_details"),

]
