from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.decorators import api_view, permission_classes,action
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters
from django.db.models import Max, Subquery, OuterRef
import razorpay
from django.db.models import Q, Avg
from datetime import datetime
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db.models import Count
from .models import TravelPackage
from .serializers import TravelPackageSerializer, PlaceSerializer
import random
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from django.contrib.postgres.search import TrigramSimilarity

from rest_framework import viewsets, permissions, filters
from django.db.models import F, Q
from django.db.models import Max
from django.db.models import F, Case, When, Value, IntegerField, Q
from rest_framework import viewsets
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters
from rest_framework.permissions import AllowAny
from .models import AvailabilitySlot, RoomType
from .serializers import AvailabilitySlotSerializer
from django.contrib.auth import get_user_model
import razorpay  
from rest_framework_simplejwt.views import TokenObtainPairView
import json
from .models import *
from .serializers import *

# razorpay_client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
@api_view(['GET'])
def me(request):
    user = request.user
    serializer = UserSerializer(user)
    return Response(serializer.data)

class EmailTokenObtainPairView(TokenObtainPairView):
    serializer_class = EmailTokenObtainPairSerializer
# -------------------------------
# Users / Profiles
# -------------------------------
class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [AllowAny]
    filter_backends = [filters.SearchFilter, DjangoFilterBackend]
    search_fields = ['email']
    filterset_fields = ['role', 'is_staff']

class GuestProfileViewSet(viewsets.ModelViewSet):
    queryset = GuestProfile.objects.select_related('user').all()
    serializer_class = GuestProfileSerializer
    permission_classes = [IsAuthenticated]

class HostProfileViewSet(viewsets.ModelViewSet):
    queryset = HostProfile.objects.select_related('user').all()
    serializer_class = HostProfileSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, DjangoFilterBackend]
    search_fields = ['user__email', 'bio']
    filterset_fields = ['verified', 'is_premium']

class HostVerificationViewSet(viewsets.ModelViewSet):
    queryset = HostVerification.objects.select_related('host').all()
    serializer_class = HostVerificationSerializer
    permission_classes = [IsAuthenticated]


class HostSearchViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = HostSearchSerializer
    queryset = User.objects.filter(role="host")
    filter_backends = [filters.SearchFilter]
    search_fields = ['email', 'host_profile__bio']  # email or bio

    def list(self, request, *args, **kwargs):
        search_query = request.query_params.get("search", "").strip()
        queryset = self.get_queryset()

        if search_query:
            queryset = queryset.filter(
                Q(email__icontains=search_query) |
                Q(host_profile__bio__icontains=search_query)
            )

        queryset = queryset[:5]  # top 5 results
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)
# -------------------------------
# Travel Package / Rooms / Activities
# -------------------------------
class TravelPackageViewSet(viewsets.ModelViewSet):
    serializer_class = TravelPackageSerializer
    permission_classes = [IsAuthenticated]

    # def get_queryset(self):
    #     user = self.request.user
    #     if hasattr(user, 'host_profile'):
    #         return TravelPackage.objects.filter(host=user).prefetch_related(
    #             'images', 'room_types', 'availability_slots', 'activities', 'merchandise'
    #         )
    #     return TravelPackage.objects.filter(is_premium=False).prefetch_related(
    #         'images', 'room_types', 'availability_slots', 'activities', 'merchandise'
    #     )
    def get_queryset(self):
        user = self.request.user
        # if accessing "my packages" endpoint
        if self.action in ['my_packages']:  
            return TravelPackage.objects.filter(host=user).prefetch_related(
                'images', 'room_types', 'availability_slots', 'activities', 'merchandise'
            )
        # for general listings
        return TravelPackage.objects.all().prefetch_related(
            'images', 'room_types', 'availability_slots', 'activities', 'merchandise'
        )
    @action(detail=False, methods=['get'])
    def my_packages(self, request):
        queryset = self.get_queryset().filter(host=request.user)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


    # ✅ Add this to fix the issue
    def perform_create(self, serializer):
        serializer.save(host=self.request.user)
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=False)
        if serializer.errors:
            print("DEBUG: TravelPackage create errors:", serializer.errors)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)



class PackageImageViewSet(viewsets.ModelViewSet):
    queryset = PackageImage.objects.all()
    serializer_class = PackageImageSerializer
    permission_classes = [permissions.IsAuthenticated]
# -------------------------------
# RoomType ViewSet
# -------------------------------
class RoomTypeViewSet(viewsets.ModelViewSet):
    queryset = RoomType.objects.select_related("travel_package").all()
    serializer_class = RoomTypeSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["travel_package"]
    ordering_fields = ["room_type"]

    def get_queryset(self):
        qs = super().get_queryset()
        travel_package_id = self.request.query_params.get("travel_package")
        if travel_package_id:
            qs = qs.filter(travel_package_id=travel_package_id)
        return qs


