from rest_framework import serializers
from django.db import transaction
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from .models import *
from django.shortcuts import get_object_or_404
from rest_framework import serializers
# users/serializers.py
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework import serializers
from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model

User = get_user_model()

class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = User.EMAIL_FIELD  # usually "email"

    def validate(self, attrs):
        email = attrs.get("email")
        password = attrs.get("password")

        user = authenticate(username=email, password=password)
        if not user:
            raise serializers.ValidationError("Invalid email or password")

        data = super().validate(attrs)
        return data

class MyTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        # Add custom claims if needed
        token['email'] = user.email
        token['role'] = user.role
        return token

    def validate(self, attrs):
        # Override to accept 'email' instead of 'username'
        attrs['username'] = attrs.get('email')  # map email to username field
        return super().validate(attrs)
# -------------------------------
# User / Profiles
# -------------------------------
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'email', 'role', 'phone_number', 'gender', 'emergency_contact', 'date_joined']

class GuestProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = GuestProfile
        fields = ['id', 'user', 'preferences', 'verified_email', 'verified_phone']

class HostProfileSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)  # ensures host.user is available

    class Meta:
        model = HostProfile
        fields = ['id', 'user', 'bio', 'address', 'profile_image', 'verified', 'rating', 'total_reviews', 'is_premium']

# -------------------------------
# Host Verification
# -------------------------------
class HostVerificationSerializer(serializers.ModelSerializer):
    host = HostProfileSerializer(read_only=True)

    class Meta:
        model = HostVerification
        fields = '__all__'

class HostSearchSerializer(serializers.ModelSerializer):
    username = serializers.SerializerMethodField()
    display_name = serializers.SerializerMethodField()
    profile_image = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'username', 'profile_image', 'display_name']

    def get_username(self, obj):
        # use host bio or first name as a pseudo-username
        if hasattr(obj, 'host_profile') and obj.host_profile.bio:
            return obj.host_profile.bio[:50]  # first 50 chars
        return obj.email.split('@')[0]  # fallback: email prefix

    def get_display_name(self, obj):
        # friendly name for UI display
        if hasattr(obj, 'host_profile') and obj.host_profile.bio:
            return obj.host_profile.bio.split(' ')[0]  # first word of bio
        return obj.email.split('@')[0]

    def get_profile_image(self, obj):
        if hasattr(obj, 'host_profile') and obj.host_profile.profile_image:
            return obj.host_profile.profile_image.url
        return None
# -------------------------------
# Travel Package / Rooms / Activities
# -------------------------------
class PackageImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PackageImage
        fields = ['id', 'image', 'caption', 'travel_package']
        extra_kwargs = {
            'travel_package': {'required': True}
        }

class RoomTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomType
        fields = ['id', 'travel_package', 'room_type', 'capacity', 'price']


