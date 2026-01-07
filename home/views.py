from django.shortcuts import render,redirect
from django.urls import reverse
from django.contrib import messages
from django.http import HttpResponseRedirect, JsonResponse
from django.http import JsonResponse
from django.contrib.auth.forms import UserCreationForm,AuthenticationForm
from django.contrib.auth import login,logout
from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q, Case, When, Value, IntegerField
from django.core.paginator import Paginator
from .models import (Amenities,Hotel,HotelBooking,HotelReview,UserProfile,MaintenanceSchedule,RoomStatus,Inventory,RoomRate,HousekeepingSchedule,hotelimages)
from .forms import CustomUserCreationForm
from django.shortcuts import render, get_object_or_404
from django.core.mail import send_mail
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from datetime import datetime, timedelta
from django.views.decorators.csrf import csrf_exempt


def check_booking(start_date, end_date, uid, room_count):
    """
    Check if there are available rooms for the given date range.
    This function properly checks room availability considering both room status
    and actual room assignments to avoid double-booking.
    """
    from datetime import date

    try:
        hotel = Hotel.objects.get(uid=uid)
    except Hotel.DoesNotExist:
        return False

    # Convert string dates to date objects if needed
    if isinstance(start_date, str):
        from datetime import datetime
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    if isinstance(end_date, str):
        from datetime import datetime
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()

    # Get all rooms for this hotel
    total_rooms = RoomStatus.objects.filter(hotel=hotel).count()

    if total_rooms == 0:
        # No rooms defined for this hotel
        return False

    # Count rooms that are actually occupied during the date range
    occupied_rooms = HotelBooking.objects.filter(
        hotel=hotel,
        start_date__lt=end_date,  # Booking starts before our end date
        end_date__gt=start_date,  # Booking ends after our start date
        status__in=['confirmed', 'checked_in', 'pending']  # Include pending as well
    ).values('assigned_room').distinct().count()

    # Subtract rooms that are not available for other reasons
    unavailable_rooms = RoomStatus.objects.filter(
        hotel=hotel,
        status__in=['out_of_order', 'vacant_dirty']  # Rooms that can't be booked
    ).count()

    # Calculate available rooms
    available_rooms = total_rooms - occupied_rooms - unavailable_rooms

    # Debug logging
    print(f"DEBUG: Total rooms: {total_rooms}")
    print(f"DEBUG: Occupied rooms: {occupied_rooms}")
    print(f"DEBUG: Unavailable rooms: {unavailable_rooms}")
    print(f"DEBUG: Available rooms: {available_rooms}")

    return available_rooms > 0


def check_room_type_conflict(hotel, room_type, start_date, end_date, exclude_booking_uid=None):
    """
    Check if there's a conflicting booking for the same room type on overlapping dates.
    Since each room type has only one room, prevent double booking of room types.
    """
    from datetime import date

    # Convert string dates to date objects if needed
    if isinstance(start_date, str):
        from datetime import datetime
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
    if isinstance(end_date, str):
        from datetime import datetime
        end_date = datetime.strptime(end_date, '%Y-%m-%d').date()

    # Query for conflicting bookings
    query = HotelBooking.objects.filter(
        hotel=hotel,
        room_type=room_type,
        start_date__lt=end_date,  # Booking starts before our end date
        end_date__gt=start_date,  # Booking ends after our start date
        status__in=['confirmed', 'checked_in', 'pending']  # Active bookings
    )

    # Exclude the current booking if modifying
    if exclude_booking_uid:
        query = query.exclude(uid=exclude_booking_uid)

    conflict_exists = query.exists()

    # Debug logging
    print(f"DEBUG: Checking room type conflict for {hotel.hotel_name}, type: {room_type}, dates: {start_date} to {end_date}")
    print(f"DEBUG: Conflict exists: {conflict_exists}")

    return conflict_exists