# -------------------------------
# AvailabilitySlot ViewSet
# -------------------------------
class AvailabilitySlotViewSet(viewsets.ModelViewSet):
    serializer_class = AvailabilitySlotSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['travel_package']
    ordering_fields = ['start_date']

    def get_queryset(self):
        qs = AvailabilitySlot.objects.select_related('travel_package').prefetch_related('slot_rooms__room_type').all()
        travel_package_id = self.request.query_params.get("travel_package")
        if travel_package_id:
            qs = qs.filter(travel_package_id=travel_package_id)
        return qs


    def create(self, request, *args, **kwargs):
        # Make a mutable copy
        data = request.data.copy()
        
        # Pop rooms
        rooms_data = data.pop("rooms", [])

        # If rooms_data is a string (JSON), parse it
        if isinstance(rooms_data, str):
            rooms_data = json.loads(rooms_data)

        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        slot = serializer.save()

        # Create SlotRoom objects
        for room in rooms_data:
            room_type_id = room.get("room_type")
            quantity = room.get("quantity", 0)
            rt = RoomType.objects.get(id=room_type_id, travel_package=slot.travel_package)
            SlotRoom.objects.create(slot=slot, room_type=rt, quantity=quantity)

        return Response(self.get_serializer(slot).data, status=201)



    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()

        data = request.data.copy()
        rooms_data = data.pop("rooms", [])

        serializer = self.get_serializer(instance, data=data, partial=partial)
        serializer.is_valid(raise_exception=True)
        slot = serializer.save()

        # Update SlotRoom quantities
        for room in rooms_data:
            room_type_id = room.get("room_type")
            quantity = room.get("quantity", 0)
            slot_room, created = SlotRoom.objects.get_or_create(
                slot=slot,
                room_type_id=room_type_id,
                defaults={'quantity': quantity}  # set quantity during creation
            )
            if not created:
                slot_room.quantity = quantity
                slot_room.save()

        return Response(self.get_serializer(slot).data, status=status.HTTP_200_OK)



    def destroy(self, request, *args, **kwargs):
        """
        Delete slot and all associated SlotRoom objects.
        """
        instance = self.get_object()
        instance.slot_rooms.all().delete()
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)



class SpecialArrangementRequestViewSet(viewsets.ModelViewSet):
    queryset = SpecialArrangementRequest.objects.select_related('guest', 'slot__travel_package').all()
    serializer_class = SpecialArrangementRequestSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['approved', 'slot']
    search_fields = ['guest__email', 'slot__travel_package__title']

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        req = self.get_object()
        if req.approved:
            return Response({'detail': 'Already approved'}, status=status.HTTP_400_BAD_REQUEST)

        req.approved = True
        req.save()

        # Create Booking
        booking = Booking.objects.create(
            guest=req.guest,
            availability_slot=req.slot,
            room_type='family',  # Can decide dynamically
            guests_count=req.guests_count,
            special_arrangement=True
        )
        req.slot.booked_seats += req.guests_count
        req.slot.save()

        # Notify guest via Chat
        ChatMessage.objects.create(
            sender=req.slot.travel_package.host,
            receiver=req.guest,
            message=f"Your special arrangement request has been approved!",
            is_special_arrangement=True
        )
        return Response({'status': 'approved', 'booking_id': booking.id})


