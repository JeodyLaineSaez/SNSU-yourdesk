from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.http import HttpResponse
import openpyxl
# Register your models here.
from .models import Hotel,Amenities,hotelimages,HotelBooking,HotelReview,UserProfile,MaintenanceSchedule,RoomStatus,Inventory,RoomRate
from openpyxl.utils import get_column_letter

class CustomUserAdmin(UserAdmin):
    list_display = ('id', 'username', 'email', 'first_name', 'last_name', 'phone_number', 'address', 'role', 'status', 'date_joined')
    list_filter = ('userprofile__role', 'userprofile__status', 'date_joined', 'is_staff', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'userprofile__phone_number')
    ordering = ('-date_joined',)

    def phone_number(self, obj):
        return obj.userprofile.phone_number if hasattr(obj, 'userprofile') else ''
    phone_number.short_description = 'Phone Number'

    def address(self, obj):
        return obj.userprofile.address if hasattr(obj, 'userprofile') else ''
    address.short_description = 'Address'

    def role(self, obj):
        return obj.userprofile.role if hasattr(obj, 'userprofile') else ''
    role.short_description = 'Role'

    def status(self, obj):
        return obj.userprofile.status if hasattr(obj, 'userprofile') else ''
    status.short_description = 'Status'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('userprofile')

    def get_inline_instances(self, request, obj=None):
        inlines = super().get_inline_instances(request, obj)
        # Add UserProfile inline for editing role
        if obj:
            inlines.append(UserProfileInline(self.model, self.admin_site))
        return inlines


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'User Profile'
    fields = ('first_name', 'last_name', 'phone_number', 'address', 'role', 'status')
    readonly_fields = ('first_name', 'last_name', 'phone_number', 'address', 'created_at')

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        # Only staff can see and edit roles
        if not request.user.is_staff:
            return qs.none()
        return qs

    def has_change_permission(self, request, obj=None):
        # Only staff can change roles
        return request.user.is_staff


class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user_id', 'user', 'first_name', 'last_name', 'phone_number', 'address', 'created_at', 'status', 'role')
    list_filter = ('role', 'status', 'created_at')
    search_fields = ('user__username', 'user__email', 'first_name', 'last_name', 'phone_number')
    ordering = ('-created_at',)
    readonly_fields = ('created_at',)

    def user_id(self, obj):
        return obj.user.id
    user_id.short_description = 'User ID'
    user_id.admin_order_field = 'user__id'

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        # Only allow staff to edit roles
        if request.user.is_staff:
            return qs
        return qs.none()

admin.site.register(Amenities)
admin.site.register(hotelimages)
# admin.site.register(HotelBooking)
admin.site.register(Hotel)
admin.site.register(MaintenanceSchedule)
admin.site.register(RoomStatus)
admin.site.register(Inventory)
admin.site.register(RoomRate)



def export_to_excel(modeladmin, request, queryset):
    """
    Export selected HotelBooking records to an Excel file.
    """
    # Create an Excel workbook and worksheet
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "Hotel Bookings"

    # Add headers (include total_price, phone_number, room_type)
    headers = ['UID', 'Hotel Name', 'User', 'Start Date', 'End Date', 'Booking Type', 'Total Price', 'Phone Number', 'Room Type']
    sheet.append(headers)

    # Add data rows (include total_price, phone_number, room_type)
    for booking in queryset:
        row = [
            str(booking.uid),  # Convert UUID to string
            getattr(booking.hotel, 'hotel_name', 'N/A'),  # Safely get hotel name
            getattr(booking.user, 'username', 'N/A'),  # Safely get username
            booking.start_date.strftime('%Y-%m-%d'),  # Format date as 'YYYY-MM-DD'
            booking.end_date.strftime('%Y-%m-%d'),  # Format date as 'YYYY-MM-DD'
            booking.booking_type,
            booking.total_price if booking.total_price else 'N/A',  # Show total price or N/A
            booking.phone_number if booking.phone_number else 'N/A',  # Show phone number or N/A
            booking.room_type if booking.room_type else 'N/A',  # Show room type or N/A
        ]
        sheet.append(row)

    # Auto-adjust column width
    for col_idx, column_cells in enumerate(sheet.columns, 1):  # col_idx is 1-based index
        max_length = 0
        column = get_column_letter(col_idx)  # Get the corresponding column letter
        for cell in column_cells:
            try:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
            except Exception:
                pass
        adjusted_width = max_length + 2
        sheet.column_dimensions[column].width = adjusted_width

    # Set up HTTP response
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = 'attachment; filename=hotel_bookings.xlsx'

    # Save workbook to response
    workbook.save(response)
    return response


class HotelBookingAdmin(admin.ModelAdmin):
    # Add the new fields to the list_display
    list_display = ('uid', 'hotel', 'user', 'start_date', 'end_date', 'booking_type', 'total_price', 'phone_number', 'room_type')  # Updated to show new fields
    actions = [export_to_excel]  # Add export action

admin.site.register(HotelBooking, HotelBookingAdmin)
admin.site.register(HotelReview)
admin.site.register(UserProfile, UserProfileAdmin)

# Unregister the default User admin and register the custom one
admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)