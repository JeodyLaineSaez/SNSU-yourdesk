from home.models import Hotel, HotelBooking, RoomStatus
from datetime import date, timedelta

print("=== DIAGNOSING BOOKING SYSTEM ===")

# Check current hotel data
hotel = Hotel.objects.first()
print('=== HOTEL DATA ===')
if hotel:
    print(f'Hotel: {hotel.hotel_name}')
    print(f'Room count: {hotel.room_count}')
    print(f'Hotel UID: {hotel.uid}')
else:
    print('No hotel found')
    exit()

print('\n=== ROOM STATUS ===')
rooms = RoomStatus.objects.filter(hotel=hotel)
print(f'Total rooms in RoomStatus: {rooms.count()}')
if rooms:
    for room in rooms:
        print(f'  Room {room.room_number}: {room.status}')
else:
    print('  No rooms found in RoomStatus!')

print('\n=== BOOKINGS ===')
bookings = HotelBooking.objects.filter(hotel=hotel)
print(f'Total bookings: {bookings.count()}')
today = date.today()
print(f'Today: {today}')
for i, booking in enumerate(bookings[:5]):
    print(f'  {i+1}. Booking {booking.uid}: {booking.start_date} to {booking.end_date}, status: {booking.status}')
    
    # Check if room is assigned
    if booking.assigned_room:
        print(f'     Assigned Room: {booking.assigned_room.room_number} ({booking.assigned_room.status})')
    else:
        print(f'     Assigned Room: None')

print('\n=== AVAILABILITY CHECK ===')
# Test the check_booking function
start_date = today + timedelta(days=1)
end_date = today + timedelta(days=3)
print(f'Testing availability for {start_date} to {end_date}')

# Check current logic
available_rooms = RoomStatus.objects.filter(
    hotel=hotel,
    status__in=['available', 'clean']
).count()
print(f'Available rooms (available/clean): {available_rooms}')

overlapping_bookings = HotelBooking.objects.filter(
    hotel__uid=hotel.uid,
    start_date__lte=end_date,
    end_date__gte=start_date,
    status__in=['confirmed', 'checked_in']
).count()
print(f'Overlapping bookings: {overlapping_bookings}')

total_available = available_rooms - overlapping_bookings
print(f'Total available (calculation): {total_available}')

print('\n=== CHECKING BOOKING FUNCTION ===')
def check_booking(start_date, end_date, uid, room_count):
    hotel = Hotel.objects.get(uid=uid)
    available_rooms = RoomStatus.objects.filter(
        hotel=hotel,
        status__in=['available', 'clean']
    ).count()

    # Also check existing bookings that overlap with the dates
    overlapping_bookings = HotelBooking.objects.filter(
        hotel__uid=uid,
        start_date__lte=end_date,
        end_date__gte=start_date,
        status__in=['confirmed', 'checked_in']
    ).count()

    total_available = available_rooms - overlapping_bookings
    print(f'  Available rooms: {available_rooms}')
    print(f'  Overlapping bookings: {overlapping_bookings}')
    print(f'  Total available: {total_available}')
    return total_available > 0

result = check_booking(start_date, end_date, hotel.uid, hotel.room_count)
print(f'check_booking result: {result}')