class ActivityViewSet(viewsets.ModelViewSet):
    queryset = Activity.objects.select_related('travel_package').all()
    serializer_class = ActivitySerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = ['name', 'description']
    filterset_fields = ['travel_package', 'group_required']
    parser_classes = [MultiPartParser, FormParser]

    def create(self, request, *args, **kwargs):
        """
        Create an activity with proper travel_package association.
        """
        data = request.data

        travel_package_id = data.get("travel_package")
        if not travel_package_id:
            return Response({"error": "travel_package is required"}, status=400)

        # Ensure the travel_package exists
        try:
            travel_package = TravelPackage.objects.get(id=travel_package_id)
        except TravelPackage.DoesNotExist:
            return Response({"error": "travel_package does not exist"}, status=404)

        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        activity = serializer.save(travel_package=travel_package)

        return Response(self.get_serializer(activity).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        """
        Update an activity including travel_package if provided.
        """
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        data = request.data.copy()

        travel_package_id = data.get("travel_package")
        if travel_package_id:
            try:
                travel_package = TravelPackage.objects.get(id=travel_package_id)
                data['travel_package'] = travel_package.id
            except TravelPackage.DoesNotExist:
                return Response({"error": "travel_package does not exist"}, status=404)

        serializer = self.get_serializer(instance, data=data, partial=partial)
        serializer.is_valid(raise_exception=True)
        activity = serializer.save()

        return Response(self.get_serializer(activity).data, status=status.HTTP_200_OK)

    def destroy(self, request, *args, **kwargs):
        """
        Delete an activity safely.
        """
        instance = self.get_object()
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

class PackageMerchandiseViewSet(viewsets.ModelViewSet):
    serializer_class = PackageMerchandiseSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = PackageMerchandise.objects.select_related('travel_package').all()
        travel_package_id = self.request.query_params.get('travel_package')
        if travel_package_id:
            queryset = queryset.filter(travel_package_id=travel_package_id)
        return queryset

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context.update({"request": self.request})
        return context
    

class TopPlacesView(APIView):
    def get(self, request):
        top_n = int(request.query_params.get("top", 4))
        max_packages_per_place = int(request.query_params.get("max_packages", 7))

        # Get top locations by package count
        locations = (
            TravelPackage.objects
            .values("location")
            .annotate(package_count=Count("id"))
            .order_by("-package_count")[:top_n]
        )

        result = []

        for loc in locations:
            packages = TravelPackage.objects.filter(location=loc["location"])
            # Promoted packages first
            packages_list = list(packages)
            promoted = [p for p in packages_list if p.is_premium]
            normal = [p for p in packages_list if not p.is_premium]

            # Shuffle for fair exposure
            random.shuffle(promoted)
            random.shuffle(normal)

            # Combine, limit per place
            combined = promoted + normal
            combined = combined[:max_packages_per_place]

            serialized = TravelPackageSerializer(combined, many=True).data
            result.append({
                "location": loc["location"],
                "packages": serialized
            })

        return Response(result)


# -------------------------------
# Bookings / Payments / Add-ons
# -----------------------------


class BookingViewSet(viewsets.ModelViewSet):
    queryset = Booking.objects.select_related('guest', 'availability_slot__travel_package').prefetch_related('addons').all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['status', 'room_type', 'special_arrangement']
    search_fields = ['guest__email', 'availability_slot__travel_package__title']

    def get_queryset(self):
        user = self.request.user
        queryset = super().get_queryset()

        # If host: only bookings for their packages
        if hasattr(user, 'host_profile'):
            queryset = queryset.filter(availability_slot__travel_package__host=user)
        
        # Filter by query params
        package_id = self.request.query_params.get("package_id")
        slot_id = self.request.query_params.get("slot_id")
        date = self.request.query_params.get("date")

        if package_id:
            queryset = queryset.filter(availability_slot__travel_package__id=package_id)
        if slot_id:
            queryset = queryset.filter(availability_slot_id=slot_id)
        if date:
            queryset = queryset.filter(availability_slot__date=date)

        return queryset



    def get_serializer_class(self):
        if self.action in ['create', 'update']:
            return BookingCreateSerializer
        return BookingSerializer

    # def perform_create(self, serializer):
    #     slot = serializer.validated_data['availability_slot']
    #     room_type = serializer.validated_data['room_type']
    #     guests_count = serializer.validated_data['guests_count']
    #     advance_percentage = serializer.validated_data.get('advance_percentage', 50)  # default 50%

    #     # Calculate total price and availability
    #     if room_type == 'family':
    #         total_price = slot.travel_package.price_per_family
    #         if guests_count > slot.family_rooms_available:
    #             raise serializers.ValidationError("Not enough family rooms available for this slot.")
    #         slot.family_rooms_available -= guests_count
    #     elif room_type == 'couple':
    #         total_price = slot.travel_package.price_per_person * 2
    #         if guests_count > slot.couple_rooms_available:
    #             raise serializers.ValidationError("Not enough couple rooms available for this slot.")
    #         slot.couple_rooms_available -= guests_count
    #     else:
    #         total_price = slot.travel_package.price_per_person * guests_count
    #         if guests_count > slot.shared_beds_available:
    #             raise serializers.ValidationError("Not enough shared beds available for this slot.")
    #         slot.shared_beds_available -= guests_count

    #     slot.save()

    #     # Calculate advance
    #     advance_amount = total_price * advance_percentage / 100

    #     # Create Razorpay order
    #     client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    #     order_data = {
    #         "amount": int(advance_amount * 100),  # in paise
    #         "currency": "INR",
    #         "receipt": f"booking_{self.request.user.id}_{slot.id}",
    #         "payment_capture": 1
    #     }
    #     razorpay_order = client.order.create(data=order_data)

    #     # Save booking
    #     booking = serializer.save(
    #         guest=self.request.user,
    #         total_price=total_price,
    #         advance_amount=advance_amount,
    #         razorpay_order_id=razorpay_order['id']
    #     )

    #     return Response({
    #         "booking_id": booking.id,
    #         "advance_amount": advance_amount,
    #         "razorpay_order": razorpay_order
    #     })
    def perform_create(self, serializer):
        slot = serializer.validated_data['availability_slot']
        room_type = serializer.validated_data['room_type']
        guests_count = serializer.validated_data['guests_count']
        advance_percentage = serializer.validated_data.get('advance_percentage', 50)  # default 50%

        # -----------------------
        # 1. Calculate total price & validate availability
        # -----------------------
        if room_type == 'family':
            total_price = slot.travel_package.price_per_family
            slot_room = slot.slot_rooms.filter(room_type__room_type='family').first()
            available_capacity = slot_room.quantity * slot_room.room_type.capacity
        elif room_type == 'couple':
            total_price = slot.travel_package.price_per_person * 2
            slot_room = slot.slot_rooms.filter(room_type__room_type='couple').first()
            available_capacity = slot_room.quantity * slot_room.room_type.capacity
        else:
            total_price = slot.travel_package.price_per_person * guests_count
            slot_room = slot.slot_rooms.filter(room_type__room_type='shared').first()
            available_capacity = slot_room.quantity * slot_room.room_type.capacity

        booked_count = sum(
            b.guests_count for b in slot.bookings.filter(room_type=room_type)
        )

        if guests_count > (available_capacity - booked_count):
            raise serializers.ValidationError(f"Not enough {room_type} rooms available.")

        # -----------------------
        # 2. Calculate advance & cap to Razorpay max
        # -----------------------
        advance_amount = total_price * advance_percentage / 100
        amount_paise = int(advance_amount * 100)
        
        # Razorpay maximum amount: 99,99,999 paise (~₹9.99 lakh)
        MAX_RAZORPAY_AMOUNT = 99_99_999
        if amount_paise > MAX_RAZORPAY_AMOUNT:
            # Adjust advance_amount to max allowed
            amount_paise = MAX_RAZORPAY_AMOUNT
            advance_amount = amount_paise / 100

        # -----------------------
        # 3. Create Razorpay order
        # -----------------------
        import razorpay
        from django.conf import settings

        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        order_data = {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": f"booking_{self.request.user.id}_{slot.id}",
            "payment_capture": 1
        }

        try:
            razorpay_order = client.order.create(data=order_data)
        except razorpay.errors.BadRequestError as e:
            raise serializers.ValidationError(f"Razorpay order creation failed: {str(e)}")

        # -----------------------
        # 4. Save booking and add-ons
        # -----------------------
        booking = serializer.save(
            guest=self.request.user,
            total_price=total_price,
            advance_amount=advance_amount,
            razorpay_order_id=razorpay_order['id']
        )

        addons = serializer.validated_data.get('addons', [])
        for addon_id in addons:
            BookingAddOn.objects.create(booking=booking, addon_id=addon_id)

        # -----------------------
        # 5. Debug info & response
        # -----------------------
        print("=== Booking Debug Info ===")
        print(f"Room type: {room_type}")
        print(f"Guests count: {guests_count}")
        print(f"Total price: {total_price}")
        print(f"Advance percentage: {advance_percentage}")
        print(f"Advance amount (capped if needed): {advance_amount}")
        print(f"Amount in paise: {amount_paise}")
        print(f"Slot available capacity: {available_capacity}")
        print(f"Already booked count: {booked_count}")
        print("==========================")

        return Response({
            "booking_id": booking.id,
            "total_price": total_price,
            "advance_amount": advance_amount,
            "razorpay_order": razorpay_order
        })


        @action(detail=True, methods=['post'])
        def approve_special_arrangement(self, request, pk=None):
            booking = self.get_object()
            booking.status = 'confirmed'
            booking.special_arrangement = False
            booking.save()
            return Response({'status': 'special arrangement approved'})

    @action(detail=False, methods=['get'])
    def me(self, request):
        user = request.user

        # Only show bookings made by this user as guest
        bookings = Booking.objects.filter(guest=user) \
            .select_related('guest', 'availability_slot__travel_package') \
            .prefetch_related('addons')

        serializer = BookingSerializer(bookings, many=True, context={"request": request})
        return Response(serializer.data)

    @action(detail=True, methods=['post'])
    def cancel_request(self, request, pk=None):
        booking = self.get_object()
        if booking.status not in ["confirmed", "pending"]:
            return Response({"detail": "Cannot cancel this booking."}, status=status.HTTP_400_BAD_REQUEST)

        reason = request.data.get("reason", "")
        refund_account = request.data.get("refund_account", "")

        booking.status = "cancellation_requested"
        booking.cancel_reason = reason
        booking.refund_account = refund_account
        booking.save()
        return Response({"detail": "Cancellation request submitted."})

    @action(detail=False, methods=["get"], url_path="cancelled")
    def cancelled(self, request):
        """Return all cancelled bookings for the host"""
        bookings = Booking.objects.filter(
            availability_slot__travel_package__host=request.user,
            status="cancelled"
        ).select_related('guest', 'availability_slot', 'availability_slot__travel_package', 'payment')
        serializer = self.get_serializer(bookings, many=True)
        return Response(serializer.data)


class BookingAddOnViewSet(viewsets.ModelViewSet):
    queryset = BookingAddOn.objects.select_related('booking', 'merchandise').all()
    serializer_class = BookingAddOnSerializer
    permission_classes = [IsAuthenticated]

class PaymentViewSet(viewsets.ModelViewSet):
    queryset = Payment.objects.select_related('booking').all()
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['status']

# -------------------------------
# SOS / Insurance / Chat / Reviews
# -------------------------------
class SOSAlertViewSet(viewsets.ModelViewSet):
    queryset = SOSAlert.objects.select_related('user').all()
    serializer_class = SOSAlertSerializer
    permission_classes = [IsAuthenticated]

class InsuranceClaimViewSet(viewsets.ModelViewSet):
    queryset = InsuranceClaim.objects.select_related('booking').all()
    serializer_class = InsuranceClaimSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['status']

class ChatThreadViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ChatThreadSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return ChatThread.objects.filter(Q(user1=user) | Q(user2=user)).order_by("-created_at")

    @action(detail=True, methods=["get"])
    def messages(self, request, pk=None):
        thread = self.get_object()
        messages = thread.messages.all()
        serializer = ChatMessageSerializer(messages, many=True)
        return Response(serializer.data)
    

    @action(detail=False, methods=["get"])
    def threads(self, request):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def send(self, request, pk=None):
        thread = self.get_object()
        sender = request.user
        receiver = thread.user1 if thread.user2 == sender else thread.user2

        chat_msg = ChatMessage.objects.create(
            thread=thread,
            sender=sender,
            receiver=receiver,
            message=request.data.get("message", ""),
            image=request.FILES.get("image"),
            video=request.FILES.get("video"),
        )
        return Response(ChatMessageSerializer(chat_msg).data, status=201)



class ChatUtilityViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=["post"])
    def start_or_get_thread(self, request):
        """Start or get existing thread between logged-in user and another user."""
        user = request.user
        receiver_id = request.data.get("receiver_id")
        if not receiver_id:
            return Response({"error": "receiver_id required"}, status=400)

        try:
            receiver = User.objects.get(id=receiver_id)
        except User.DoesNotExist:
            return Response({"error": "Receiver not found"}, status=404)

        # Use the model's helper method
        thread = ChatThread.get_or_create_thread(user, receiver)

        serializer = ChatThreadSerializer(thread, context={"request": request})
        return Response(serializer.data)

