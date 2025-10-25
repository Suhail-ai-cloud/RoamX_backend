from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import MinValueValidator, MaxValueValidator
import uuid
from django.db import models
from django.conf import settings
from datetime import timedelta
from django.utils import timezone

# -------------------------------
# Custom User Manager
# -------------------------------
class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email must be provided")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, password, **extra_fields)

# -------------------------------
# Custom User Model
# -------------------------------
class User(AbstractUser):
    username = None
    email = models.EmailField(unique=True)
    ROLE_CHOICES = (("guest", "Guest"), ("host", "Host"))
    display_name = models.CharField(max_length=150, blank=True, null=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="guest")
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    gender = models.CharField(max_length=10, choices=(("male","Male"),("female","Female"),("other","Other")), blank=True, null=True)
    emergency_contact = models.CharField(max_length=20, blank=True, null=True)
    date_joined = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return f"{self.email} ({self.role})"

# -------------------------------
# Guest Profile
# -------------------------------
class GuestProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="guest_profile")
    preferences = models.JSONField(default=dict, blank=True)  # e.g., food, gender, activities
    verified_phone = models.BooleanField(default=False)
    verified_email = models.BooleanField(default=True)

    def __str__(self):
        return f"Guest Profile: {self.user.email}"

# -------------------------------
# Host Profile
# -------------------------------
class HostProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="host_profile")
    bio = models.TextField(blank=True, null=True)
    address = models.CharField(max_length=500, blank=True, null=True)
    profile_image = models.ImageField(upload_to="hosts/profile/", blank=True, null=True)
    verified = models.BooleanField(default=False)
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.0)
    total_reviews = models.PositiveIntegerField(default=0)
    is_premium = models.BooleanField(default=False)

    def __str__(self):
        return f"Host Profile: {self.user.email}"

# -------------------------------
# Host Verification
# -------------------------------
class HostVerification(models.Model):
    host = models.OneToOneField(HostProfile, on_delete=models.CASCADE, related_name="verification")
    id_proof = models.FileField(upload_to="verification/id_proofs/", null=True, blank=True)
    police_check = models.BooleanField(default=False)
    video_call_verified = models.BooleanField(default=False)
    training_completed = models.BooleanField(default=False)
    approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Verification: {self.host.email}"

# -------------------------------
# Travel Package
# -------------------------------




# models.py
class SearchKeyword(models.Model):
    name = models.CharField(max_length=255, unique=True)
    travel_packages = models.ManyToManyField('TravelPackage', related_name='search_keywords')

    def __str__(self):
        return self.name

class SearchSynonym(models.Model):
    keyword = models.ForeignKey(SearchKeyword, on_delete=models.CASCADE, related_name='synonyms')
    synonym = models.CharField(max_length=255)

    def __str__(self):
        return f"{self.synonym} → {self.keyword.name}"


class TravelPackage(models.Model):
    host = models.ForeignKey(User, on_delete=models.CASCADE, related_name="packages")
    title = models.CharField(max_length=255)
    description = models.TextField()
    location = models.CharField(max_length=255)
    price_per_person = models.DecimalField(max_digits=10, decimal_places=2)
    price_per_family = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    family_rooms = models.PositiveIntegerField(default=0)
    couple_rooms = models.PositiveIntegerField(default=0)
    shared_beds = models.PositiveIntegerField(default=0)
    is_premium = models.BooleanField(default=False)
    available_from = models.DateField()
    available_to = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    deleted_review_count = models.PositiveIntegerField(default=0)


    search_keyword = models.ForeignKey(
        SearchKeyword,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="packages"
    )

    def __str__(self):
        return f"{self.title} by {self.host.email}"

    def __str__(self):
        return f"{self.title} by {self.host.email}"

# -------------------------------
# Package Images / Gallery
# -------------------------------
class PackageImage(models.Model):
    travel_package = models.ForeignKey(TravelPackage, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="packages/gallery/")
    caption = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return f"Image for {self.travel_package.title}"

# -------------------------------
# Room Type (Optional detailed)
# -------------------------------
class RoomType(models.Model):
    travel_package = models.ForeignKey(TravelPackage, on_delete=models.CASCADE, related_name="room_types")
    ROOM_CHOICES = (("family","Family"),("couple","Couple"),("shared","Shared"))
    room_type = models.CharField(max_length=10, choices=ROOM_CHOICES)
    capacity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)

    def __str__(self):
        return f"{self.room_type} ({self.travel_package.title})"

# -------------------------------
# Availability Slots
# -------------------------------


