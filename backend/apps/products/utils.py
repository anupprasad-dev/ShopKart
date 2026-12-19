import uuid

from django.utils.text import slugify


def unique_slug(model, text, pk=None, max_length=200):
    """Builds a URL slug from text and adds a short random suffix if it is already taken."""
    base = slugify(text)[: max_length - 8] or "item"
    slug = base
    queryset = model.objects.all()
    if pk:
        queryset = queryset.exclude(pk=pk)
    while queryset.filter(slug=slug).exists():
        slug = f"{base}-{uuid.uuid4().hex[:6]}"
    return slug


def cloudinary_variant(url, transformation):
    """
    Returns a resized/optimised version of a Cloudinary image URL,
    e.g. cloudinary_variant(url, "w_400,h_400,c_fill,q_auto,f_auto").
    Non-Cloudinary URLs (for example local files in tests) are returned unchanged.
    """
    marker = "/upload/"
    if url and "res.cloudinary.com" in url and marker in url:
        return url.replace(marker, f"{marker}{transformation}/", 1)
    return url


THUMB = "w_400,h_400,c_fill,q_auto,f_auto"
LARGE = "w_1200,c_limit,q_auto,f_auto"