class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['rating']

    def get_queryset(self):
        """
        List reviews for a specific package or all by the user
        """
        travel_package_id = self.request.query_params.get("travel_package")
        if travel_package_id:
            return Review.objects.filter(travel_package_id=travel_package_id).select_related(
                'reviewer', 'reviewed_user', 'travel_package'
            ).order_by('-created_at')
        # Default: reviews by logged-in user
        return Review.objects.filter(reviewer=self.request.user).select_related(
            'reviewer', 'reviewed_user', 'travel_package'
        ).order_by('-created_at')

    def perform_create(self, serializer):
        travel_package = serializer.validated_data.get('travel_package')
        reviewer = self.request.user

        if not travel_package:
            raise serializers.ValidationError("Travel package is required.")

        # Check max 3 reviews per package
        count = Review.objects.filter(reviewer=reviewer, travel_package=travel_package).count()
        if count >= 3:
            raise serializers.ValidationError("You can only submit up to 3 reviews for this package.")

        rating = serializer.validated_data.get('rating')
        comment = serializer.validated_data.get('comment')

        if not comment.strip():
            raise serializers.ValidationError("Comment cannot be empty.")
        if not (1 <= rating <= 5):
            raise serializers.ValidationError("Rating must be between 1 and 5.")

        # Save review
        serializer.save(
            reviewer=reviewer,
            reviewed_user=travel_package.host if travel_package.host else None
        )

    def destroy(self, request, *args, **kwargs):
        review = self.get_object()
        if review.reviewer != request.user:
            return Response({"detail": "Cannot delete others' reviews."}, status=status.HTTP_403_FORBIDDEN)

        package = review.travel_package
        review.delete()

        # Use atomic update for deleted_review_count
        if package:
            TravelPackage.objects.filter(id=package.id).update(deleted_review_count=F('deleted_review_count') + 1)
            package.refresh_from_db()

        return Response(
            {"message": "Review deleted", "deleted_count": package.deleted_review_count if package else 0},
            status=status.HTTP_200_OK
        )

    @action(detail=True, methods=["get"], permission_classes=[IsAuthenticated])
    def can_review(self, request, pk=None):
        """
        Check if user can review this travel package
        """
        user = request.user
        try:
            travel_package = TravelPackage.objects.get(pk=pk)
        except TravelPackage.DoesNotExist:
            return Response({"detail": "Travel package not found."}, status=status.HTTP_404_NOT_FOUND)

        review_count = Review.objects.filter(reviewer=user, travel_package=travel_package).count()
        can_review = review_count < 3
        remaining = max(0, 3 - review_count)

        return Response({
            "can_review": can_review,
            "remaining_reviews": remaining
        }, status=status.HTTP_200_OK)
    
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def can_review_package(request, package_id):
    """
    Check if the logged-in user can review the package:
    Only if booked and status is confirmed or completed
    """
    has_booking = Booking.objects.filter(
        guest=request.user,
        availability_slot__travel_package_id=package_id,
        status__in=["confirmed", "completed"]
    ).exists()

    return Response({"can_review": has_booking})

