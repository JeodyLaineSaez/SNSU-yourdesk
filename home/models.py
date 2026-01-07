from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
import uuid


class BaseModel(models.Model):
    uid=models.UUIDField(default=uuid.uuid4,editable=False,primary_key=True)
    created_at=models.DateField(auto_now_add=True)
    updated_at=models.DateField(auto_now_add=True)

    class Meta:
        abstract = True


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    first_name = models.CharField(max_length=30, blank=True)
    last_name = models.CharField(max_length=30, blank=True)
    phone_number = models.CharField(max_length=11, blank=True)
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    status = models.CharField(
        max_length=20,
        choices=[
            ('online', 'Online'),
            ('offline', 'Offline'),
        ],
        default='offline'
    )
    role = models.CharField(
        max_length=20,
        choices=[
            ('staff', 'Staff'),
            ('housekeeper', 'Housekeeper'),
            ('guest', 'Guest'),
        ],
        default='guest'
    )

    def __str__(self):
        return f"{self.user.username} - {self.role}"

    class Meta:
        ordering = ['-created_at']


class Amenities(BaseModel):
    amenity_name=models.CharField(max_length=100)

    def __str__(self) -> str:
        return self.amenity_name

class Hotel(BaseModel):
    hotel_name=models.CharField(max_length=100)
    hotel_price=models.IntegerField()
    description=models.TextField()
    place=models.TextField()
    amenities=models.ManyToManyField(Amenities)
    room_count=models.IntegerField(default=10)

    def __str__(self) -> str:
        return self.hotel_name

class hotelimages(BaseModel):
    hotel=models.ForeignKey(Hotel,related_name="hotel_images",on_delete=models.CASCADE)
    images = models.ImageField(upload_to = "hotels")


class HotelBooking(BaseModel):
    hotel = models.ForeignKey(Hotel, related_name="hotel_booking", on_delete=models.CASCADE)
    user = models.ForeignKey(User, related_name="user_booking", on_delete=models.CASCADE)
    start_date = models.DateField()
    end_date = models.DateField()
    booking_type = models.CharField(
        max_length=100,
        choices=(('pre paid', 'Pre Paid'), ('post paid', 'Post Paid'))
    )
    total_price = models.IntegerField(null=True, blank=True)
    phone_number = models.CharField(max_length=15, null=True, blank=True)
    room_type = models.CharField(

        max_length=10,

        null=True, blank=True
    )
    adults_count = models.IntegerField(default=1)
    children_count = models.IntegerField(default=0)
    babies_count = models.IntegerField(default=0)
    email = models.EmailField(null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)

    # Status and cancellation fields
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('confirmed', 'Confirmed'),
            ('checked_in', 'Checked In'),
            ('in_house', 'In House'),
            ('checked_out', 'Checked Out'),
            ('completed', 'Completed'),
            ('cancelled', 'Cancelled'),
            ('no_show', 'No Show'),
            ('overstay', 'Overstay'),
        ],
        default='pending'
    )
    cancellation_reason = models.TextField(blank=True, null=True)
    cancellation_date = models.DateTimeField(null=True, blank=True)
    payment_status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('paid', 'Paid'),
            ('refunded', 'Refunded'),
        ],
        default='pending'
    )
    payment_method = models.CharField(
        max_length=20,
        choices=[
            ('cash', 'Cash'),
            ('gcash', 'GCash'),
            ('card', 'Card'),
            ('bank_transfer', 'Bank Transfer'),
        ],
        null=True,
        blank=True
    )
    amount_tendered = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    change_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    special_requests = models.TextField(blank=True, null=True)
    assigned_room = models.ForeignKey('RoomStatus', null=True, blank=True, on_delete=models.SET_NULL, related_name='bookings')
    def calculate_nights(self):
        """Calculate number of nights for the booking"""
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days
        return 0
    
    def is_cancellable(self):
        """Check if booking can be cancelled (not in the past and not already cancelled)"""
        from datetime import date
        return (self.status not in ['cancelled', 'completed', 'checked_in', 'checked_out'] and
                self.start_date >= date.today())

    def check_in(self):
        """Mark booking as checked in and update room status"""
        if self.status == 'confirmed':
            self.status = 'checked_in'
            if self.assigned_room:
                self.assigned_room.status = 'occupied'
                self.assigned_room.save()
            self.save()

    def check_out(self):
        """Mark booking as checked out and update room status"""
        if self.status == 'checked_in':
            self.status = 'checked_out'
            if self.assigned_room:
                self.assigned_room.status = 'dirty'
                self.assigned_room.save()

                # Auto-create housekeeping schedule if one doesn't exist for this room
                existing_schedule = HousekeepingSchedule.objects.filter(
                    room=self.assigned_room,
                    status__in=['pending', 'in_progress']
                ).exists()

                if not existing_schedule:
                    # Get available staff/housekeepers for random assignment
                    available_staff = User.objects.filter(
                        userprofile__role__in=['staff', 'housekeeper']
                    ).select_related('userprofile')

                    assigned_staff = None
                    if available_staff.exists():
                        # Randomly select a staff member
                        import random
                        assigned_staff = random.choice(list(available_staff))

                    # Create housekeeping schedule with random staff assignment
                    HousekeepingSchedule.objects.create(
                        hotel=self.assigned_room.hotel,
                        room=self.assigned_room,
                        assigned_to=assigned_staff,
                        description='Room cleaning required after checkout'
                    )

            self.save()

    def __str__(self):
        return f"Booking by {self.user.username} at {self.hotel.hotel_name} - {self.status.title()}"