# -------------------------------
# SlotRoom Serializer (per slot)
# -------------------------------
class SlotRoomSerializer(serializers.ModelSerializer):
    room_type_name = serializers.CharField(source='room_type.room_type', read_only=True)
    room_capacity = serializers.IntegerField(source='room_type.capacity', read_only=True)
    room_price = serializers.DecimalField(source='room_type.price', max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = SlotRoom
        fields = ['id', 'room_type', 'room_type_name', 'room_capacity', 'room_price', 'quantity']


# -------------------------------
# AvailabilitySlot Serializer
# -------------------------------

class ActivitySerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField(read_only=True)  # for returning full URL

    class Meta:
        model = Activity
        fields = [
            'id', 'name', 'description', 'min_participants', 'max_participants',
            'additional_cost', 'schedule_time', 'group_required', 'image', 'image_url',
            'highlights', 'duration', 'difficulty', 'travel_package'
        ]

    def get_image_url(self, obj):
        request = self.context.get('request')
        if obj.image and request:
            return request.build_absolute_uri(obj.image.url)
        elif obj.image:
            return obj.image.url
        return None

    def create(self, validated_data):
        request = self.context['request']
        travel_package_id = request.data.get('travel_package')
        travel_package = get_object_or_404(TravelPackage, pk=travel_package_id)
        validated_data['travel_package'] = travel_package
        return super().create(validated_data)


class SpecialArrangementRequestSerializer(serializers.ModelSerializer):
    guest = UserSerializer(read_only=True)

    class Meta:
        model = SpecialArrangementRequest
        fields = ['id', 'slot', 'guest', 'guests_count', 'note', 'approved', 'created_at', 'updated_at']
        read_only_fields = ['approved', 'guest', 'created_at', 'updated_at']

    def create(self, validated_data):
        user = self.context['request'].user
        request_obj = SpecialArrangementRequest.objects.create(
            guest=user,
            **validated_data
        )
        # Send chat message to host
        ChatMessage.objects.create(
            sender=user,
            receiver=request_obj.slot.travel_package.host,
            message=f"Special arrangement requested for {request_obj.guests_count} guests. Note: {request_obj.note}",
            is_special_arrangement=True
        )
        return request_obj

class MerchandiseImageSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(use_url=True)

    class Meta:
        model = MerchandiseImage
        fields = ['id', 'image', 'caption']


class PackageMerchandiseSerializer(serializers.ModelSerializer):
    images = MerchandiseImageSerializer(many=True, read_only=True)

    class Meta:
        model = PackageMerchandise
        fields = ['id', 'travel_package', 'name', 'description', 'price', 'images']

    def create(self, validated_data):
        request = self.context.get('request')
        merchandise = PackageMerchandise.objects.create(**validated_data)

        # Handle uploaded images
        if request and request.FILES.getlist('images'):
            for img in request.FILES.getlist('images'):
                MerchandiseImage.objects.create(merchandise=merchandise, image=img)

        return merchandise

    def update(self, instance, validated_data):
        new_images = self.context['request'].FILES.getlist('images')

        # Only replace images if new ones provided
        if new_images:
            instance.images.all().delete()
            for img in new_images:
                MerchandiseImage.objects.create(merchandise=instance, image=img)

        return super().update(instance, validated_data)


# -------------------------------
# Bookings / Payments / Add-ons
# -------------------------------
class BookingAddOnSerializer(serializers.ModelSerializer):
    merchandise = PackageMerchandiseSerializer(read_only=True)
    class Meta:
        model = BookingAddOn
        fields = ['id', 'merchandise', 'quantity']

class BookingCreateSerializer(serializers.ModelSerializer):
    total_price = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    advance_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    razorpay_order_id = serializers.CharField(read_only=True)
    # Accept addons as a list of integers (ids)
    addons = serializers.ListField(
        child=serializers.IntegerField(), required=False, write_only=True
    )

    class Meta:
        model = Booking
        fields = ['availability_slot', 'room_type', 'special_arrangement', 'addons','guests_count',            "total_price",
            "advance_amount",
            "razorpay_order_id",]

    def create(self, validated_data):
        request = self.context['request']
        validated_data['guest'] = request.user

        # Pop addons safely
        addons = validated_data.pop('addons', [])

        with transaction.atomic():
            booking = Booking.objects.create(**validated_data)
            for addon_id in addons:
                BookingAddOn.objects.create(
                    booking=booking, 
                    addon_id=addon_id  # assuming `addon` is FK to PackageMerchandise
                )

        return booking

# class BookingCreateSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Booking
#         fields = ['availability_slot', 'room_type', 'special_arrangement', 'addons']

#     def create(self, validated_data):
#         request = self.context['request']
#         validated_data['guest'] = request.user

#         # Handle add-ons separately
#         addons = validated_data.pop('addons', [])

#         with transaction.atomic():
#             booking = Booking.objects.create(**validated_data)
#             for addon in addons:
#                 BookingAddOn.objects.create(booking=booking, addon=addon)

#         return booking

class UserMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "display_name", "email", "role"]


class ChatMessageSerializer(serializers.ModelSerializer):
    sender = UserMiniSerializer(read_only=True)
    receiver = UserMiniSerializer(read_only=True)

    class Meta:
        model = ChatMessage
        fields = ["id", "sender", "receiver", "message", "image", "video", "created_at"]


class ChatThreadSerializer(serializers.ModelSerializer):
    user1 = UserMiniSerializer(read_only=True)
    user2 = UserMiniSerializer(read_only=True)
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = ChatThread
        fields = ["id", "user1", "user2", "created_at", "last_message"]

    def get_last_message(self, obj):
        last_msg = obj.messages.order_by("-created_at").first()
        if last_msg:
            return ChatMessageSerializer(last_msg).data
        return None


class TravelPackageMiniSerializer(serializers.ModelSerializer):
    host = UserMiniSerializer(read_only=True)
    class Meta:
        model = TravelPackage
        fields = ["id", "title", "host"]