from django.db.models import Q
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils.dateparse import parse_date
from .models import TravelPackage, SearchKeyword
from .serializers import TravelPackageSerializer


class GlobalSearchViewSet(viewsets.ViewSet):

    @action(detail=False, methods=["get"])
    def search(self, request):
        query = request.query_params.get("q", "").strip()
        min_price = request.query_params.get("min_price")
        max_price = request.query_params.get("max_price")
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        is_premium = request.query_params.get("is_premium")
        sort_by = request.query_params.get("sort_by")

        # Default empty querysets
        packages = TravelPackage.objects.none()
        activities = Activity.objects.none()
        hosts = User.objects.none()

        # -----------------------
        # 🔍 1. Base query logic
        # -----------------------
        if query:
            # Exact keyword
            keyword = SearchKeyword.objects.filter(name__iexact=query).first()
            if keyword:
                packages = TravelPackage.objects.filter(search_keyword=keyword)
            else:
                # Synonym match
                keyword = SearchKeyword.objects.filter(synonyms__synonym__iexact=query).first()
                if keyword:
                    packages = TravelPackage.objects.filter(search_keyword=keyword)
                else:
                    # -----------------------
                    # Fallback: fuzzy / partial match
                    # -----------------------
                    try:
                        # PostgreSQL TrigramSimilarity (if using Postgres)
                        packages = TravelPackage.objects.annotate(
                            similarity=TrigramSimilarity('title', query)
                        ).filter(similarity__gt=0.3).order_by('-similarity')
                    except:
                        # Fallback for non-Postgres: loose icontains
                        query_words = query.split()
                        q_objects = Q()
                        for word in query_words:
                            q_objects |= Q(title__icontains=word)
                            q_objects |= Q(location__icontains=word)
                        packages = TravelPackage.objects.filter(q_objects)

            # Activity title/location match
            activities = Activity.objects.filter(
                Q(name__icontains=query) | Q(description__icontains=query)
            )

            # Host search (username or host profile address/location)
            hosts = User.objects.filter(
                role="host",
                host_profile__address__icontains=query
            )

        # -----------------------
        # 🎯 2. Filters
        # -----------------------
        filters = Q()

        if min_price:
            try:
                filters &= Q(price_per_person__gte=float(min_price))
            except ValueError:
                pass

        if max_price:
            try:
                filters &= Q(price_per_person__lte=float(max_price))
            except ValueError:
                pass

        if start_date:
            try:
                start_date_obj = parse_date(start_date)
                filters &= Q(available_to__gte=start_date_obj)
            except:
                pass

        if end_date:
            try:
                end_date_obj = parse_date(end_date)
                filters &= Q(available_from__lte=end_date_obj)
            except:
                pass

        if is_premium:
            if is_premium.lower() == "true":
                filters &= Q(is_premium=True)
            elif is_premium.lower() == "false":
                filters &= Q(is_premium=False)

        if filters:
            packages = packages.filter(filters)

        # -----------------------
        # 🧮 3. Sorting
        # -----------------------
        if sort_by == "price_asc":
            packages = packages.order_by("price_per_person")
        elif sort_by == "price_desc":
            packages = packages.order_by("-price_per_person")
        elif sort_by == "newest":
            packages = packages.order_by("-created_at")

        # -----------------------
        # 🎁 4. Serialize results
        # -----------------------
        packages_serializer = TravelPackageSerializer(packages.distinct(), many=True)
        activities_serializer = ActivitySerializer(activities.distinct(), many=True)
        hosts_serializer = HostProfileSerializer(
            [user.host_profile for user in hosts if hasattr(user, "host_profile")],
            many=True
        )

        # -----------------------
        # ✅ 5. Unified Response
        # -----------------------
        return Response({
            "packages": packages_serializer.data,
            "activities": activities_serializer.data,
            "hosts": hosts_serializer.data
        })