class HotelReview(BaseModel):
    hotel = models.ForeignKey(Hotel, related_name="reviews", on_delete=models.CASCADE)
    user = models.ForeignKey(User, related_name="reviews", on_delete=models.CASCADE)
    rating = models.IntegerField(choices=[(i, str(i)) for i in range(1, 6)])  # 1-5 stars
    review_text = models.TextField(blank=True)

    class Meta:
        unique_together = ('hotel', 'user')  # One review per user per hotel

    def __str__(self):
        return f"Review by {self.user.username} for {self.hotel.hotel_name}"


class MaintenanceSchedule(BaseModel):
    room = models.ForeignKey('RoomStatus', on_delete=models.CASCADE, related_name='maintenance_schedules', null=True, blank=True)
    description = models.TextField()
    scheduled_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('in_progress', 'In Progress'),
            ('completed', 'Completed'),
        ],
        default='pending'
    )
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        if self.room:
            return f"Maintenance for Room {self.room.room_number} in {self.room.hotel.hotel_name} on {self.scheduled_date}"
        else:
            return f"Maintenance: {self.description} on {self.scheduled_date}"


class RoomStatus(BaseModel):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='room_statuses')
    room_number = models.CharField(max_length=10)
    status = models.CharField(
        max_length=20,
        choices=[
            ('vacant_dirty', 'Vacant Dirty'),
            ('make_up_room', 'Make up Room'),
            ('available', 'available'),
            ('occupied', 'occupied'),
            ('out_of_order', 'Out of order'),
        ],
        default='available'
    )

    def __str__(self):
        return f"Room {self.room_number} in {self.hotel.hotel_name} - {self.status}"

    @property
    def is_available_for_booking(self):
        return self.status in ['available', 'make_up_room']


class HousekeepingSchedule(BaseModel):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='housekeeping_schedules')
    room = models.ForeignKey(RoomStatus, on_delete=models.CASCADE, related_name='housekeeping_schedules')
    description = models.TextField(default='Room cleaning required')
    scheduled_date = models.DateField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ('pending', 'Pending'),
            ('in_progress', 'In Progress'),
            ('completed', 'Completed'),
        ],
        default='pending'
    )
    assigned_to = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"Housekeeping for Room {self.room.room_number} in {self.hotel.hotel_name}"

    class Meta:
        ordering = ['-scheduled_date']


class Inventory(BaseModel):
    room = models.ForeignKey('RoomStatus', on_delete=models.CASCADE, related_name='inventory', null=True, blank=True)
    item_name = models.CharField(max_length=100)
    category = models.CharField(
        max_length=50,
        choices=[
            ('room_services', 'Room Services'),
            ('food_supplies', 'Food Supplies'),
            ('toiletries', 'Toiletries'),
            ('frontdesk_items', 'Frontdesk Items'),
            ('housekeeping_supplies', 'Housekeeping Supplies'),
        ],
        default='room_services'
    )
    quantity = models.IntegerField(default=0)
    unit = models.CharField(
        max_length=20,
        choices=[
            ('pc/s', 'pc/s'),
            ('set/s', 'set/s'),
            ('box/s', 'box/s'),
            ('packs', 'packs'),
            ('bottle/s', 'bottle/s'),
            ('gallon/s', 'gallon/s'),
        ],
        default='pc/s'
    )
    status = models.CharField(
        max_length=20,
        choices=[
            ('available', 'Available'),
            ('in_use', 'In Use'),
            ('out_of_stock', 'Out of Stock'),
        ],
        default='available'
    )
    supplier = models.CharField(max_length=100, blank=True, null=True)
    min_stock_level = models.IntegerField(default=10)  # Alert when below this level
    placement = models.CharField(max_length=100, blank=True, null=True)
    expiry_date = models.DateField(null=True, blank=True)
    date_ordered = models.DateField(null=True, blank=True)
    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        room_info = f" (Room {self.room.room_number})" if self.room else ""
        return f"{self.item_name} - {self.quantity} {self.unit}{room_info}"

    @property
    def is_low_stock(self):
        return self.quantity <= self.min_stock_level

    @property
    def stock_status(self):
        if self.quantity == 0:
            return 'out_of_stock'
        elif self.quantity <= self.min_stock_level:
            return 'low_stock'
        else:
            return 'in_stock'


class RoomRate(BaseModel):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name='room_rates')
    room_type = models.CharField(max_length=20, choices=[('standard', 'Standard'), ('ac', 'AC')])
    rate = models.IntegerField()  # in rupees or whatever currency

    def __str__(self):
        return f"{self.hotel.hotel_name} - {self.room_type} - Rs {self.rate}"


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    try:
        instance.userprofile.save()
    except UserProfile.DoesNotExist:
        UserProfile.objects.create(user=instance)