@login_required
def index(request):
    if not has_role_access(request.user, ['staff', 'housekeeper', 'guest']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('login')

    amenities_objs = Amenities.objects.all()
    hotel_objs = Hotel.objects.all()

    search=request.GET.get('search')
    amenities=request.GET.getlist('amenities')

    if search:
        hotel_objs=hotel_objs.filter(
            Q(hotel_name__icontains=search)|
            Q(description__icontains=search))
    if len(amenities):
        hotel_objs=hotel_objs.filter(amenities__amenity_name__in = amenities).distinct()

    # Add available room counts for each hotel
    hotels_with_counts = []
    for hotel in hotel_objs:
        available_count = RoomStatus.objects.filter(
            hotel=hotel,
            status__in=['available', 'clean']
        ).count()
        hotels_with_counts.append({
            'hotel': hotel,
            'available_rooms': available_count
        })

    contex = {
        'amenities_objs': amenities_objs,
        'hotels_with_counts': hotels_with_counts,
        'search': search,
        'amenities': amenities
    }
    return render(request,'index.html',contex)

@login_required
def hotel_detail(request, uid):
    if not has_role_access(request.user, ['staff', 'housekeeper', 'guest']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    hotel_obj = get_object_or_404(Hotel, uid=uid)
    reviews = HotelReview.objects.filter(hotel=hotel_obj).order_by('-created_at')
    average_rating = reviews.aggregate(avg_rating=models.Avg('rating'))['avg_rating'] or 0

    # Get room availability counts
    room_statuses = RoomStatus.objects.filter(hotel=hotel_obj)
    available_count = room_statuses.filter(status__in=['available', 'clean']).count()
    occupied_count = room_statuses.filter(status='occupied').count()
    maintenance_count = room_statuses.filter(status='out_of_order').count()
    total_rooms = room_statuses.count()

    # Handle review submission first
    if request.method == 'POST' and 'rating' in request.POST:
        if request.user.is_authenticated:
            rating = request.POST.get('rating')
            review_text = request.POST.get('review_text', '')
            if rating:
                HotelReview.objects.update_or_create(
                    hotel=hotel_obj,
                    user=request.user,
                    defaults={'rating': rating, 'review_text': review_text}
                )
                messages.success(request, 'Your review has been submitted.')
                return HttpResponseRedirect(request.META.get('HTTP_REFERER'))
        else:
            messages.error(request, 'You must be logged in to submit a review.')

    if request.method == 'POST' and 'checkin' in request.POST:
        # Get form data
        checkin = request.POST.get('checkin')
        checkout = request.POST.get('checkout')
        room_type = request.POST.get('room_type')
        phone_number_str = request.POST.get('pno')
        adults_count = request.POST.get('adults_count')
        children_count = request.POST.get('children_count')
        babies_count = request.POST.get('babies_count')
        email = request.POST.get('email')
        city = request.POST.get('city')

        # Validate form data
        if not checkin or not checkout or not phone_number_str or not email or not city:
            messages.error(request, "Please fill in all required fields.")
            return redirect(request.path)

        try:
            phone_number = int(phone_number_str)
        except ValueError:
            messages.error(request, "Invalid phone number.")
            return redirect(request.path)

        # Calculate the total price
        from datetime import datetime
        checkin_date = datetime.strptime(checkin, '%Y-%m-%d').date()
        checkout_date = datetime.strptime(checkout, '%Y-%m-%d').date()
        nights = (checkout_date - checkin_date).days
        if nights <= 0:
            messages.error(request, "Check-out date must be after check-in date.")
            return redirect(request.path)

        # Check user booking limit (5 bookings on different dates)
        user_active_bookings = HotelBooking.objects.filter(
            user=request.user,
            status__in=['pending', 'confirmed', 'checked_in', 'in_house']
        )

        if user_active_bookings.count() >= 5:
            messages.error(request, 'You can only have up to 5 active bookings at a time.')
            return HttpResponseRedirect(request.META.get('HTTP_REFERER'))

        # Check if new booking dates conflict with existing bookings (skip for staff)
        if not has_role_access(request.user, ['staff']):
            conflicting_bookings = user_active_bookings.filter(
                start_date__lt=checkout_date,
                end_date__gt=checkin_date
            )
            if conflicting_bookings.exists():
                messages.error(request, 'You already have a booking that overlaps with these dates.')
                return HttpResponseRedirect(request.META.get('HTTP_REFERER'))

        base_price = hotel_obj.hotel_price
        extra_charge = 500 if room_type == "AC" else 0
        total_price = (base_price + extra_charge) * nights

        # Check for room type conflicts (prevent double booking of same room type)
        if check_room_type_conflict(hotel_obj, room_type, checkin_date, checkout_date):
            messages.error(request, f'Room type "{room_type}" is already booked for these dates.')
            return HttpResponseRedirect(request.META.get('HTTP_REFERER'))

        # Check room availability (skip for staff)
        if not has_role_access(request.user, ['staff']) and not check_booking(checkin, checkout, uid, hotel_obj.room_count):
            messages.warning(request, 'Hotel is already booked on these dates.')
            return HttpResponseRedirect(request.META.get('HTTP_REFERER'))

        # Assign a room if available (skip conflict check for staff)
        room_query = RoomStatus.objects.filter(
            hotel=hotel_obj,
            status__in=['available', 'clean']
        )
        if not has_role_access(request.user, ['staff']):
            room_query = room_query.exclude(
                bookings__start_date__lte=checkout,
                bookings__end_date__gte=checkin,
                bookings__status__in=['confirmed', 'checked_in', 'pending']
            )
        available_room = room_query.first()

        # Create booking
        booking = HotelBooking.objects.create(
            hotel=hotel_obj,
            user=request.user,
            start_date=checkin,
            end_date=checkout,
            adults_count=adults_count,
            booking_type='post paid',
            children_count=children_count,
            babies_count=babies_count,
            email=email,
            city=city,
            total_price=total_price,
            phone_number=phone_number,
            room_type=room_type,
            assigned_room=available_room,
        )

        # Update room status if assigned
        if available_room:
            available_room.status = 'occupied'
            available_room.save()

        # Send email notification to the manager (fail_silently=True for development)
        try:
            send_mail(
                subject=f"New Booking at {hotel_obj.hotel_name}",
                message=(
                    f"New booking details:\n\n"
                    f"Hotel: {hotel_obj.hotel_name}\n"
                    f"Customer: {request.user.username}\n"
                    f"Email: {email}\n"
                    f"Phone: {phone_number}\n"
                    f"Check-in: {checkin}\n"
                    f"Check-out: {checkout}\n"
                    f"Adults: {adults_count}, Children: {children_count}, Babies: {babies_count}\n"
                    f"Room Type: {room_type}\n"
                    f"City: {city}\n"
                    f"Total Price: ₱{total_price}\n"
                ),
                from_email="your_email@example.com",
                recipient_list=["jagtaponkar93@gmail.com","atikone18@gmail.com"],
                fail_silently=True,
            )
        except Exception as e:
            # Log the email error but don't fail the booking
            print(f"Email sending failed: {e}")
            messages.warning(request, 'Booking saved successfully, but email notification could not be sent.')

        # Store booking ID in session for confirmation display
        request.session['latest_booking_id'] = str(booking.uid)

        messages.success(request, 'Your booking has been saved, and an email has been sent to the hotel manager & he will contact you for payment.')
        return redirect('reservation')

    return render(request, 'hotel_detail.html', {
        'hotel_obj': hotel_obj,
        'reviews': reviews,
        'average_rating': average_rating,
        'available_count': available_count,
        'occupied_count': occupied_count,
        'maintenance_count': maintenance_count,
        'total_rooms': total_rooms
    })


@login_required
def check_availability(request, uid):
    """
    AJAX endpoint to check room availability for specific dates.
    Returns JSON response with availability status and details.
    """
    if request.method == 'GET':
        start_date = request.GET.get('start_date')
        end_date = request.GET.get('end_date')

        if not start_date or not end_date:
            return JsonResponse({'error': 'Start and end dates are required'}, status=400)

        try:
            hotel = Hotel.objects.get(uid=uid)
        except Hotel.DoesNotExist:
            return JsonResponse({'error': 'Hotel not found'}, status=404)

        # Check availability using our improved function
        is_available = check_booking(start_date, end_date, uid, hotel.room_count)

        # Get detailed availability information
        from datetime import datetime
        checkin_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        checkout_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        nights = (checkout_date - checkin_date).days

        # Get available rooms for assignment
        available_rooms = RoomStatus.objects.filter(
            hotel=hotel,
            status__in=['available', 'clean']
        ).exclude(
            bookings__start_date__lte=end_date,
            bookings__end_date__gte=start_date,
            bookings__status__in=['confirmed', 'checked_in', 'pending']
        )

        available_room_count = available_rooms.count()
        total_rooms = RoomStatus.objects.filter(hotel=hotel).count()

        return JsonResponse({
            'available': is_available,
            'available_rooms': available_room_count,
            'total_rooms': total_rooms,
            'nights': nights,
            'message': f'{available_room_count} rooms available for {nights} night(s)' if is_available else 'No rooms available for selected dates'
        })



@login_required
def room_availability_api(request):
    """
    API endpoint to get room availability data for calendar display.
    Returns room status and booking information for the specified date range.
    """
    print(f"DEBUG: room_availability_api called by user {request.user.username}")
    print(f"DEBUG: User role: {getattr(request.user.userprofile, 'role', 'No profile')}")

    if not has_role_access(request.user, ['staff']):
        print("DEBUG: Access denied - user is not staff")
        return JsonResponse({'error': 'Access denied'}, status=403)

    print("DEBUG: User has staff access")

    start_date_str = request.GET.get('start')
    end_date_str = request.GET.get('end')
    hotel_uid = request.GET.get('hotel')
    room_type = request.GET.get('room_type')
    status_filter = request.GET.get('status')

    print(f"DEBUG: Parameters - start: {start_date_str}, end: {end_date_str}, hotel: {hotel_uid}, room_type: {room_type}, status: {status_filter}")

    if not start_date_str or not end_date_str:
        print("DEBUG: Missing start or end date")
        return JsonResponse({'error': 'Start and end dates are required'}, status=400)

    try:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        print(f"DEBUG: Parsed dates - start: {start_date}, end: {end_date}")
    except ValueError as e:
        print(f"DEBUG: Date parsing error: {e}")
        return JsonResponse({'error': 'Invalid date format'}, status=400)

    # For staff users, show all bookings in calendar format
    # Build queryset for rooms - but we'll focus on showing all bookings
    if status_filter == 'occupied':
        # Show rooms with active bookings in the date range
        rooms_query = RoomStatus.objects.select_related('hotel').filter(
            bookings__start_date__lt=end_date,
            bookings__end_date__gt=start_date,
            bookings__status__in=['confirmed', 'checked_in']
        ).distinct()
        print(f"DEBUG: Occupied filter - initial rooms query count: {rooms_query.count()}")
    elif status_filter == 'available':
        # Show rooms without active bookings in the date range
        rooms_query = RoomStatus.objects.select_related('hotel').exclude(
            bookings__start_date__lt=end_date,
            bookings__end_date__gt=start_date,
            bookings__status__in=['confirmed', 'checked_in']
        )
        print(f"DEBUG: Available filter - initial rooms query count: {rooms_query.count()}")
    else:
        # For staff, show all rooms that have bookings or are available
        rooms_query = RoomStatus.objects.select_related('hotel').filter(
            Q(bookings__start_date__lt=end_date, bookings__end_date__gt=start_date) |
            Q(status__in=['available', 'clean'])
        ).distinct()
        print(f"DEBUG: All rooms with bookings or available - rooms query count: {rooms_query.count()}")

    if hotel_uid:
        try:
            hotel = Hotel.objects.get(uid=hotel_uid)
            rooms_query = rooms_query.filter(hotel=hotel)
            print(f"DEBUG: Filtered by hotel {hotel.hotel_name}, rooms count: {rooms_query.count()}")
        except Hotel.DoesNotExist:
            print(f"DEBUG: Hotel with uid {hotel_uid} not found")
            return JsonResponse({'error': 'Hotel not found'}, status=404)

    if room_type:
        rooms_query = rooms_query.filter(room_number__icontains=room_type.lower())
        print(f"DEBUG: Filtered by room_type {room_type}, rooms count: {rooms_query.count()}")

    if status_filter and status_filter not in ['occupied', 'available']:
        rooms_query = rooms_query.filter(status=status_filter)
        print(f"DEBUG: Filtered by status {status_filter}, rooms count: {rooms_query.count()}")

    rooms = rooms_query.all()
    print(f"DEBUG: Final rooms count: {len(rooms)}")
    print(f"DEBUG: Room statuses: {[room.status for room in rooms]}")
    room_data = []

    for room in rooms:
        print(f"DEBUG: Processing room {room.room_number} in {room.hotel.hotel_name} - status: {room.status}")

        # Get ALL bookings for this room (past, present, future) for staff overview
        bookings = HotelBooking.objects.filter(
            assigned_room=room
        ).select_related('user').order_by('start_date')

        print(f"DEBUG: Found {bookings.count()} bookings for room {room.room_number}")

        booking_list = []
        for booking in bookings:
            booking_list.append({
                'id': str(booking.uid),
                'start_date': booking.start_date.strftime('%Y-%m-%d'),
                'end_date': (booking.end_date + timedelta(days=1)).strftime('%Y-%m-%d'),  # FullCalendar exclusive end
                'guest_name': f"{booking.user.first_name} {booking.user.last_name}".strip() or booking.user.username,
                'status': booking.status,
                'phone': booking.phone_number,
                'email': booking.email
            })
            print(f"DEBUG: Added booking {booking.uid} for {booking.start_date} to {booking.end_date}")

        room_data.append({
            'id': str(room.uid),
            'room_number': room.room_number,
            'hotel_name': room.hotel.hotel_name,
            'status': room.status,
            'bookings': booking_list
        })

    print(f"DEBUG: Total room_data entries: {len(room_data)}")
    return JsonResponse({'rooms': room_data})


@login_required
def user_bookings_calendar_api(request):
    """
    API endpoint to get user bookings data for calendar display.
    Returns booking information for the specified date range for the current user.
    """
    print(f"DEBUG: user_bookings_calendar_api called by user {request.user.username}")

    start_date_str = request.GET.get('start')
    end_date_str = request.GET.get('end')

    print(f"DEBUG: Parameters - start: {start_date_str}, end: {end_date_str}")

    if not start_date_str or not end_date_str:
        print("DEBUG: Missing start or end date")
        return JsonResponse({'error': 'Start and end dates are required'}, status=400)

    try:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        print(f"DEBUG: Parsed dates - start: {start_date}, end: {end_date}")
    except ValueError as e:
        print(f"DEBUG: Date parsing error: {e}")
        return JsonResponse({'error': 'Invalid date format'}, status=400)

    # Get user's bookings in the date range
    bookings = HotelBooking.objects.filter(
        user=request.user,
        start_date__lt=end_date,
        end_date__gt=start_date
    ).select_related('hotel').order_by('start_date')

    print(f"DEBUG: Found {bookings.count()} bookings for user")

    booking_data = []
    for booking in bookings:
        booking_data.append({
            'uid': str(booking.uid),
            'hotel_name': booking.hotel.hotel_name,
            'start_date': booking.start_date.strftime('%Y-%m-%d'),
            'end_date': (booking.end_date + timedelta(days=1)).strftime('%Y-%m-%d'),  # FullCalendar exclusive end
            'status': booking.status,
            'status_title': booking.get_status_display(),
            'total_price': str(booking.total_price),
            'room_type': booking.room_type or 'Standard'
        })

    print(f"DEBUG: Returning {len(booking_data)} booking records")
    return JsonResponse({'bookings': booking_data})


@login_required
def booking_details_api(request, booking_uid):
    """
    API endpoint to get booking details for calendar modal display.
    Returns booking information in JSON format.
    """
    try:
        # Get booking and check ownership/access
        if has_role_access(request.user, ['staff']):
            booking = HotelBooking.objects.get(uid=booking_uid)
        else:
            booking = HotelBooking.objects.get(uid=booking_uid, user=request.user)

        # Calculate additional details
        nights = (booking.end_date - booking.start_date).days
        base_price_total = booking.hotel.hotel_price * nights
        surcharge = 500 * nights if booking.room_type == "AC" else 0

        booking_data = {
            'uid': str(booking.uid),
            'hotel_name': booking.hotel.hotel_name,
            'hotel_place': booking.hotel.place,
            'start_date': booking.start_date.strftime('%Y-%m-%d'),
            'end_date': booking.end_date.strftime('%Y-%m-%d'),
            'nights': nights,
            'status': booking.status,
            'status_display': booking.get_status_display(),
            'booking_type': booking.booking_type,
            'room_type': booking.room_type or 'Standard',
            'adults_count': booking.adults_count,
            'children_count': booking.children_count,
            'babies_count': booking.babies_count,
            'email': booking.email,
            'phone_number': booking.phone_number,
            'city': booking.city,
            'total_price': str(booking.total_price),
            'payment_status': booking.payment_status,
            'payment_method': booking.payment_method,
            'amount_tendered': str(booking.amount_tendered) if booking.amount_tendered else None,
            'change_amount': str(booking.change_amount) if booking.change_amount else None,
            'special_requests': booking.special_requests,
            'cancellation_reason': booking.cancellation_reason,
            'created_at': booking.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'guest_name': f"{booking.user.first_name} {booking.user.last_name}".strip() or booking.user.username,
            'assigned_room': booking.assigned_room.room_number if booking.assigned_room else None,
            'base_price_total': base_price_total,
            'surcharge': surcharge
        }

        return JsonResponse({'success': True, 'booking': booking_data})

    except HotelBooking.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Booking not found'}, status=404)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def staff_create_booking(request):
    """
    View for staff to create bookings directly from the calendar.
    """
    if not has_role_access(request.user, ['staff']):
        return JsonResponse({'error': 'Access denied'}, status=403)

    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)

    print(f"DEBUG: staff_create_booking called with POST data: {request.POST}")

    try:
        # Get form data
        room_uid = request.POST.get('room_uid')
        start_date_str = request.POST.get('start_date')
        end_date_str = request.POST.get('end_date')
        guest_name = request.POST.get('guest_name')
        phone_number = request.POST.get('phone_number')
        email = request.POST.get('email')
        adults_count = int(request.POST.get('adults_count', 1))
        children_count = int(request.POST.get('children_count', 0))
        babies_count = int(request.POST.get('babies_count', 0))
        room_type = request.POST.get('room_type', 'Standard')
        special_requests = request.POST.get('special_requests', '')

        print(f"DEBUG: Parsed data - room_uid: {room_uid}, start: {start_date_str}, end: {end_date_str}")

        # Validate required fields
        if not all([room_uid, start_date_str, end_date_str, guest_name, phone_number, email]):
            print("DEBUG: Missing required fields")
            return JsonResponse({'error': 'All fields are required'}, status=400)

        # Parse dates
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()

        print(f"DEBUG: Parsed dates - start: {start_date}, end: {end_date}")

        if start_date >= end_date:
            print("DEBUG: Invalid date range")
            return JsonResponse({'error': 'End date must be after start date'}, status=400)

        # Get room
        room = RoomStatus.objects.get(uid=room_uid)
        print(f"DEBUG: Found room: {room.room_number} in {room.hotel.hotel_name}")

        # Check for room type conflicts (prevent double booking of same room type)
        if check_room_type_conflict(room.hotel, room_type, start_date, end_date):
            print("DEBUG: Room type conflict detected")
            return JsonResponse({'error': f'Room type "{room_type}" is already booked for these dates.'}, status=400)

        # Check for room type conflicts (prevent double booking of same room type)
        if check_room_type_conflict(room.hotel, room_type, start_date, end_date):
            print("DEBUG: Room type conflict detected")
            return JsonResponse({'error': f'Room type "{room_type}" is already booked for these dates.'}, status=400)
        print(f"DEBUG: Found room: {room.room_number} in {room.hotel.hotel_name}")

        # Check if room has conflicting bookings (prevent double-booking same room)
        conflicting_bookings = HotelBooking.objects.filter(
            assigned_room=room,
            start_date__lt=end_date,
            end_date__gt=start_date,
            status__in=['confirmed', 'checked_in', 'pending']
        )
        if conflicting_bookings.exists():
            print("DEBUG: Room has conflicting bookings")
            return JsonResponse({'error': f'Room {room.room_number} is already booked for these dates.'}, status=400)

        # Staff can book any room for any dates (frontdesk override capability)
        # No availability check - allows manual booking management
        print("DEBUG: Skipping hotel availability check for staff booking")

        # Create a dummy user for the guest (or find existing)
        # For simplicity, we'll create bookings without a user account for now
        # In a real system, you might want to create guest accounts or handle differently

        # Calculate price (basic calculation)
        nights = (end_date - start_date).days
        base_price = room.hotel.hotel_price
        extra_charge = 500 if room_type == "AC" else 0
        total_price = (base_price + extra_charge) * nights

        # Create booking
        booking = HotelBooking.objects.create(
            hotel=room.hotel,
            user=request.user,  # Staff user who created the booking
            start_date=start_date,
            end_date=end_date,
            adults_count=adults_count,
            children_count=children_count,
            babies_count=babies_count,
            booking_type='post paid',
            email=email,
            city='',  # Not collected in staff booking
            total_price=total_price,
            phone_number=phone_number,
            room_type=room_type,
            assigned_room=room,
            status='confirmed',  # Staff bookings are auto-confirmed
            special_requests=special_requests
        )

        # Update room status to occupied
        room.status = 'occupied'
        room.save()

        print(f"DEBUG: Booking created successfully: {booking.uid}")
        return JsonResponse({
            'success': True,
            'booking_id': str(booking.uid),
            'message': f'Booking created successfully for {guest_name}'
        })

    except RoomStatus.DoesNotExist:
        return JsonResponse({'error': 'Room not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            try:
                user = form.save()
                # Auto-login the user as guest
                login(request, user)
                messages.success(request, f'Welcome {user.first_name}! You have successfully registered and are now logged in as a guest.')
                return redirect(reverse('index'))
            except Exception as e:
                messages.error(request, f'Registration failed: {str(e)}')
                return render(request, 'register.html', {'form': form})
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = CustomUserCreationForm()

    return render(request, 'register.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request,data=request.POST)
        if form.is_valid():
            user=form.get_user()
            login(request,user)
            return redirect(reverse('index'))
        else:
            print("Form errors:", form.errors)  # Debug print
    else:
        form = AuthenticationForm()

    return render(request,'login.html',{'form':form})

def logout_view(request):
    logout(request)
    return redirect('index')

@login_required
def reservations(request):
    if not has_role_access(request.user, ['staff', 'housekeeper', 'guest']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    # Get all hotels for staff filtering
    hotels = Hotel.objects.all() if has_role_access(request.user, ['staff']) else []

    # Define status ordering: pending, confirmed, checked_in, checked_out, cancelled, completed, overstay
    status_order = Case(
        When(status='pending', then=Value(1)),
        When(status='confirmed', then=Value(2)),
        When(status='checked_in', then=Value(3)),
        When(status='checked_out', then=Value(4)),
        When(status='cancelled', then=Value(5)),
        When(status='completed', then=Value(6)),
        When(status='overstay', then=Value(7)),
        default=Value(8),
        output_field=IntegerField(),
    )

    if has_role_access(request.user, ['staff']):
        # Staff can see all bookings
        bookings = HotelBooking.objects.all().order_by(status_order, '-created_at')
    else:
        # Guests and housekeepers see only their own bookings
        bookings = HotelBooking.objects.filter(user=request.user).order_by(status_order, '-created_at')

    # Paginate bookings - 5 per page
    paginator = Paginator(bookings, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Get latest booking for confirmation display
    latest_booking = None
    latest_booking_id = request.session.get('latest_booking_id')
    if latest_booking_id:
        try:
            latest_booking = HotelBooking.objects.get(uid=latest_booking_id, user=request.user)
            # Clear the session after displaying
            del request.session['latest_booking_id']
        except HotelBooking.DoesNotExist:
            pass

    return render(request, 'reservations.html', {
        'page_obj': page_obj,
        'latest_booking': latest_booking,
        'hotels': hotels
    })


@login_required
def manage_maintenance(request):
    if not has_role_access(request.user, ['staff', 'housekeeper']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        room_uid = request.POST.get('room')
        description = request.POST.get('description')
        scheduled_date = request.POST.get('scheduled_date')
        assigned_to_id = request.POST.get('assigned_to')

        room = get_object_or_404(RoomStatus, uid=room_uid)
        assigned_to = get_object_or_404(User, id=assigned_to_id) if assigned_to_id else None

        MaintenanceSchedule.objects.create(
            room=room,
            description=description,
            scheduled_date=scheduled_date,
            assigned_to=assigned_to
        )
        messages.success(request, 'Maintenance schedule created successfully.')
        return redirect('manage_maintenance')

    rooms = RoomStatus.objects.all().select_related('hotel').order_by('hotel__hotel_name', 'room_number')
    users = User.objects.filter(userprofile__role__in=['staff', 'housekeeper']).select_related('userprofile').order_by('first_name', 'last_name')
    schedules = MaintenanceSchedule.objects.all().select_related('room__hotel', 'assigned_to').order_by('-scheduled_date')
    return render(request, 'manage_maintenance.html', {
        'rooms': rooms,
        'users': users,
        'schedules': schedules
    })


@login_required
def update_maintenance_status(request):
    if not has_role_access(request.user, ['staff', 'housekeeper']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        schedule_uid = request.POST.get('schedule_uid')
        new_status = request.POST.get('status')

        try:
            schedule = MaintenanceSchedule.objects.get(uid=schedule_uid)
            schedule.status = new_status
            schedule.save()
            messages.success(request, f'Maintenance schedule status updated to {new_status.replace("_", " ").title()}.')
        except MaintenanceSchedule.DoesNotExist:
            messages.error(request, 'Maintenance schedule not found.')

    return redirect('manage_maintenance')


@login_required
def manage_housekeeping(request):
    if not has_role_access(request.user, ['staff', 'housekeeper']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        room_uid = request.POST.get('room')
        assigned_to_id = request.POST.get('assigned_to')

        room = get_object_or_404(RoomStatus, uid=room_uid)
        assigned_to = get_object_or_404(User, id=assigned_to_id) if assigned_to_id else None

        # Check if user has permission to assign (only staff and housekeepers can be assigned)
        if assigned_to and not has_role_access(assigned_to, ['staff', 'housekeeper']):
            messages.error(request, 'Only staff and housekeepers can be assigned to housekeeping tasks.')
            return redirect('manage_housekeeping')

        HousekeepingSchedule.objects.create(
            hotel=room.hotel,
            room=room,
            assigned_to=assigned_to
        )
        messages.success(request, 'Housekeeping schedule created successfully.')
        return redirect('manage_housekeeping')

    # Get users who can be assigned (staff and housekeepers only)
    assignable_users = User.objects.filter(
        userprofile__role__in=['staff', 'housekeeper']
    ).select_related('userprofile')

    # Get all rooms for the form
    rooms = RoomStatus.objects.all().select_related('hotel').order_by('hotel__hotel_name', 'room_number')

    schedules = HousekeepingSchedule.objects.all().select_related('hotel', 'room', 'assigned_to').order_by('-scheduled_date')
    return render(request, 'manage_housekeeping.html', {
        'schedules': schedules,
        'assignable_users': assignable_users,
        'rooms': rooms
    })


@login_required
def update_housekeeping_status(request):
    if not has_role_access(request.user, ['staff', 'housekeeper']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        schedule_uid = request.POST.get('schedule_uid')
        new_status = request.POST.get('status')

        try:
            schedule = HousekeepingSchedule.objects.get(uid=schedule_uid)
            old_status = schedule.status
            schedule.status = new_status
            schedule.save()

            # If housekeeping is completed, mark room as available
            if new_status == 'completed' and schedule.room.status == 'vacant_dirty':
                schedule.room.status = 'available'
                schedule.room.save()

            messages.success(request, f'Housekeeping schedule status updated to {new_status.replace("_", " ").title()}.')
        except HousekeepingSchedule.DoesNotExist:
            messages.error(request, 'Housekeeping schedule not found.')

    return redirect('manage_housekeeping')


@login_required
def update_room_status(request):
    if not has_role_access(request.user, ['staff', 'housekeeper']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'remove':
            room_uid = request.POST.get('room_uid')
            try:
                room = RoomStatus.objects.get(uid=room_uid)
                # Check if room has active bookings
                active_bookings = HotelBooking.objects.filter(
                    assigned_room=room,
                    status__in=['confirmed', 'checked_in', 'pending']
                )
                if active_bookings.exists():
                    messages.error(request, f'Cannot remove room {room.room_number} - it has active bookings.')
                else:
                    room.delete()
                    messages.success(request, f'Room {room.room_number} removed successfully.')
            except RoomStatus.DoesNotExist:
                messages.error(request, 'Room not found.')
            return redirect('update_room_status')

        # Update/create room status
        hotel_id = request.POST.get('hotel')
        room_number = request.POST.get('room_number')
        status = request.POST.get('status')
        room_uid = request.POST.get('room_uid')

        hotel = get_object_or_404(Hotel, uid=hotel_id)

        if room_uid:
            # Updating existing room
            try:
                room_status = RoomStatus.objects.get(uid=room_uid)
                room_status.hotel = hotel
                room_status.room_number = room_number
                room_status.status = status
                room_status.save()
                messages.success(request, f'Room {room_number} updated successfully.')
            except RoomStatus.DoesNotExist:
                messages.error(request, 'Room not found.')
                return redirect('update_room_status')
        else:
            # Creating new room - always set as available
            room_status, created = RoomStatus.objects.get_or_create(
                hotel=hotel,
                room_number=room_number,
                defaults={'status': 'available'}
            )
            if created:
                messages.success(request, f'Room {room_number} created successfully as available.')
            else:
                messages.warning(request, f'Room {room_number} already exists.')

        # Auto-create housekeeping schedule if room is set to dirty
        if status == 'dirty':
            existing_schedule = HousekeepingSchedule.objects.filter(
                room=room_status,
                status__in=['pending', 'in_progress']
            ).exists()

            if not existing_schedule:
                HousekeepingSchedule.objects.create(
                    hotel=room_status.hotel,
                    room=room_status,
                    description='Room cleaning required'
                )

        return redirect('update_room_status')

    hotels = Hotel.objects.all()
    room_statuses = RoomStatus.objects.all().order_by('hotel__hotel_name', 'room_number')
    return render(request, 'update_room_status.html', {
        'hotels': hotels,
        'room_statuses': room_statuses
    })


@login_required
def manage_inventory(request):
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        action = request.POST.get('action', 'update')
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

        if action == 'update':
            room_uid = request.POST.get('room')
            item_name = request.POST.get('item_name')
            category = request.POST.get('category', 'room_services')
            quantity = int(request.POST.get('quantity', 0))
            unit = request.POST.get('unit', 'pc/s')
            status = request.POST.get('status', 'available')
            supplier = request.POST.get('supplier', '')
            min_stock_level = int(request.POST.get('min_stock_level', 10))
            placement = request.POST.get('placement', '')
            expiry_date = request.POST.get('expiry_date') or None
            date_ordered = request.POST.get('date_ordered') or None

            room = get_object_or_404(RoomStatus, uid=room_uid)

            inventory, created = Inventory.objects.get_or_create(
                room=room,
                item_name=item_name,
                defaults={
                    'category': category,
                    'quantity': quantity,
                    'unit': unit,
                    'status': status,
                    'supplier': supplier,
                    'min_stock_level': min_stock_level,
                    'placement': placement,
                    'expiry_date': expiry_date,
                    'date_ordered': date_ordered
                }
            )
            if not created:
                inventory.category = category
                inventory.quantity = quantity
                inventory.unit = unit
                inventory.status = status
                inventory.supplier = supplier
                inventory.min_stock_level = min_stock_level
                inventory.placement = placement
                inventory.expiry_date = expiry_date
                inventory.date_ordered = date_ordered
                inventory.save()

            if is_ajax:
                return JsonResponse({'success': True, 'message': f'Inventory for {item_name} updated successfully.'})
            messages.success(request, f'Inventory for {item_name} updated successfully.')

        elif action in ['stock_in', 'stock_out']:
            inventory_id = request.POST.get('inventory_id')
            quantity = int(request.POST.get('quantity', 0))

            inventory = get_object_or_404(Inventory, uid=inventory_id)

            if action == 'stock_in':
                inventory.quantity += quantity
                message = f'Added {quantity} {inventory.unit} of {inventory.item_name} to stock.'
            else:  # stock_out
                if inventory.quantity >= quantity:
                    inventory.quantity -= quantity
                    message = f'Removed {quantity} {inventory.unit} of {inventory.item_name} from stock.'
                else:
                    error_msg = f'Insufficient stock. Only {inventory.quantity} {inventory.unit} available.'
                    if is_ajax:
                        return JsonResponse({'success': False, 'error': error_msg})
                    messages.error(request, error_msg)
                    return redirect('manage_inventory')

            inventory.save()

            if is_ajax:
                return JsonResponse({'success': True, 'message': message})
            messages.success(request, message)

        if not is_ajax:
            return redirect('manage_inventory')
        else:
            return JsonResponse({'success': False, 'error': 'Invalid action'})

    rooms = RoomStatus.objects.all().select_related('hotel').order_by('hotel__hotel_name', 'room_number')
    inventories = Inventory.objects.all().select_related('room__hotel').order_by('room__hotel__hotel_name', 'room__room_number', 'category', 'item_name')

    # Group inventories by category for better display
    inventories_by_category = {}
    for inv in inventories:
        category = inv.get_category_display()
        if category not in inventories_by_category:
            inventories_by_category[category] = []
        inventories_by_category[category].append(inv)

    # Get low stock alerts
    low_stock_items = inventories.filter(quantity__lte=models.F('min_stock_level')).order_by('quantity')

    return render(request, 'manage_inventory.html', {
        'rooms': rooms,
        'inventories': inventories,
        'inventories_by_category': inventories_by_category,
        'low_stock_items': low_stock_items,
        'categories': Inventory._meta.get_field('category').choices
    })


@login_required
def manage_hotels(request):
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        hotel_uid = request.POST.get('hotel_uid')
        hotel_name = request.POST.get('hotel_name')
        hotel_price = request.POST.get('hotel_price')
        description = request.POST.get('description')
        place = request.POST.get('place')
        room_count = request.POST.get('room_count')
        hotel_image = request.FILES.get('hotel_image')

        if hotel_uid:
            # Edit existing hotel
            try:
                hotel = Hotel.objects.get(uid=hotel_uid)
                hotel.hotel_name = hotel_name
                hotel.hotel_price = hotel_price
                hotel.description = description
                hotel.place = place
                hotel.room_count = room_count
                hotel.save()

                # Handle image replacement
                if hotel_image:
                    # Delete existing images
                    hotel.hotel_images.all().delete()
                    # Create new image
                    hotelimages.objects.create(hotel=hotel, images=hotel_image)

                messages.success(request, f'Hotel "{hotel_name}" updated successfully.')
            except Hotel.DoesNotExist:
                messages.error(request, 'Hotel not found.')
        else:
            # Add new hotel
            hotel = Hotel.objects.create(
                hotel_name=hotel_name,
                hotel_price=hotel_price,
                description=description,
                place=place,
                room_count=room_count
            )

            # Handle image upload for new hotel
            if hotel_image:
                hotelimages.objects.create(hotel=hotel, images=hotel_image)

            messages.success(request, f'Hotel "{hotel_name}" created successfully.')

        return redirect('manage_hotels')

    hotels = Hotel.objects.all().order_by('hotel_name').prefetch_related('hotel_images')
    # Add image URL to each hotel
    hotels_with_images = []
    for hotel in hotels:
        hotel_image = hotel.hotel_images.first()  # Get first image
        image_url = hotel_image.images.url if hotel_image else None
        hotels_with_images.append({
            'hotel': hotel,
            'image_url': image_url
        })

    return render(request, 'manage_hotels.html', {
        'hotels_with_images': hotels_with_images
    })


@login_required
def manage_room_rates(request):
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        hotel_id = request.POST.get('hotel')
        room_type = request.POST.get('room_type')
        rate = request.POST.get('rate')

        hotel = get_object_or_404(Hotel, uid=hotel_id)

        room_rate, created = RoomRate.objects.get_or_create(
            hotel=hotel,
            room_type=room_type,
            defaults={'rate': rate}
        )
        if not created:
            room_rate.rate = rate
            room_rate.save()

        messages.success(request, f'Room rate for {room_type} updated successfully.')
        return redirect('manage_room_rates')

    hotels = Hotel.objects.all()
    room_rates = RoomRate.objects.all().order_by('hotel__hotel_name', 'room_type')

    # Add room availability information
    room_rates_with_counts = []
    for rate in room_rates:
        available_count = RoomStatus.objects.filter(
            hotel=rate.hotel,
            status__in=['available', 'clean']
        ).count()
        occupied_count = RoomStatus.objects.filter(
            hotel=rate.hotel,
            status='occupied'
        ).count()
        room_rates_with_counts.append({
            'rate': rate,
            'available': available_count,
            'occupied': occupied_count,
            'total': available_count + occupied_count
        })

    print("DEBUG: room_rates =", room_rates)
    print("DEBUG: room_rates_with_counts =", room_rates_with_counts)

    return render(request, 'manage_room_rates.html', {
        'hotels': hotels,
        'room_rates_with_counts': room_rates_with_counts
    })


@login_required
def view_room_rates(request):
    if not has_role_access(request.user, ['staff', 'guest']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    room_rates = RoomRate.objects.all().order_by('hotel__hotel_name', 'room_type')

    # Add room availability information
    room_rates_with_counts = []
    for rate in room_rates:
        available_count = RoomStatus.objects.filter(
            hotel=rate.hotel,
            status__in=['available', 'clean']
        ).count()
        occupied_count = RoomStatus.objects.filter(
            hotel=rate.hotel,
            status='occupied'
        ).count()
        room_rates_with_counts.append({
            'rate': rate,
            'available': available_count,
            'occupied': occupied_count,
            'total': available_count + occupied_count
        })

    return render(request, 'view_room_rates.html', {
        'room_rates_with_counts': room_rates_with_counts
    })


@login_required
def manage_users(request):
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        role = request.POST.get('role')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        phone_number = request.POST.get('phone_number')
        address = request.POST.get('address')

        user = get_object_or_404(User, id=user_id)
        profile, created = UserProfile.objects.get_or_create(user=user)

        # Update user basic info
        user.first_name = first_name
        user.last_name = last_name
        user.save()

        # Update profile
        profile.role = role
        profile.phone_number = phone_number
        profile.address = address
        profile.save()

        messages.success(request, f'User {user.username} updated successfully.')
        return redirect('manage_users')

    # Get all users with their profiles
    users_with_profiles = []
    for user in User.objects.all().order_by('username'):
        try:
            profile = UserProfile.objects.get(user=user)
        except UserProfile.DoesNotExist:
            profile = UserProfile.objects.create(user=user)
        users_with_profiles.append({
            'user': user,
            'profile': profile
        })

    return render(request, 'manage_users.html', {
        'users_with_profiles': users_with_profiles
    })


@login_required
def housekeeping_dashboard(request):
    if not has_role_access(request.user, ['housekeeper', 'staff']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    room_statuses = RoomStatus.objects.all().order_by('hotel__hotel_name', 'room_number')

    # Calculate summary statistics
    clean_rooms = RoomStatus.objects.filter(status='clean').count()
    dirty_rooms = RoomStatus.objects.filter(status='vacant_dirty').count()
    occupied_rooms = RoomStatus.objects.filter(status='occupied').count()
    maintenance_rooms = RoomStatus.objects.filter(status='out_of_order').count()

    return render(request, 'housekeeping_dashboard.html', {
        'room_statuses': room_statuses,
        'clean_rooms': clean_rooms,
        'dirty_rooms': dirty_rooms,
        'occupied_rooms': occupied_rooms,
        'maintenance_rooms': maintenance_rooms,
    })


def has_role_access(user, allowed_roles):
    try:
        profile = UserProfile.objects.get(user=user)
        return profile.role in allowed_roles
    except UserProfile.DoesNotExist:
        return False
@login_required
def reports(request):
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('index')

    if request.method == 'POST':
        report_type = request.POST.get('report_type')
        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')
        export_format = request.POST.get('export_format')

        if not start_date or not end_date:
            messages.error(request, 'Please select both start and end dates.')
            return redirect('reports')

        # Convert dates
        from datetime import datetime
        start_date_obj = datetime.strptime(start_date, '%Y-%m-%d').date()
        end_date_obj = datetime.strptime(end_date, '%Y-%m-%d').date()

        # Generate report data based on type
        report_data = generate_report_data(report_type, start_date_obj, end_date_obj)

        if export_format == 'pdf':
            return generate_pdf_report(report_data, report_type, start_date_obj, end_date_obj)
        elif export_format == 'excel':
            return generate_excel_report(report_data, report_type, start_date_obj, end_date_obj)
        else:
            # Display report on page
            summary_stats = calculate_summary_stats(report_data, report_type)
            return render(request, 'reports.html', {
                'report_data': report_data,
                'report_type': report_type,
                'start_date': start_date,
                'end_date': end_date,
                'summary_stats': summary_stats,
                'show_report': True
            })

    return render(request, 'reports.html', {'show_report': False})


def generate_report_data(report_type, start_date, end_date):
    """Generate report data based on report type and date range"""
    if report_type == 'reservations':
        bookings = HotelBooking.objects.filter(
            created_at__gte=start_date,
            created_at__lte=end_date
        ).select_related('hotel', 'user', 'assigned_room').order_by('-created_at')

        return [{
            'booking_id': str(booking.uid),
            'guest_name': f"{booking.user.first_name} {booking.user.last_name}".strip() or booking.user.username,
            'room_name': booking.hotel.hotel_name,
            'room_number': booking.assigned_room.room_number if booking.assigned_room else 'Not Assigned',
            'check_in': booking.start_date,
            'check_out': booking.end_date,
            'status': booking.status.title(),
            'payment_status': booking.payment_status.title(),
            'total_amount': booking.total_price or 0,
            'phone': booking.phone_number or '',
            'email': booking.email or ''
        } for booking in bookings]

    elif report_type == 'inventory':
        inventories = Inventory.objects.all().select_related('room__hotel').order_by('room__hotel__hotel_name', 'room__room_number', 'category', 'item_name')

        return [{
            'hotel_name': inv.room.hotel.hotel_name,
            'room_number': inv.room.room_number,
            'category': inv.get_category_display(),
            'item_name': inv.item_name,
            'quantity': inv.quantity,
            'unit': inv.unit,
            'min_stock_level': inv.min_stock_level,
            'stock_status': inv.stock_status,
            'last_updated': inv.last_updated.strftime('%Y-%m-%d %H:%M')
        } for inv in inventories]

    elif report_type == 'revenue':
        from django.db.models import Sum
        revenue_data = HotelBooking.objects.filter(
            created_at__gte=start_date,
            created_at__lte=end_date
        ).values('hotel__hotel_name').annotate(total_revenue=Sum('total_price')).order_by('hotel__hotel_name')

        return [{
            'room_name': item['hotel__hotel_name'],
            'total_revenue': item['total_revenue'] or 0
        } for item in revenue_data]

    elif report_type == 'maintenance':
        maintenance_schedules = MaintenanceSchedule.objects.filter(
            scheduled_date__gte=start_date,
            scheduled_date__lte=end_date
        ).select_related('room__hotel', 'assigned_to').order_by('-scheduled_date')

        return [{
            'room_name': f'Room {schedule.room.room_number} - {schedule.room.hotel.hotel_name}',
            'description': schedule.description,
            'scheduled_date': schedule.scheduled_date,
            'status': schedule.status.title(),
            'assigned_to': f'{schedule.assigned_to.first_name} {schedule.assigned_to.last_name}' if schedule.assigned_to else 'Not Assigned'
        } for schedule in maintenance_schedules]

    return []


def calculate_summary_stats(report_data, report_type):
    """Calculate summary statistics for the report"""
    stats = {}

    if report_type == 'reservations':
        total_bookings = len(report_data)
        total_revenue = sum(item['total_amount'] for item in report_data)
        confirmed_bookings = len([b for b in report_data if b['status'] == 'Confirmed'])
        pending_payments = len([b for b in report_data if b['payment_status'] == 'Pending'])

        stats = {
            'total_bookings': total_bookings,
            'total_revenue': total_revenue,
            'confirmed_bookings': confirmed_bookings,
            'pending_payments': pending_payments,
            'average_booking_value': total_revenue / total_bookings if total_bookings > 0 else 0
        }

    elif report_type == 'inventory':
        total_items = len(report_data)
        total_quantity = sum(item['quantity'] for item in report_data)
        low_stock_items = len([item for item in report_data if item['stock_status'] == 'low_stock'])
        out_of_stock_items = len([item for item in report_data if item['stock_status'] == 'out_of_stock'])
        categories_count = len(set(item['category'] for item in report_data))

        stats = {
            'total_inventory_items': total_items,
            'total_quantity': total_quantity,
            'low_stock_items': low_stock_items,
            'out_of_stock_items': out_of_stock_items,
            'categories_count': categories_count
        }

    elif report_type == 'revenue':
        total_hotels = len(report_data)
        total_revenue = sum(item['total_revenue'] for item in report_data)
        avg_revenue_per_hotel = total_revenue / total_hotels if total_hotels > 0 else 0

        stats = {
            'total_rooms': total_hotels,
            'total_revenue': total_revenue,
            'average_revenue_per_room': avg_revenue_per_hotel
        }

    elif report_type == 'maintenance':
        total_schedules = len(report_data)
        pending_schedules = len([s for s in report_data if s['status'] == 'Pending'])
        completed_schedules = len([s for s in report_data if s['status'] == 'Completed'])
        in_progress_schedules = len([s for s in report_data if s['status'] == 'In Progress'])

        stats = {
            'total_schedules': total_schedules,
            'pending_schedules': pending_schedules,
            'completed_schedules': completed_schedules,
            'in_progress_schedules': in_progress_schedules
        }

    return stats


def generate_pdf_report(report_data, report_type, start_date, end_date):
    """Generate PDF report using ReportLab"""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from django.http import HttpResponse
    import io

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    elements = []

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=30,
    )

    # Title
    report_titles = {
        'reservations': 'Reservations Report',
        'inventory': 'Inventory Report',
        'revenue': 'Revenue Report',
        'maintenance': 'Maintenance Report'
    }

    title = Paragraph(f"{report_titles.get(report_type, 'Report')}", title_style)
    elements.append(title)

    # Date range
    date_text = f"Period: {start_date} to {end_date}"
    elements.append(Paragraph(date_text, styles['Normal']))
    elements.append(Spacer(1, 12))

    # Summary stats
    summary_stats = calculate_summary_stats(report_data, report_type)
    if summary_stats:
        elements.append(Paragraph("Summary Statistics:", styles['Heading2']))
        for key, value in summary_stats.items():
            stat_text = f"{key.replace('_', ' ').title()}: {value}"
            elements.append(Paragraph(stat_text, styles['Normal']))
        elements.append(Spacer(1, 12))

    # Table data
    if report_data:
        table_data = [list(report_data[0].keys())]  # Headers
        for item in report_data:
            table_data.append(list(item.values()))

        table = Table(table_data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 14),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        elements.append(table)

    doc.build(elements)

    buffer.seek(0)
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{report_type}_report_{start_date}_to_{end_date}.pdf"'
    return response


def generate_excel_report(report_data, report_type, start_date, end_date):
    """Generate Excel report using openpyxl"""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from django.http import HttpResponse
    import io

    wb = Workbook()
    ws = wb.active

    report_titles = {
        'reservations': 'Reservations Report',
        'inventory': 'Inventory Report',
        'revenue': 'Revenue Report',
        'maintenance': 'Maintenance Report'
    }

    ws.title = report_titles.get(report_type, 'Report')

    # Title
    ws['A1'] = f"{ws.title}"
    ws['A1'].font = Font(size=16, bold=True)

    # Date range
    ws['A2'] = f"Period: {start_date} to {end_date}"

    # Summary stats
    summary_stats = calculate_summary_stats(report_data, report_type)
    if summary_stats:
        ws['A4'] = "Summary Statistics:"
        ws['A4'].font = Font(bold=True)
        row = 5
        for key, value in summary_stats.items():
            ws[f'A{row}'] = f"{key.replace('_', ' ').title()}: {value}"
            row += 1

    # Table headers
    if report_data:
        header_row = row + 2
        headers = list(report_data[0].keys())
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=header_row, column=col, value=header.replace('_', ' ').title())
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="CCCCCC", end_color="CCCCCC", fill_type="solid")

        # Data rows
        for data_row, item in enumerate(report_data, header_row + 1):
            for col, value in enumerate(item.values(), 1):
                ws.cell(row=data_row, column=col, value=value)

    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = (max_length + 2)
        ws.column_dimensions[column_letter].width = adjusted_width

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{report_type}_report_{start_date}_to_{end_date}.xlsx"'
    return response

        
# New views for reservation actions

@login_required
def cancel_booking(request):
    """Cancel a booking"""
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'Access denied. Only staff can cancel bookings.')
        return redirect('reservation')

    if request.method == 'POST':
        booking_id = request.POST.get('booking_id')
        reason = request.POST.get('reason', '')

        try:
            # Get booking
            booking = HotelBooking.objects.get(uid=booking_id)

            # Check if booking can be cancelled
            if booking.status not in ['confirmed', 'pending']:
                messages.error(request, 'This booking cannot be cancelled.')
                return redirect('reservation')

            # Update booking status
            booking.status = 'cancelled'
            booking.cancellation_reason = reason
            booking.cancellation_date = timezone.now()
            booking.save()

            # Free up the room if assigned
            if booking.assigned_room:
                booking.assigned_room.status = 'available'
                booking.assigned_room.save()

            messages.success(request, 'Booking cancelled successfully.')
            # Redirect back to the same page
            page = request.POST.get('page', '1')
            return redirect(f'/reservation/?page={page}')

        except HotelBooking.DoesNotExist:
            messages.error(request, 'Booking not found.')
            return redirect('reservation')

    return redirect('reservation')


@login_required
def payment(request, booking_uid):
    """Handle payment processing for a booking"""
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'Access denied. Staff privileges required.')
        return redirect('reservation')

    try:
        booking = HotelBooking.objects.get(uid=booking_uid)

        # Check if booking can be paid
        if booking.status != 'pending':
            messages.error(request, 'Only pending bookings can be paid.')
            return redirect('reservation')

        # Calculate pricing details
        nights = (booking.end_date - booking.start_date).days
        base_price_total = booking.hotel.hotel_price * nights
        surcharge = 500 * nights if booking.room_type == "AC" else 0

        if request.method == 'POST':
            payment_method = request.POST.get('payment_method')
            amount_tendered = float(request.POST.get('amount_tendered', 0))

            # Validate payment
            if amount_tendered < booking.total_price:
                messages.error(request, 'Amount tendered is less than total amount due.')
                return redirect('payment', booking_uid=booking_uid)

            # Process payment
            change_amount = amount_tendered - booking.total_price

            # Update booking status
            booking.status = 'confirmed'
            booking.payment_status = 'paid'
            booking.payment_method = payment_method
            booking.amount_tendered = amount_tendered
            booking.change_amount = change_amount
            booking.save()

            # Try to assign a room if not already assigned
            if not booking.assigned_room:
                available_room = RoomStatus.objects.filter(
                    hotel=booking.hotel,
                    status__in=['available', 'clean']
                ).exclude(
                    bookings__start_date__lte=booking.end_date,
                    bookings__end_date__gte=booking.start_date,
                    bookings__status__in=['confirmed', 'checked_in']
                ).first()

                if available_room:
                    booking.assigned_room = available_room
                    booking.save()
                    available_room.status = 'occupied'
                    available_room.save()

            # Show receipt
            context = {
                'booking': booking,
                'hotel': booking.hotel,
                'nights': nights,
                'base_price_total': base_price_total,
                'surcharge': surcharge,
                'payment_method': payment_method,
                'amount_tendered': amount_tendered,
                'change_amount': change_amount,
                'receipt': True
            }

            messages.success(request, f'Payment processed successfully. Booking #{str(booking.uid)[:8]} confirmed.')
            return render(request, 'payment.html', context)

        # GET request - show payment form
        context = {
            'booking': booking,
            'hotel': booking.hotel,
            'nights': nights,
            'base_price_total': base_price_total,
            'surcharge': surcharge,
            'receipt': False
        }

        return render(request, 'payment.html', context)

    except HotelBooking.DoesNotExist:
        messages.error(request, 'Booking not found.')
        return redirect('reservation')


@login_required
def confirm_booking(request, booking_uid):
    """Redirect to payment page for booking confirmation (staff only)"""
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'Access denied. Staff privileges required.')
        return redirect('reservation')

    if request.method == 'POST':
        try:
            # Get booking
            booking = HotelBooking.objects.get(uid=booking_uid)

            # Check if booking can be confirmed
            if booking.status != 'pending':
                messages.error(request, 'Only pending bookings can be confirmed.')
                return redirect('reservation')

            # Redirect to payment page instead of direct confirmation
            return redirect('payment', booking_uid=booking_uid)

        except HotelBooking.DoesNotExist:
            messages.error(request, 'Booking not found.')
            return redirect('reservation')

    return redirect('reservation')


@login_required
def check_in_booking(request, booking_uid):
    """Check in a confirmed booking (staff only)"""
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'Access denied. Staff privileges required.')
        return redirect('reservation')

    if request.method == 'POST':
        try:
            booking = HotelBooking.objects.get(uid=booking_uid)

            # Check if booking can be checked in
            if booking.status != 'confirmed':
                messages.error(request, 'Only confirmed bookings can be checked in.')
                return redirect('reservation')

            # Check if booking has an assigned room
            if not booking.assigned_room:
                messages.error(request, 'Cannot check in booking without an assigned room. Please assign a room first.')
                return redirect('reservation')

            # Check if check-in date is reasonable (allow check-in on start date or up to 1 day early for timezone issues)
            today = timezone.now().date()
            if booking.start_date > today + timedelta(days=1):
                messages.error(request, 'Cannot check in more than 1 day before the reservation start date.')
                return redirect('reservation')

            # Update booking status
            booking.status = 'checked_in'
            booking.save()

            # Update room status to occupied
            if booking.assigned_room:
                booking.assigned_room.status = 'occupied'
                booking.assigned_room.save()

            messages.success(request, f'Booking #{str(booking.uid)[:8]} checked in successfully.')
            # Redirect back to the same page
            page = request.GET.get('page', '1')
            return redirect(f'/reservation/?page={page}')

        except HotelBooking.DoesNotExist:
            messages.error(request, 'Booking not found.')
            return redirect('reservation')

    return redirect('reservation')


@login_required
def check_out_booking(request, booking_uid):
    """Check out an in-house booking (staff only)"""
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'Access denied. Staff privileges required.')
        return redirect('reservation')

    if request.method == 'POST':
        try:
            booking = HotelBooking.objects.get(uid=booking_uid)

            # Check if booking can be checked out
            if booking.status not in ['checked_in', 'in_house']:
                messages.error(request, 'Only checked-in bookings can be checked out.')
                return redirect('reservation')

            # Update booking status using the model's check_out method
            booking.check_out()

            messages.success(request, f'Booking #{str(booking.uid)[:8]} checked out successfully.')
            # Redirect back to the same page
            page = request.GET.get('page', '1')
            return redirect(f'/reservation/?page={page}')

        except HotelBooking.DoesNotExist:
            messages.error(request, 'Booking not found.')
            return redirect('reservation')

    return redirect('reservation')


@login_required
def mark_no_show(request, booking_uid):
    """Mark a confirmed booking as no-show (staff only)"""
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'Access denied. Staff privileges required.')
        return redirect('reservation')

    if request.method == 'POST':
        try:
            booking = HotelBooking.objects.get(uid=booking_uid)

            # Check if booking can be marked as no-show
            if booking.status != 'confirmed':
                messages.error(request, 'Only confirmed bookings can be marked as no-show.')
                return redirect('reservation')

            # Check if it's past the check-in date
            today = timezone.now().date()
            if booking.start_date > today:
                messages.error(request, 'Cannot mark as no-show before check-in date.')
                return redirect('reservation')

            # Update booking status
            booking.status = 'no_show'
            booking.save()

            # Free up the room
            if booking.assigned_room:
                booking.assigned_room.status = 'available'
                booking.assigned_room.save()

            messages.success(request, f'Booking #{str(booking.uid)[:8]} marked as no-show.')
            # Redirect back to the same page
            page = request.GET.get('page', '1')
            return redirect(f'/reservation/?page={page}')

        except HotelBooking.DoesNotExist:
            messages.error(request, 'Booking not found.')
            return redirect('reservation')

    return redirect('reservation')


@login_required
def mark_overstay(request, booking_uid):
    """Mark a booking as overstay (staff only)"""
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'Access denied. Staff privileges required.')
        return redirect('reservation')

    if request.method == 'POST':
        try:
            booking = HotelBooking.objects.get(uid=booking_uid)

            # Check if booking can be marked as overstay
            if booking.status not in ['checked_in', 'in_house', 'checked_out']:
                messages.error(request, 'Only active bookings can be marked as overstay.')
                return redirect('reservation')

            # Update booking status
            booking.status = 'overstay'
            booking.save()

            messages.success(request, f'Booking #{str(booking.uid)[:8]} marked as overstay.')
            # Redirect back to the same page
            page = request.GET.get('page', '1')
            return redirect(f'/reservation/?page={page}')

        except HotelBooking.DoesNotExist:
            messages.error(request, 'Booking not found.')
            return redirect('reservation')

    return redirect('reservation')


@login_required
def complete_booking(request, booking_uid):
    """Mark a checked-out booking as completed (staff only)"""
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'Access denied. Staff privileges required.')
        return redirect('reservation')

    if request.method == 'POST':
        try:
            booking = HotelBooking.objects.get(uid=booking_uid)

            # Check if booking can be completed
            if booking.status != 'checked_out':
                messages.error(request, 'Only checked-out bookings can be marked as completed.')
                return redirect('reservation')

            # Update booking status
            booking.status = 'completed'
            booking.save()

            messages.success(request, f'Booking #{str(booking.uid)[:8]} marked as completed.')
            # Redirect back to the same page
            page = request.GET.get('page', '1')
            return redirect(f'/reservation/?page={page}')

        except HotelBooking.DoesNotExist:
            messages.error(request, 'Booking not found.')
            return redirect('reservation')

    return redirect('reservation')


@login_required
def modify_booking(request, booking_uid):
    """Modify a pending booking"""
    if not has_role_access(request.user, ['staff']):
        messages.error(request, 'Access denied. Only staff can modify bookings.')
        return redirect('reservation')

    try:
        # Get booking
        booking = HotelBooking.objects.get(uid=booking_uid)

        # Check if booking can be modified
        if booking.status != 'pending':
            messages.error(request, 'Only pending bookings can be modified.')
            return redirect('reservation')

        if request.method == 'POST':
            # Get form data
            start_date = request.POST.get('start_date')
            end_date = request.POST.get('end_date')
            room_type = request.POST.get('room_type')
            adults_count = int(request.POST.get('adults_count', 1))
            children_count = int(request.POST.get('children_count', 0))
            babies_count = int(request.POST.get('babies_count', 0))
            email = request.POST.get('email')
            phone_number = request.POST.get('phone_number')
            city = request.POST.get('city')
            special_requests = request.POST.get('special_requests', '')

            # Validate dates
            from datetime import datetime
            checkin_date = datetime.strptime(start_date, '%Y-%m-%d').date()
            checkout_date = datetime.strptime(end_date, '%Y-%m-%d').date()

            if checkin_date >= checkout_date:
                messages.error(request, "Check-out date must be after check-in date.")
                return redirect('modify_booking', booking_uid=booking_uid)

            # Check for room type conflicts (prevent double booking of same room type)
            if check_room_type_conflict(booking.hotel, room_type, checkin_date, checkout_date, booking.uid):
                messages.error(request, f'Room type "{room_type}" is already booked for these dates.')
                return redirect('modify_booking', booking_uid=booking_uid)

            # Check availability (skip for staff)
            if not has_role_access(request.user, ['staff']) and not check_booking(start_date, end_date, str(booking.hotel.uid), booking.hotel.room_count):
                messages.error(request, 'Room not available for selected dates.')
                return redirect('modify_booking', booking_uid=booking_uid)

            # Calculate new price
            nights = (checkout_date - checkin_date).days
            base_price = booking.hotel.hotel_price
            extra_charge = 500 if room_type == "AC" else 0
            total_price = (base_price + extra_charge) * nights

            # Update booking
            booking.start_date = start_date
            booking.end_date = end_date
            booking.room_type = room_type
            booking.adults_count = adults_count
            booking.children_count = children_count
            booking.babies_count = babies_count
            booking.email = email
            booking.phone_number = phone_number
            booking.city = city
            booking.total_price = total_price
            booking.special_requests = special_requests
            booking.save()

            messages.success(request, 'Booking modified successfully.')
            return redirect('reservation')

        # GET request - show form
        context = {
            'booking': booking,
            'hotel': booking.hotel
        }
        return render(request, 'modify_booking.html', context)

    except HotelBooking.DoesNotExist:
        messages.error(request, 'Booking not found.')
        return redirect('reservation')


@login_required
def view_booking_details(request, booking_uid):
    """View detailed booking information"""
    try:
        # Get booking and check ownership
        if has_role_access(request.user, ['staff']):
            booking = HotelBooking.objects.get(uid=booking_uid)
        else:
            booking = HotelBooking.objects.get(uid=booking_uid, user=request.user)

        # Calculate nights and prices
        nights = (booking.end_date - booking.start_date).days
        base_price_total = booking.hotel.hotel_price * nights
        surcharge = 500 * nights if booking.room_type == "AC" else 0

        context = {
            'booking': booking,
            'hotel': booking.hotel,
            'nights': nights,
            'base_price_total': base_price_total,
            'surcharge': surcharge,
            'reviews': HotelReview.objects.filter(hotel=booking.hotel, user=booking.user)
        }

        return render(request, 'booking_details.html', context)

    except HotelBooking.DoesNotExist:
        messages.error(request, 'Booking not found.')
        return redirect('reservation')


@csrf_exempt
def ai_chat(request):
    """AI Chat endpoint for Ollama integration"""
    print(f"DEBUG: ai_chat called with method {request.method}")

    # Check authentication manually and return JSON error instead of redirect
    if not request.user.is_authenticated:
        print("DEBUG: User not authenticated - returning JSON error")
        return JsonResponse({'error': 'Authentication required. Please log in again.'}, status=401)

    print(f"DEBUG: ai_chat called by authenticated user {request.user.username}")

    if request.method == 'POST':
        try:
            # Import requests here to handle import errors gracefully
            import requests
            print("DEBUG: requests library imported successfully")
        except ImportError:
            print("DEBUG: requests library import failed")
            return JsonResponse({
                'error': 'AI service is not properly configured. Please install required dependencies.'
            })

        try:
            from django.http import JsonResponse

            user_message = request.POST.get('message', '').strip()
            print(f"DEBUG: Received message: '{user_message}'")

            if not user_message:
                print("DEBUG: Empty message received")
                return JsonResponse({'error': 'Message is required'})

            # Get user role for context
            user_role = 'guest'
            if hasattr(request.user, 'userprofile'):
                user_role = request.user.userprofile.role
            print(f"DEBUG: User role determined as: {user_role}")

            # Create context-aware prompt
            system_prompt = f"""You are a helpful hotel assistant for a {user_role}.
Help with booking inquiries, room information, and general hotel questions.
Be friendly, concise, and accurate. If you need specific booking information,
mention that you can help look it up."""

            # Call Ollama API
            ollama_url = "http://localhost:11434/api/generate"
            payload = {
                "model": "llama3.2:3b",
                "prompt": f"{system_prompt}\n\nUser: {user_message}\n\nAssistant:",
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "num_predict": 150
                }
            }

            print(f"DEBUG: Prepared Ollama payload: {payload}")

            # For testing without Ollama, uncomment this mock response:
            # print("DEBUG: Using mock response (real Ollama call commented out)")
            # return JsonResponse({
            #     'response': f"Hello! I'm your hotel AI assistant. You asked: '{user_message}'. As a {user_role}, I can help you with booking questions, room information, and hotel services. How can I assist you today?"
            # })

            print("DEBUG: Attempting to call Ollama API")
            response = requests.post(ollama_url, json=payload, timeout=30)

            print(f"DEBUG: Ollama response status: {response.status_code}")

            if response.status_code == 200:
                response_data = response.json()
                print(f"DEBUG: Ollama response data: {response_data}")
                ai_response = response_data.get('response', '').strip()
                if ai_response:
                    print(f"DEBUG: Returning AI response: {ai_response[:100]}...")
                    return JsonResponse({'response': ai_response})
                else:
                    print("DEBUG: Empty response from Ollama")
                    return JsonResponse({
                        'error': 'AI service returned empty response. Please try again.'
                    })
            else:
                print(f"DEBUG: Ollama error response: {response.text}")
                return JsonResponse({
                    'error': f'AI service error ({response.status_code}). Please check if Ollama is running and model is downloaded.'
                })

        except requests.exceptions.ConnectionError:
            print("DEBUG: Connection error to Ollama")
            return JsonResponse({
                'error': 'Cannot connect to AI service. Please make sure Ollama is running: "ollama serve"'
            })
        except requests.exceptions.Timeout:
            print("DEBUG: Timeout error")
            return JsonResponse({
                'error': 'AI service took too long to respond. Please try again.'
            })
        except requests.exceptions.RequestException as e:
            print(f"DEBUG: Request exception: {e}")
            return JsonResponse({
                'error': f'Network error connecting to AI service: {str(e)}'
            })
        except Exception as e:
            print(f"DEBUG: Unexpected error: {e}")
            import traceback
            traceback.print_exc()
            return JsonResponse({
                'error': f'An unexpected error occurred: {str(e)}'
            })

    print("DEBUG: Method not allowed")
    return JsonResponse({'error': 'Method not allowed'})


@login_required
def print_booking(request, booking_uid):
    """Generate printable booking confirmation"""
    try:
        # Get booking and check ownership
        if has_role_access(request.user, ['staff']):
            booking = HotelBooking.objects.get(uid=booking_uid)
        else:
            booking = HotelBooking.objects.get(uid=booking_uid, user=request.user)

        # Try to generate PDF, fallback to HTML if reportlab not available
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from django.http import HttpResponse
            from django.conf import settings
            import io
            import os

            buffer = io.BytesIO()
            doc = SimpleDocTemplate(buffer, pagesize=A4)
            elements = []

            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                spaceAfter=30,
                alignment=1  # Center alignment
            )

            # Create header with logo and hotel information
            from reportlab.platypus import Table, TableStyle

            # Header table data
            header_data = []

            # First row: Logo and Company info
            logo_path = os.path.join(settings.BASE_DIR, 'public', 'static', 'images', 'Your Desk Logo.png')
            if os.path.exists(logo_path):
                logo = Image(logo_path, width=1*inch, height=1*inch)
                company_info = """
                <b>YourDesk Hotel Reservation System</b><br/>
                <b>Address:</b> Your Location, City, Country<br/>
                <b>Phone:</b> +1 (123) 456-7890<br/>
                <b>Email:</b> info@yourdesk.com<br/>
                <b>Website:</b> www.yourdesk.com<br/>
                """
                header_data.append([logo, Paragraph(company_info, styles['Normal'])])
            else:
                # No logo, just company info spanning full width
                company_info = """
                <b>YourDesk Hotel Reservation System</b><br/>
                <b>Address:</b> Your Location, City, Country<br/>
                <b>Phone:</b> +1 (123) 456-7890<br/>
                <b>Email:</b> info@yourdesk.com<br/>
                <b>Website:</b> www.yourdesk.com<br/>
                """
                header_data.append([Paragraph(company_info, styles['Normal']), ''])

            # Second row: Hotel information spanning full width
            hotel_info = f"""
            <b>Hotel:</b> {booking.hotel.hotel_name}<br/>
            <b>Address:</b> {booking.hotel.place}<br/>
            <b>Phone:</b> Contact hotel management<br/>
            """
            header_data.append([Paragraph(hotel_info, styles['Normal']), ''])

            # Create header table
            header_table = Table(header_data, colWidths=[2*inch, 4*inch])
            header_table.setStyle(TableStyle([
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('SPAN', (0, 1), (1, 1)),  # Hotel info spans both columns
            ]))
            elements.append(header_table)
            elements.append(Spacer(1, 20))

            # Booking details
            booking_details = f"""
            <b>Booking ID:</b> #{str(booking.uid)[:8]}<br/>
            <b>Guest Name:</b> {booking.user.first_name} {booking.user.last_name}<br/>
            <b>Email:</b> {booking.email}<br/>
            <b>Phone:</b> {booking.phone_number}<br/>
            <b>City:</b> {booking.city}<br/>
            """
            elements.append(Paragraph(booking_details, styles['Normal']))
            elements.append(Spacer(1, 15))

            # Stay details
            nights = (booking.end_date - booking.start_date).days
            stay_details = f"""
            <b>Check-in:</b> {booking.start_date.strftime('%B %d, %Y')}<br/>
            <b>Check-out:</b> {booking.end_date.strftime('%B %d, %Y')}<br/>
            <b>Nights:</b> {nights}<br/>
            <b>Room Type:</b> {booking.room_type or 'Standard'}<br/>
            <b>Guests:</b> {booking.adults_count} Adults
            """
            if booking.children_count:
                stay_details += f", {booking.children_count} Children"
            if booking.babies_count:
                stay_details += f", {booking.babies_count} Babies"
            stay_details += "<br/>"

            elements.append(Paragraph(stay_details, styles['Normal']))
            elements.append(Spacer(1, 15))

            # Room assignment
            if booking.assigned_room:
                room_info = f"<b>Assigned Room:</b> {booking.assigned_room.room_number}<br/>"
                elements.append(Paragraph(room_info, styles['Normal']))
                elements.append(Spacer(1, 10))

            # Special requests
            if booking.special_requests:
                special = f"<b>Special Requests:</b> {booking.special_requests}<br/>"
                elements.append(Paragraph(special, styles['Normal']))
                elements.append(Spacer(1, 10))

            # Price breakdown
            price_info = f"""
            <b>Total Amount:</b> ₱{booking.total_price}<br/>
            <b>Payment Status:</b> {booking.payment_status.title()}<br/>
            <b>Booking Status:</b> {booking.status.title()}<br/>
            """
            elements.append(Paragraph(price_info, styles['Normal']))
            elements.append(Spacer(1, 15))

            # Payment details if paid
            if booking.payment_status == 'paid' and booking.payment_method:
                payment_info = f"""
                <b>Payment Method:</b> {booking.payment_method.title()}<br/>
                <b>Amount Tendered:</b> ₱{booking.amount_tendered}<br/>
                <b>Total Amount:</b> ₱{booking.total_price}<br/>
                """
                if booking.change_amount and booking.change_amount > 0:
                    payment_info += f"<b>Change:</b> ₱{booking.change_amount}<br/>"
                payment_info += f"<b>Payment Date:</b> {booking.created_at.strftime('%B %d, %Y')}<br/>"

                elements.append(Paragraph("<b>Payment Details:</b>", styles['Heading3']))
                elements.append(Paragraph(payment_info, styles['Normal']))
                elements.append(Spacer(1, 15))

            # Terms and conditions
            terms = """
            <b>Terms & Conditions:</b><br/>
            • Check-in time: 2:00 PM<br/>
            • Check-out time: 12:00 PM<br/>
            • Cancellation policy: Free cancellation up to 24 hours before check-in<br/>
            • No-shows will be charged the full amount<br/>
            • For any changes, contact us at least 24 hours in advance<br/>
            • YourDesk is not responsible for lost or damaged personal belongings<br/>
            """
            elements.append(Paragraph(terms, styles['Normal']))
            elements.append(Spacer(1, 20))

            # Footer with company details
            footer_content = f"""
            <b>Thank you for choosing YourDesk Hotel Reservation System!</b><br/>
            For any inquiries, please contact us at info@yourdesk.com or call +1 (123) 456-7890<br/>
            Generated on {timezone.now().strftime('%B %d, %Y at %I:%M %p')}
            """
            footer_style = ParagraphStyle(
                'Footer',
                parent=styles['Normal'],
                fontSize=8,
                alignment=1
            )
            elements.append(Paragraph(footer_content, footer_style))

            doc.build(elements)

            buffer.seek(0)
            response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="booking_{str(booking.uid)[:8]}.pdf"'
            return response

        except ImportError:
            # Fallback to HTML print view if reportlab not available
            nights = (booking.end_date - booking.start_date).days
            context = {
                'booking': booking,
                'hotel': booking.hotel,
                'nights': nights,
            }
            return render(request, 'print_booking.html', context)

    except HotelBooking.DoesNotExist:
        messages.error(request, 'Booking not found.')
        return redirect('reservation')