class PremiumListingViewSet(viewsets.ModelViewSet):
    queryset = PremiumListing.objects.select_related('travel_package').all()
    serializer_class = PremiumListingSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['active']


# views.p

class PackagePromotionViewSet(viewsets.ModelViewSet):
    queryset = PackagePromotion.objects.all()
    serializer_class = PackagePromotionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """
        If `for_dashboard=true` in query params, return only promotions of the logged-in host.
        Otherwise, return all active promotions for search/public pages.
        """
        if self.request.query_params.get("for_dashboard") == "true":
            return PackagePromotion.objects.filter(host=self.request.user)
        
        # Otherwise return only active promotions
        return PackagePromotion.objects.filter(is_active=True, end_date__gt=timezone.now())

    @action(detail=False, methods=["post"])
    def create_order(self, request):
        package_id = request.data.get("package_id")
        plan_id = request.data.get("plan_id")

        try:
            package = TravelPackage.objects.get(id=package_id, host=request.user)
        except TravelPackage.DoesNotExist:
            return Response({"error": "Package not found or not owned by you"}, status=404)

        try:
            plan = PromotionPlan.objects.get(id=plan_id)
        except PromotionPlan.DoesNotExist:
            return Response({"error": "Plan not found"}, status=404)

        # Razorpay client
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))


        order_data = {
            "amount": int(plan.price * 100),  # convert to paise
            "currency": "INR",
            "payment_capture": 1
        }
        order = client.order.create(order_data)

        # Save promotion with is_active=False
        promo = PackagePromotion.objects.create(
            package=package,
            plan=plan,
            host=request.user,
            is_active=False,
            razorpay_order_id=order["id"]
        )

        return Response({
            "order_id": order["id"],
            "amount": plan.price,
            "currency": "INR",
            "plan": plan.name,
            "promotion_id": promo.id
        })
    @action(detail=False, methods=["get"])
    def plans(self, request):
        plans = PromotionPlan.objects.all()
        serializer = PromotionPlanSerializer(plans, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["post"])
    def verify_payment(self, request):
        payment_id = request.data.get("razorpay_payment_id")
        order_id = request.data.get("razorpay_order_id")
        signature = request.data.get("razorpay_signature")

        # ✅ Correct key usage here
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))

        # Validate Razorpay signature
        try:
            client.utility.verify_payment_signature({
                "razorpay_order_id": order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature
            })
        except razorpay.errors.SignatureVerificationError:
            return Response({"error": "Payment verification failed"}, status=400)

        # Find promotion
        try:
            promo = PackagePromotion.objects.get(razorpay_order_id=order_id)
        except PackagePromotion.DoesNotExist:
            return Response({"error": "Promotion not found"}, status=404)

        # ✅ Activate promotion and set duration
        promo.razorpay_payment_id = payment_id
        promo.razorpay_signature = signature
        promo.is_active = True
        promo.end_date = timezone.now() + timezone.timedelta(days=promo.plan.duration_days)
        promo.save()

        return Response({"success": True, "message": "Promotion activated successfully!"})


class HostDashboardViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def get_host(self, request):
        """
        Ensure the user has a HostProfile and return the User instance.
        """
        if hasattr(request.user, "host_profile"):
            return request.user  # return the User
        return None

    @action(detail=False, methods=['get'])
    def overview(self, request):
        """
        Returns high-level stats for the host's dashboard + per-package stats
        """
        host = self.get_host(request)
        if not host:
            return Response({'detail': 'Not a host'}, status=status.HTTP_400_BAD_REQUEST)

        packages = TravelPackage.objects.filter(host=host)
        bookings = Booking.objects.filter(availability_slot__travel_package__in=packages)
        payments = Payment.objects.filter(booking__in=bookings)
        reviews = Review.objects.filter(travel_package__in=packages)


        # Overall stats
        data = {
            "total_packages": packages.count(),
            "total_bookings": bookings.count(),
            "total_earnings": float(payments.aggregate(models.Sum('amount'))['amount__sum'] or 0),
            "average_rating": float(reviews.aggregate(models.Avg('rating'))['rating__avg'] or 0),
        }

        # Per-package stats
        package_stats = []
        for pkg in packages:
            pkg_bookings = bookings.filter(availability_slot__travel_package=pkg)
            pkg_payments = payments.filter(booking__availability_slot__travel_package=pkg)
            pkg_reviews = reviews.filter(travel_package=pkg)

            package_stats.append({
                "id": pkg.id,
                "title": pkg.title,
                "location": pkg.location,
                "price_per_person": pkg.price_per_person,
                "total_bookings": pkg_bookings.count(),
                "total_earnings": float(pkg_payments.aggregate(models.Sum('amount'))['amount__sum'] or 0),
                "average_rating": float(pkg_reviews.aggregate(models.Avg('rating'))['rating__avg'] or 0),
            })

        data["packages"] = package_stats
        return Response(data)

    @action(detail=False, methods=['get'])
    def packages(self, request):
        """
        List all packages of the host with basic booking stats
        """
        host = self.get_host(request)
        if not host:
            return Response({'detail': 'Not a host'}, status=status.HTTP_400_BAD_REQUEST)

        packages = TravelPackage.objects.filter(host=host)
        serializer = TravelPackageSerializer(packages, many=True, context={'request': request})
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def bookings(self, request):
        """
        List all bookings across all host packages
        """
        host = self.get_host(request)
        if not host:
            return Response({'detail': 'Not a host'}, status=status.HTTP_400_BAD_REQUEST)

        bookings = Booking.objects.filter(availability_slot__travel_package__host=host)
        serializer = BookingSerializer(bookings, many=True, context={'request': request})
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def earnings(self, request):
        """
        Returns monthly earnings grouped by month
        """
        host = self.get_host(request)
        if not host:
            return Response({'detail': 'Not a host'}, status=status.HTTP_400_BAD_REQUEST)

        payments = Payment.objects.filter(booking__availability_slot__travel_package__host=host)
        earnings_by_month = (
            payments
            .annotate(month=models.functions.TruncMonth('created_at'))
            .values('month')
            .annotate(total=models.Sum('amount'))
            .order_by('month')
        )
        return Response(earnings_by_month)

    @action(detail=False, methods=['get'])
    def reviews(self, request):
        """
        Reviews related to host's packages
        """
        host = self.get_host(request)
        if not host:
            return Response({'detail': 'Not a host'}, status=status.HTTP_400_BAD_REQUEST)

        reviews = Review.objects.filter(travel_package__host=host)
        serializer = ReviewSerializer(reviews, many=True, context={'request': request})
        return Response(serializer.data)


