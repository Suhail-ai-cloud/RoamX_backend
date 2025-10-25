from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import *

router = DefaultRouter()

# -------------------------------
# Users / Profiles
# -------------------------------
router.register(r'users', UserViewSet, basename='user')
router.register(r'guests', GuestProfileViewSet, basename='guest')
router.register(r'hosts', HostProfileViewSet, basename='host')
router.register(r'host-verifications', HostVerificationViewSet, basename='hostverification')
router.register(r'host-search', HostSearchViewSet, basename='host-search')


# -------------------------------
# Travel Package / Rooms / Activities
# -------------------------------
router.register(r'travel-packages', TravelPackageViewSet, basename='travelpackage')
router.register(r"package-images", PackageImageViewSet)

router.register(r'room-types', RoomTypeViewSet, basename='roomtype')
router.register(r'availability-slots', AvailabilitySlotViewSet, basename='availabilityslot')
router.register(r'activities', ActivityViewSet, basename='activity')
router.register(r'merchandise', PackageMerchandiseViewSet, basename='merchandise')

# -------------------------------
# Bookings / Payments / Add-ons
# -------------------------------
router.register(r'bookings', BookingViewSet, basename='booking')
router.register(r'booking-addons', BookingAddOnViewSet, basename='bookingaddon')
router.register(r'payments', PaymentViewSet, basename='payment')

# -------------------------------
# SOS / Insurance / Chat / Reviews
# -------------------------------
router.register(r'sos-alerts', SOSAlertViewSet, basename='sosalert')
router.register(r'insurance-claims', InsuranceClaimViewSet, basename='insuranceclaim')
router.register(r'chats', ChatThreadViewSet, basename='chat-thread')
router.register(r'chat-utils', ChatUtilityViewSet, basename='chat-utils')
router.register(r'reviews', ReviewViewSet, basename='review')
router.register(r'wishlist', WishlistViewSet, basename='wishlist')


# -------------------------------
# Premium / Promotion / Audit
# -------------------------------
router.register(r'notifications', NotificationViewSet, basename='notification')

router.register(r'premium-listings', PremiumListingViewSet, basename='premiumlisting')
router.register(r"package-promotions", PackagePromotionViewSet, basename="package-promotion")
router.register(r'host-dashboard', HostDashboardViewSet, basename='host-dashboard')
router.register(r'refund', RefundViewSet, basename='refund')
router.register(r'global-search', GlobalSearchViewSet, basename='global-search')




urlpatterns = [
    path("users/me/", me, name="current_user"),
    path('can-review/<int:package_id>/', can_review_package, name='can-review'),
    path("places/", TopPlacesView.as_view(), name="top-places"),
    path('bookings/me/', RefundViewSet.as_view({'get': 'me'}), name='my-bookings'),
    path('', include(router.urls)),
    
]
