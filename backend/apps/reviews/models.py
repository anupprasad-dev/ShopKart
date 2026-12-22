from django.conf import settings
from django.db import models


class Review(models.Model):
    """
    A customer's rating and opinion of a product. Only customers who received the product can
    write one (checked on the server), and each customer can review a product once.
    """

    product = models.ForeignKey("products.Product", on_delete=models.CASCADE, related_name="reviews")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=100, blank=True)
    comment = models.TextField(max_length=1000, blank=True)

    # Staff can hide a review that breaks the rules. A hidden review is not shown and not counted.
    is_visible = models.BooleanField(default=True, db_index=True)
    hidden_reason = models.CharField(max_length=200, blank=True)
    hidden_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    hidden_at = models.DateTimeField(null=True, blank=True)

    # The seller of the product may answer once (and edit the answer).
    seller_reply = models.TextField(max_length=500, blank=True)
    seller_replied_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["product", "customer"], name="one_review_per_customer_per_product"),
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name="review_rating_1_to_5"),
        ]
        indexes = [models.Index(fields=["product", "is_visible"])]

    def __str__(self):
        return f"{self.rating}* for {self.product_id} by {self.customer_id}"