class TravelPackageWithImageSerializer(serializers.ModelSerializer):
    main_image = serializers.SerializerMethodField()

    class Meta:
        model = TravelPackage
        fields = ['id', 'title', 'main_image']

    def get_main_image(self, obj):
        request = self.context.get('request')
        first_image = obj.images.first()
        if first_image and first_image.image:
            if request:
                return request.build_absolute_uri(first_image.image.url)
            return first_image.image.url
        return None

class AvailabilitySlotSerializer(serializers.ModelSerializer):
    travel_package_title = serializers.CharField(source='travel_package.title', read_only=True)
    slot_rooms = SlotRoomSerializer(many=True, read_only=True)  # Include room types for this slot
    booked_seats = serializers.SerializerMethodField()
    available_seats = serializers.SerializerMethodField()
    travel_package_obj = TravelPackageWithImageSerializer(source="travel_package", read_only=True)

    class Meta:
        model = AvailabilitySlot
        fields = [
            'id', 'travel_package', 'travel_package_title', 'start_date', 'end_date',
            'total_seats', 'booked_seats', 'available_seats', 'slot_rooms','travel_package_obj'
        ]

    # -------------------------------
    # Compute total booked seats for this slot
    # -------------------------------
    def get_booked_seats(self, obj):
        return obj.bookings.aggregate(total=models.Sum('guests_count'))['total'] or 0

    # -------------------------------
    # Compute available seats dynamically
    # -------------------------------
    def get_available_seats(self, obj):
        return obj.total_seats - self.get_booked_seats(obj)

    # -------------------------------
    # Validation
    # -------------------------------
    def validate(self, data):
        start = data.get("start_date")
        end = data.get("end_date")
        travel_package = data.get("travel_package")

        if start and end and start > end:
            raise serializers.ValidationError("Start date must be before end date.")

        # Check overlapping slots for the same package
        if travel_package and start and end:
            overlapping = AvailabilitySlot.objects.filter(
                travel_package=travel_package,
                start_date__lte=end,
                end_date__gte=start
            )
            if self.instance:
                overlapping = overlapping.exclude(pk=self.instance.pk)
            if overlapping.exists():
                raise serializers.ValidationError("This date range overlaps with existing slots.")

        # Validate capacity
        if travel_package and 'total_seats' in data:
            room_types = travel_package.room_types.all()
            max_capacity = sum(rt.capacity for rt in room_types)
            if max_capacity and data['total_seats'] > max_capacity:
                raise serializers.ValidationError(
                    f"Total seats cannot exceed total capacity ({max_capacity})."
                )

        return data




class SearchSynonymSerializer(serializers.ModelSerializer):
    class Meta:
        model = SearchSynonym
        fields = ["synonym"]

class SearchKeywordSerializer(serializers.ModelSerializer):
    synonyms = SearchSynonymSerializer(many=True, read_only=True)

    class Meta:
        model = SearchKeyword
        fields = ["id", "name", "synonyms"]


class TravelPackageSerializer(serializers.ModelSerializer):
    images = PackageImageSerializer(many=True, read_only=True)
    room_types = RoomTypeSerializer(many=True, read_only=True)
    availability_slots = AvailabilitySlotSerializer(many=True, read_only=True)
    activities = ActivitySerializer(many=True, read_only=True)
    merchandise = PackageMerchandiseSerializer(many=True, read_only=True)
    host = serializers.SerializerMethodField()
    search_keyword = SearchKeywordSerializer(read_only=True)

    class Meta:
        model = TravelPackage
        fields = [
            'id','title','description','location','price_per_person','price_per_family','family_rooms','couple_rooms',
            'shared_beds','is_premium','available_from', 'available_to','created_at',
            'updated_at',
            'images',
            'room_types',
            'availability_slots',
            'activities',
            'merchandise',
            'host',
            'deleted_review_count', "search_keyword"
        ]

    def get_host(self, obj):
        try:
            host_profile = obj.host.host_profile  # Get the HostProfile for this user
            return HostProfileSerializer(host_profile, context=self.context).data
        except HostProfile.DoesNotExist:
            return None

    # -------------------------------
    # WRITE / UPDATE SUPPORT
    # -------------------------------
    def update(self, instance, validated_data):
        print("DEBUG: Validated data received for update:", validated_data)  # 🔍 Debugging line

        # Basic fields
        for field in ['title', 'description', 'location', 'price_per_person', 'price_per_family',
                      'family_rooms', 'couple_rooms', 'shared_beds', 'is_premium', 'available_from', 'available_to']:
            if field in validated_data:
                value = validated_data[field]
                print(f"DEBUG: Updating field {field} = {value}")
                setattr(instance, field, value)

        # Save instance
        instance.save()
        print("DEBUG: Instance updated successfully.")
        return instance

    # Optional: validate numeric fields
    def validate_price_per_person(self, value):
        try:
            return float(value)
        except ValueError:
            raise serializers.ValidationError("Price per person must be a number.")

    def validate_price_per_family(self, value):
        try:
            return float(value)
        except ValueError:
            raise serializers.ValidationError("Price per family must be a number.")

    def validate_family_rooms(self, value):
        try:
            return int(value)
        except ValueError:
            raise serializers.ValidationError("Family rooms must be an integer.")

    def validate_couple_rooms(self, value):
        try:
            return int(value)
        except ValueError:
            raise serializers.ValidationError("Couple rooms must be an integer.")

    def validate_shared_beds(self, value):
        try:
            return int(value)
        except ValueError:
            raise serializers.ValidationError("Shared beds must be an integer.")
