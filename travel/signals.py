from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.core.exceptions import ValidationError
from decimal import Decimal
from django.contrib.auth import get_user_model
from .models import (
    Booking, AvailabilitySlot, SlotRoom, HostVerification, Payment,
    Notification, ChatMessage, Review, SOSAlert, InsuranceClaim,PackagePromotion
)

User = get_user_model()

# -------------------------------
# Host Verification
# -------------------------------
@receiver(post_save, sender=User)
def create_host_verification(sender, instance, created, **kwargs):
    if created and getattr(instance, "role", None) == "host":
        HostVerification.objects.create(host=instance)
        Notification.objects.create(
            user=instance,
            type="system",
            message="Your host verification has been created."
        )

# -------------------------------
# Booking capacity update
# -------------------------------
@receiver(pre_save, sender=Booking)
def update_availability_slots(sender, instance, **kwargs):
    if not instance.pk:  # only for new bookings
        slot = instance.availability_slot

        # Find the SlotRoom for this booking's room_type
        slot_room = slot.slot_rooms.filter(room_type__room_type=instance.room_type).first()
        if not slot_room:
            raise ValidationError(f"No rooms of type {instance.room_type} defined for this slot.")

        # Calculate total capacity for this room_type
        total_capacity = slot_room.quantity * slot_room.room_type.capacity

        # Count already booked guests for this room_type in the slot
        booked_count = sum(
            b.guests_count for b in slot.bookings.filter(room_type=instance.room_type)
        )

        if booked_count + instance.guests_count > total_capacity:
            raise ValidationError(f"Not enough {instance.room_type} rooms/beds available for this slot.")

        # Update AvailabilitySlot booked counters
        if instance.room_type == "family":
            slot.booked_family_rooms += instance.guests_count
        elif instance.room_type == "couple":
            slot.booked_couple_rooms += instance.guests_count
        elif instance.room_type == "shared":
            slot.booked_shared_beds += instance.guests_count
        slot.save()

# -------------------------------
# Booking notifications
# -------------------------------
@receiver(post_save, sender=Booking)
def send_booking_notifications(sender, instance, created, **kwargs):
    package = instance.availability_slot.travel_package
    if created:
        # Notify host
        Notification.objects.create(
            user=package.host,
            type="booking",
            message=f"New booking request from {instance.guest.email} for {package.title}",
            related_object_id=str(instance.id)
        )
        # Notify guest
        Notification.objects.create(
            user=instance.guest,
            type="booking",
            message=f"Your booking request for {package.title} has been received.",
            related_object_id=str(instance.id)
        )
        # Special arrangement
        if instance.special_arrangement:
            Notification.objects.create(
                user=package.host,
                type="special_arrangement",
                message=f"Special arrangement request: {instance.guests_count} guests for {package.title}",
                related_object_id=str(instance.id)
            )
            Notification.objects.create(
                user=instance.guest,
                type="special_arrangement",
                message="Your special arrangement request has been sent to the host.",
                related_object_id=str(instance.id)
            )
    else:
        # Status update
        Notification.objects.create(
            user=instance.guest,
            type="booking",
            message=f"Booking status updated: {instance.status} for {package.title}",
            related_object_id=str(instance.id)
        )
        if instance.status == "cancelled":
            Notification.objects.create(
                user=package.host,
                type="booking",
                message=f"The booking from {instance.guest.email} for {package.title} was cancelled.",
                related_object_id=str(instance.id)
            )

# -------------------------------
# Payment commission
# -------------------------------
@receiver(pre_save, sender=Payment)
def calculate_commission(sender, instance, **kwargs):
    if instance.amount and instance.commission == 0:
        instance.commission = (Decimal('0.10') * instance.amount)

# -------------------------------
# Payment notifications
# -------------------------------
@receiver(post_save, sender=Payment)
def payment_notifications(sender, instance, created, **kwargs):
    if created:
        package = instance.booking.availability_slot.travel_package
        # Notify guest
        Notification.objects.create(
            user=instance.booking.guest,
            type="payment",
            message=f"Payment of ₹{instance.amount} received for {package.title}",
            related_object_id=str(instance.id)
        )
        # Notify host
        Notification.objects.create(
            user=package.host,
            type="payment",
            message=f"You received payment of ₹{instance.amount} for package {package.title}",
            related_object_id=str(instance.id)
        )

# -------------------------------
# Chat Notifications
# -------------------------------
@receiver(post_save, sender=ChatMessage)
def chat_notifications(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            user=instance.receiver,
            type="chat",
            message=f"New message from {instance.sender.email}",
            related_object_id=str(instance.id)
        )

# -------------------------------
# Review Notifications
# -------------------------------
@receiver(post_save, sender=Review)
def review_notifications(sender, instance, created, **kwargs):
    if created:
        package = instance.travel_package
        Notification.objects.create(
            user=package.host,
            type="review",
            message=f"New review for {package.title}: {instance.rating}⭐",
            related_object_id=str(instance.id)
        )

# -------------------------------
# SOS Notifications
# -------------------------------
@receiver(post_save, sender=SOSAlert)
def sos_notifications(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            user=instance.user,
            type="sos",
            message=f"SOS alert triggered at {instance.location}",
            related_object_id=str(instance.id)
        )

# -------------------------------
# Insurance Claim Notifications
# -------------------------------
@receiver(post_save, sender=InsuranceClaim)
def insurance_notifications(sender, instance, created, **kwargs):
    if created:
        Notification.objects.create(
            user=instance.booking.guest,
            type="insurance",
            message=f"Insurance claim submitted for booking {instance.booking.id}",
            related_object_id=str(instance.id)
        )
@receiver(post_save, sender=PackagePromotion)
def activate_package_premium(sender, instance, created, **kwargs):
    """
    Whenever a promotion is activated → mark TravelPackage as premium
    """
    if instance.is_active:
        package = instance.package
        if not package.is_premium:
            package.is_premium = True
            package.save()