class AvailabilitySlot(models.Model):
    travel_package = models.ForeignKey(TravelPackage, on_delete=models.CASCADE, related_name="availability_slots")
    start_date = models.DateField()
    end_date = models.DateField()
    total_seats = models.PositiveIntegerField(default=0)
    booked_family_rooms = models.PositiveIntegerField(default=0)
    booked_couple_rooms = models.PositiveIntegerField(default=0)
    booked_shared_beds = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ("travel_package", "start_date", "end_date")

    def __str__(self):
        return f"{self.travel_package.title} ({self.start_date} → {self.end_date})"

    # ✅ Methods for admin
    def available_family_rooms(self):
        return self.travel_package.family_rooms - self.booked_family_rooms
    available_family_rooms.short_description = "Available Family Rooms"

    def available_couple_rooms(self):
        return self.travel_package.couple_rooms - self.booked_couple_rooms
    available_couple_rooms.short_description = "Available Couple Rooms"

    def available_shared_beds(self):
        return self.travel_package.shared_beds - self.booked_shared_beds
    available_shared_beds.short_description = "Available Shared Beds"


class SlotRoom(models.Model):
    slot = models.ForeignKey(AvailabilitySlot, on_delete=models.CASCADE, related_name="slot_rooms")
    room_type = models.ForeignKey(RoomType, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()  # number of rooms of this type for this slot

    class Meta:
        unique_together = ("slot", "room_type")


# -------------------------------
# Activities
# -------------------------------
class Activity(models.Model):
    travel_package = models.ForeignKey(
        TravelPackage, on_delete=models.CASCADE, related_name="activities"
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)

    # New fields for real-world feel
    image = models.ImageField(
        upload_to="activities/", blank=True, null=True,
        help_text="Optional image representing the activity"
    )
    duration = models.CharField(max_length=100, blank=True, null=True, help_text="e.g., '2 hours', 'Half day', 'Full day'")
    difficulty = models.CharField(
        max_length=50,
        choices=[("easy", "Easy"), ("moderate", "Moderate"), ("hard", "Hard")],
        blank=True, null=True,
        help_text="Optional difficulty level"
    )
    highlights = models.CharField(
        max_length=255, blank=True, null=True,
        help_text="Short highlight (e.g., 'Sunset view included')"
    )

    min_participants = models.PositiveIntegerField(default=1)
    max_participants = models.PositiveIntegerField(default=20)
    additional_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    schedule_time = models.TimeField(null=True, blank=True)
    group_required = models.BooleanField(default=False)  # e.g., trekking requires min participants

    def __str__(self):
        return f"{self.name} ({self.travel_package.title})"


# -------------------------------
# Merchandise / Add-ons
# -------------------------------
class PackageMerchandise(models.Model):
    travel_package = models.ForeignKey(
        TravelPackage, on_delete=models.CASCADE, related_name="merchandise"
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.name} ({self.travel_package.title})"


# New model for multiple images per merchandise
class MerchandiseImage(models.Model):
    merchandise = models.ForeignKey(
        PackageMerchandise, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(upload_to="merchandise/gallery/")
    caption = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return f"Image for {self.merchandise.name}"


# -------------------------------
# Bookings
# -------------------------------
class Booking(models.Model):
    ROOM_CHOICES = (("family","Family Room"),("couple","Couple Room"),("shared","Shared Bed"))
    STATUS_CHOICES = (("pending","Pending"),("confirmed","Confirmed"),("rejected","Rejected"),("cancelled","Cancelled"))

    guest = models.ForeignKey(User, on_delete=models.CASCADE, related_name="bookings")
    availability_slot = models.ForeignKey(AvailabilitySlot, on_delete=models.CASCADE, related_name="bookings")
    room_type = models.CharField(max_length=10, choices=ROOM_CHOICES)
    guests_count = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=50, choices=STATUS_CHOICES, default="pending")
    special_arrangement = models.BooleanField(default=False)
    female_only = models.BooleanField(default=False)
    family_only = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    cancel_reason = models.TextField(null=True, blank=True)
    refund_account = models.CharField(max_length=255, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    advance_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    razorpay_order_id = models.CharField(max_length=255, null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.pk:  # only for new bookings
            # Fetch SlotRoom for this room_type in this slot
            slot_room = self.availability_slot.slot_rooms.filter(room_type__room_type=self.room_type).first()
            if not slot_room:
                raise ValueError(f"No rooms of type {self.room_type} available for this slot.")

            # Calculate available seats in this room_type
            available_capacity = slot_room.quantity * slot_room.room_type.capacity
            booked_count = sum(
                b.guests_count for b in self.availability_slot.bookings.filter(room_type=self.room_type)
            )

            if self.guests_count > (available_capacity - booked_count):
                raise ValueError(f"Not enough seats available in {self.room_type} rooms for this slot.")

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.guest.email} - {self.availability_slot.travel_package.title} ({self.availability_slot.start_date})"



# -------------------------------
# Booking Add-ons
# -------------------------------
class BookingAddOn(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="addons")
    merchandise = models.ForeignKey(PackageMerchandise, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.merchandise.name} x{self.quantity} for {self.booking.id}"


class SpecialArrangementRequest(models.Model):
    guest = models.ForeignKey(User, on_delete=models.CASCADE, related_name="special_requests")
    slot = models.ForeignKey(AvailabilitySlot, on_delete=models.CASCADE, related_name="special_requests")
    guests_count = models.PositiveIntegerField(default=1)
    note = models.TextField(blank=True, null=True)
    approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Special Arrangement by {self.guest.email} ({self.guests_count} guests)"

# -------------------------------
# Payments
# -------------------------------
class Payment(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="payment")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    commission = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    transaction_id = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    STATUS_CHOICES = (("pending","Pending"),("completed","Completed"),("failed","Failed"))
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Payment {self.transaction_id} ({self.status})"

# -------------------------------
# SOS / Emergency Alerts
# -------------------------------
class SOSAlert(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sos_alerts")
    location = models.CharField(max_length=255, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"SOS {self.user.email} ({self.is_active})"

# -------------------------------
# Insurance Claims
# -------------------------------
class InsuranceClaim(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="insurance_claims")
    description = models.TextField()
    STATUS_CHOICES = (("pending","Pending"),("approved","Approved"),("rejected","Rejected"))
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Insurance Claim {self.booking.id} ({self.status})"

# -------------------------------
# Chat
# -------------------------------
# -------------------------------
# Chat System (Thread + Messages)
# -------------------------------

class ChatThread(models.Model):
    user1 = models.ForeignKey(User, on_delete=models.CASCADE, related_name="thread_user1")
    user2 = models.ForeignKey(User, on_delete=models.CASCADE, related_name="thread_user2")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user1", "user2")

    def __str__(self):
        return f"Thread between {self.user1.email} and {self.user2.email}"

    @staticmethod
    def get_or_create_thread(user_a, user_b):
        """Ensure user1 < user2 for consistent ordering."""
        user1, user2 = sorted([user_a, user_b], key=lambda u: u.id)
        thread, _ = ChatThread.objects.get_or_create(user1=user1, user2=user2)
        return thread


class ChatMessage(models.Model):
    thread = models.ForeignKey(
        "ChatThread",
        on_delete=models.CASCADE,
        related_name="messages",
        null=True,
        blank=True,  # 👈 important so old messages without threads are valid
    )
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_messages")
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_messages")
    message = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to="chat_images/", blank=True, null=True)
    video = models.FileField(upload_to="chat_videos/", blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Message from {self.sender.email} to {self.receiver.email}"

# -------------------------------
# Reviews
# -------------------------------
class Review(models.Model):
    reviewer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_given")
    reviewed_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_received")
    travel_package = models.ForeignKey(TravelPackage, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review {self.rating}/5 for {self.reviewed_user.email}"

# -------------------------------
# Premium Listings
# -------------------------------
class PremiumListing(models.Model):
    travel_package = models.ForeignKey(TravelPackage, on_delete=models.CASCADE, related_name="premium_listings")
    start_date = models.DateField()
    end_date = models.DateField()
    active = models.BooleanField(default=True)

    def __str__(self):
        return f"Premium {self.travel_package.title} ({self.active})"

# -------------------------------
# Promotions / Discounts
# -------------------------------


class PromotionPlan(models.Model):
    name = models.CharField(max_length=50)  # Basic, Standard, Premium
    price = models.DecimalField(max_digits=10, decimal_places=2)
    duration_days = models.IntegerField()
    features = models.TextField(blank=True)
    image = models.ImageField(upload_to="promotion_plans/", blank=True, null=True)

    def __str__(self):
        return f"{self.name} ({self.price})"


class PackagePromotion(models.Model):
    package = models.ForeignKey("TravelPackage", on_delete=models.CASCADE, related_name="promotions")
    plan = models.ForeignKey(PromotionPlan, on_delete=models.CASCADE)
    host = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField(blank=True, null=True)
    is_active = models.BooleanField(default=False)

    # Razorpay payment info
    razorpay_order_id = models.CharField(max_length=255, blank=True, null=True)
    razorpay_payment_id = models.CharField(max_length=255, blank=True, null=True)
    razorpay_signature = models.CharField(max_length=255, blank=True, null=True)

    def save(self, *args, **kwargs):
        # Auto-set end_date if activated
        if self.is_active and not self.end_date:
            self.end_date = timezone.now() + timedelta(days=self.plan.duration_days)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.package.title} - {self.plan.name} ({'Active' if self.is_active else 'Pending'})"



class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ("booking", "Booking"),
        ("payment", "Payment"),
        ("chat", "Chat"),
        ("review", "Review"),
        ("sos", "SOS"),
        ("insurance", "Insurance"),
        ("promotion", "Promotion"),
        ("system", "System"),
    )

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=50, choices=NOTIFICATION_TYPES)
    message = models.TextField()
    related_object_id = models.CharField(max_length=255, null=True, blank=True)  # booking id, chat id, etc.
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} - {self.type} - {'read' if self.is_read else 'unread'}"
    
# -------------------------------
# Wishlist
# -------------------------------
class Wishlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="wishlist")
    travel_package = models.ForeignKey(TravelPackage, on_delete=models.CASCADE, related_name="wishlisted_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "travel_package")
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.email} → {self.travel_package.title}"


