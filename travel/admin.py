from django.contrib import admin
from django.utils.html import format_html
from .models import *

# -------------------------------
# User / Profiles
# -------------------------------
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('email', 'role', 'is_staff', 'is_superuser', 'date_joined')
    search_fields = ('email',)
    list_filter = ('role', 'is_staff', 'is_superuser')


@admin.register(GuestProfile)
class GuestProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'verified_email', 'verified_phone')
    search_fields = ('user__email',)


@admin.register(HostProfile)
class HostProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'verified', 'rating', 'is_premium')
    search_fields = ('user__email',)
    list_filter = ('verified', 'is_premium')


@admin.register(HostVerification)
class HostVerificationAdmin(admin.ModelAdmin):
    list_display = ('host', 'police_check', 'video_call_verified', 'approved')
    list_filter = ('police_check', 'video_call_verified', 'approved')


# -------------------------------
# Travel Packages / Rooms / Activities
# -------------------------------
class PackageImageInline(admin.TabularInline):
    model = PackageImage
    extra = 3
    fields = ("image", "caption")


@admin.register(TravelPackage)
class TravelPackageAdmin(admin.ModelAdmin):
    list_display = ('title', 'host', 'location', 'price_per_person', 'is_premium','search_keyword',)
    search_fields = ["title", "location", "search_keyword__name", "search_keyword__synonyms__synonym"]
    list_filter = ('is_premium',)
    autocomplete_fields = ['search_keyword']
    inlines = [PackageImageInline]


@admin.register(PackageImage)
class PackageImageAdmin(admin.ModelAdmin):
    list_display = ('travel_package', 'caption')


@admin.register(RoomType)
class RoomTypeAdmin(admin.ModelAdmin):
    list_display = ('travel_package', 'room_type', 'capacity', 'price')
    search_fields = ('room_type', 'travel_package__title')


# -------------------------------
# SlotRoom Inline for AvailabilitySlot
# -------------------------------
class SlotRoomInline(admin.TabularInline):
    """
    Inline to define number of rooms of each type for an AvailabilitySlot.
    """
    model = SlotRoom
    extra = 1
    min_num = 1
    fields = ('room_type', 'quantity')
    autocomplete_fields = ['room_type']


@admin.register(AvailabilitySlot)
class AvailabilitySlotAdmin(admin.ModelAdmin):
    list_display = (
        'travel_package',
        'start_date',
        'end_date',
        'booked_family_rooms',
        'available_family_rooms',
        'booked_couple_rooms',
        'available_couple_rooms',
        'booked_shared_beds',
        'available_shared_beds',
    )
    readonly_fields = (
        'available_family_rooms',
        'available_couple_rooms',
        'available_shared_beds',
    )
    list_filter = ('start_date', 'end_date')
    search_fields = ('travel_package__title',)


    inlines = [SlotRoomInline]




@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'type', 'message', 'created_at', 'is_read')  # Use 'is_read' here
    list_filter = ('type', 'is_read', 'created_at')  # And here
    search_fields = ('user__email', 'message')




class MerchandiseImageInline(admin.TabularInline):
    model = MerchandiseImage
    extra = 1
    readonly_fields = ['image_preview']

    def image_preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="height:50px;" />', obj.image.url)
        return ""
    image_preview.short_description = "Preview"


# Admin for PackageMerchandise
@admin.register(PackageMerchandise)
class PackageMerchandiseAdmin(admin.ModelAdmin):
    list_display = ('name', 'travel_package', 'price')
    search_fields = ('name', 'travel_package__title')
    list_filter = ('travel_package',)
    inlines = [MerchandiseImageInline]  # Add inline to show related images



# -------------------------------
# Bookings / Payments / Add-ons
# -------------------------------
@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        'guest',
        'availability_slot',
        'room_type',
        'guests_count',
        'status',
        'special_arrangement',
        'female_only',
        'family_only',
    )
    list_filter = ('status', 'room_type', 'special_arrangement', 'female_only', 'family_only')
    search_fields = ('guest__email', 'availability_slot__travel_package__title')

    readonly_fields = ('created_at', 'updated_at')

    def save_model(self, request, obj, form, change):
        # Ensure per-room capacity check happens on admin save as well
        if not change:  # only new bookings
            slot = obj.availability_slot
            # Compute already booked for this room_type
            booked_count = sum(
                b.guests_count for b in slot.bookings.filter(room_type=obj.room_type)
            )
            # Fetch the room_type capacity from SlotRoom if you have it
            room_type_obj = slot.travel_package.room_types.filter(room_type=obj.room_type).first()
            if not room_type_obj:
                raise ValueError(f"No {obj.room_type} rooms defined for this package.")
            total_capacity = room_type_obj.capacity
            if obj.guests_count + booked_count > total_capacity:
                raise ValueError(f"Not enough seats available in {obj.room_type} rooms.")
        super().save_model(request, obj, form, change)

    def status_colored(self, obj):
        color = {
            'pending': 'orange',
            'confirmed': 'green',
            'cancelled': 'red'
        }.get(obj.status, 'black')
        return format_html('<span style="color: {};">{}</span>', color, obj.status)
    
    status_colored.short_description = 'Status'


@admin.register(BookingAddOn)
class BookingAddOnAdmin(admin.ModelAdmin):
    list_display = ('booking', 'merchandise', 'quantity')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('booking', 'amount', 'commission', 'transaction_id', 'status')
    list_filter = ('status',)


# -------------------------------
# SOS / Insurance / Chat / Reviews
# -------------------------------
@admin.register(SOSAlert)
class SOSAlertAdmin(admin.ModelAdmin):
    list_display = ('user', 'location', 'is_active', 'created_at')


@admin.register(InsuranceClaim)
class InsuranceClaimAdmin(admin.ModelAdmin):
    list_display = ('booking', 'status', 'created_at')
    list_filter = ('status',)


# @admin.register(ChatMessage)
# class ChatMessageAdmin(admin.ModelAdmin):
#     list_display = ('sender', 'receiver', 'booking', 'is_special_arrangement', 'created_at')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('reviewer', 'reviewed_user', 'travel_package', 'rating', 'created_at')
    list_filter = ('rating',)


# -------------------------------
# Promotions / Premium / Audit
# -------------------------------
@admin.register(PremiumListing)
class PremiumListingAdmin(admin.ModelAdmin):
    list_display = ('travel_package', 'start_date', 'end_date', 'active')
    list_filter = ('active',)


@admin.register(PromotionPlan)
class PromotionPlanAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "price", "duration_days","image"]
    search_fields = ["name"]
    list_filter = ["duration_days"]

@admin.register(PackagePromotion)
class PackagePromotionAdmin(admin.ModelAdmin):
    list_display = ["id", "package", "plan", "host", "is_active", "start_date", "end_date"]
    search_fields = ["package__title", "host__email", "plan__name"]
    list_filter = ["is_active", "plan"]
    readonly_fields = ["razorpay_order_id", "razorpay_payment_id", "razorpay_signature", "start_date", "end_date"]

# @admin.register(SearchSynonym)
# class SearchSynonymAdmin(admin.ModelAdmin):
#     list_display = ('keyword', 'synonym')
#     search_fields = ('keyword', 'synonym')

class SearchSynonymInline(admin.TabularInline):
    model = SearchSynonym
    extra = 1
    autocomplete_fields = ['keyword']

@admin.register(SearchKeyword)
class SearchKeywordAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)
    inlines = [SearchSynonymInline]  # Add synonyms inline
    filter_horizontal = ('travel_packages',)  # M2M field

