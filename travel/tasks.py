# travel/tasks.py
from celery import shared_task
from django.utils import timezone
from .models import PackagePromotion

@shared_task
def expire_package_promotions():
    now = timezone.now()
    expired = PackagePromotion.objects.filter(is_active=True, end_date__lte=now)
    for promo in expired:
        promo.is_active = False
        promo.save()
        print(f"Promotion expired: {promo.package.title} - {promo.plan.name}")
