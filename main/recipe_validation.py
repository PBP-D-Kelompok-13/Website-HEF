from django.core.exceptions import ValidationError


def validate_recipe_photo(photo):
    if not photo.size:
        raise ValidationError("The photo is empty.")
    if photo.size > 10 * 1024 * 1024:
        raise ValidationError("The photo must be 10 MB or smaller.")
    if photo.content_type not in {"image/jpeg", "image/png"}:
        raise ValidationError("Upload a JPG or PNG image.")
    signature = photo.read(8)
    photo.seek(0)
    if not (signature.startswith(b"\xff\xd8\xff") or signature.startswith(b"\x89PNG\r\n\x1a\n")):
        raise ValidationError("The uploaded file is not a valid JPG or PNG image.")


def ingredient_text(items):
    return "\n".join(
        f"{item['name']} — {item['amount_g']} g" if item.get("amount_g") else item["name"]
        for item in items
    )


def analysis_ingredient_lines(items):
    return [
        f"{item['amount_g']} g {item['name']}" if item.get("amount_g") else item["name"]
        for item in items
    ]