class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by("-created_at")

    def perform_create(self, serializer):
        # Assign notification to current user (mostly for system messages)
        serializer.save(user=self.request.user)

    @action(detail=False, methods=["post"], url_path="mark-read")
    def mark_read(self, request):
        ids = request.data.get("ids", [])
        Notification.objects.filter(user=request.user, id__in=ids).update(is_read=True)
        return Response({"status": "success", "message": "Notifications marked as read"})

    @action(detail=False, methods=["post"], url_path="mark-all-read")
    def mark_all_read(self, request):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return Response({"status": "success", "message": "All notifications marked as read"})

class RefundViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request):
        """
        Return all bookings of the logged-in user.
        """
        user = request.user
        bookings = Booking.objects.filter(guest=user, status__in=["confirmed", "completed"])
        serializer = BookingSerializer(bookings, many=True)
        return Response(serializer.data)


    @action(detail=False, methods=["get"], url_path="cancelled")
    def cancelled(self, request):
        """
        Return all bookings for the current host that are either cancelled or requested for cancellation
        """
        host = request.user

        cancelled_bookings = Booking.objects.filter(
            availability_slot__travel_package__host=host,
            status__in=["cancelled", "cancellation_requested"]
        ).select_related(
            'guest',
            'availability_slot',
            'availability_slot__travel_package',
            'payment'
        )

        serializer = BookingSerializer(cancelled_bookings, many=True, context={"request": request})
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="approve_cancellation")
    def approve_cancellation(self, request, pk=None):
        """
        Approve a cancellation request (changes status from cancellation_requested → cancelled)
        """
        try:
            booking = Booking.objects.get(pk=pk, availability_slot__travel_package__host=request.user)
        except Booking.DoesNotExist:
            return Response({"detail": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)

        if booking.status != "cancellation_requested":
            return Response({"detail": "No pending cancellation to approve."}, status=status.HTTP_400_BAD_REQUEST)

        booking.status = "cancelled"
        booking.save()
        return Response({"detail": "Cancellation approved. You can now process refund."})

    @action(detail=True, methods=["post"], url_path="process_refund")
    def process_refund(self, request, pk=None):
        """
        Process refund for a fully cancelled booking
        """
        try:
            booking = Booking.objects.get(pk=pk, availability_slot__travel_package__host=request.user)
        except Booking.DoesNotExist:
            return Response({"detail": "Booking not found."}, status=status.HTTP_404_NOT_FOUND)

        if booking.status != "cancelled":
            return Response({"detail": "Cannot refund a non-cancelled booking."}, status=status.HTTP_400_BAD_REQUEST)

        booking.refund_processed = True
        booking.save()
        return Response({"detail": "Refund processed successfully."})
    

class WishlistViewSet(viewsets.ModelViewSet):
    serializer_class = WishlistSerializer
    permission_classes = [permissions.IsAuthenticated]
    

    def get_queryset(self):
        return Wishlist.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=['post'])
    def toggle(self, request, pk=None):
        """
        Toggle wishlist for a given travel package id (pk).
        """
        user = request.user
        package_id = pk

        wishlist_item = Wishlist.objects.filter(user=user, travel_package_id=package_id).first()
        if wishlist_item:
            wishlist_item.delete()
            return Response({"wishlist": list(user.wishlist.values_list("travel_package_id", flat=True))})
        else:
            Wishlist.objects.create(user=user, travel_package_id=package_id)
            return Response({"wishlist": list(user.wishlist.values_list("travel_package_id", flat=True))})