# serializers.py

class PlaceSerializer(serializers.Serializer):
    location = serializers.CharField()
    packages = TravelPackageSerializer(many=True)

class BookingSerializer(serializers.ModelSerializer):
    guest = UserSerializer(read_only=True)
    availability_slot = AvailabilitySlotSerializer(read_only=True)
    addons = BookingAddOnSerializer(many=True, read_only=True)
    payment = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            'id', 'guest', 'availability_slot', 'room_type', 'guests_count', 'status',
            'special_arrangement', 'female_only', 'family_only', 'addons', 'created_at',
            'updated_at', 'cancel_reason', 'refund_account', 'payment'
        ]

    def get_payment(self, obj):
        if hasattr(obj, 'payment') and obj.payment:
            return {
                'id': obj.payment.id,
                'amount': obj.payment.amount,
                'status': obj.payment.status
            }
        return None

class BookingMiniSerializer(serializers.ModelSerializer):
    travel_package = TravelPackageMiniSerializer(read_only=True)

    class Meta:
        model = Booking
        fields = ["id", "travel_package"]

class PaymentSerializer(serializers.ModelSerializer):
    booking = BookingMiniSerializer(read_only=True)

    class Meta:
        model = Payment
        fields = '__all__'


# -------------------------------
# SOS / Insurance / Chat / Reviews
# -------------------------------
class SOSAlertSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    class Meta:
        model = SOSAlert
        fields = ['id', 'user', 'location', 'is_active', 'created_at', 'resolved_at']

class InsuranceClaimSerializer(serializers.ModelSerializer):
    booking = BookingSerializer(read_only=True)
    class Meta:
        model = InsuranceClaim
        fields = ['id', 'booking', 'description', 'status', 'created_at']

class SimpleUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'email',]


class ReviewSerializer(serializers.ModelSerializer):
    reviewer = SimpleUserSerializer(read_only=True)
    reviewed_user = SimpleUserSerializer(read_only=True)
    travel_package = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Review
        fields = '__all__'
        read_only_fields = ['reviewer', 'travel_package']

# -------------------------------
# Premium / Promotion / Audit
# -------------------------------
class PremiumListingSerializer(serializers.ModelSerializer):
    travel_package = TravelPackageSerializer(read_only=True)
    class Meta:
        model = PremiumListing
        fields = ['id', 'travel_package', 'start_date', 'end_date', 'active']

class PromotionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = PromotionPlan
        fields = ["id", "name", "price", "duration_days", "features", "image"]



class PackagePromotionSerializer(serializers.ModelSerializer):
    package = TravelPackageSerializer(read_only=True)
    plan = PromotionPlanSerializer(read_only=True)
    class Meta:
        model = PackagePromotion
        fields = [
            "id", "package", "plan", "host", "start_date", "end_date",
            "is_active", "razorpay_order_id", "razorpay_payment_id"
        ]
        read_only_fields = ["host", "start_date", "end_date", "is_active", "razorpay_payment_id", "razorpay_signature"]


class NotificationSerializer(serializers.ModelSerializer):
    user = serializers.ReadOnlyField(source='user.email')

    class Meta:
        model = Notification
        fields = ['id', 'user', 'message', 'is_read', 'created_at']


class WishlistSerializer(serializers.ModelSerializer):
    travel_package = TravelPackageSerializer(read_only=True)  # nested full package

    class Meta:
        model = Wishlist
        fields = ["id", "travel_package", "created_at"]