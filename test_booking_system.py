#!/usr/bin/env python
"""
Test script to verify the hotel booking system functionality
"""
import os
import sys
import django

# Add the project directory to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'HRS.settings')

# Setup Django
django.setup()

from django.contrib.auth.models import User
from home.models import Hotel, HotelBooking, RoomStatus, HotelReview
from datetime import date, timedelta
import uuid

def test_booking_system():
    print("=== Testing Hotel Booking System ===\n")
    
    # Test 1: Check if hotels exist
    print("1. Checking hotels...")
    hotels = Hotel.objects.all()
    print(f"Found {hotels.count()} hotels:")
    for hotel in hotels:
        print(f"  - {hotel.hotel_name} (UID: {hotel.uid})")
    
    if not hotels:
        print("No hotels found! Creating test hotel...")
        hotel = Hotel.objects.create(
            uid=str(uuid.uuid4()),
            hotel_name='Test Hotel',
            description='A test hotel for booking system',
            hotel_price=399,
            room_count=5,
            place='Test City'
        )
        print(f"Created test hotel: {hotel.hotel_name}")
    
    # Test 2: Check room statuses
    hotel = Hotel.objects.first()
    print(f"\n2. Checking room statuses for {hotel.hotel_name}...")
    room_statuses = RoomStatus.objects.filter(hotel=hotel)
    print(f"Found {room_statuses.count()} room statuses:")
    for rs in room_statuses:
        print(f"  - Room {rs.room_number}: {rs.status}")
    
    if room_statuses.count() == 0:
        print("No rooms found! Creating test rooms...")
        for i in range(1, 6):
            RoomStatus.objects.create(
                hotel=hotel,
                room_number=f'10{i}',
                status='available'
            )
        print("Created 5 test rooms")
    
    # Test 3: Check bookings
    print(f"\n3. Checking bookings for {hotel.hotel_name}...")
    bookings = HotelBooking.objects.filter(hotel=hotel)
    print(f"Found {bookings.count()} bookings:")
    for booking in bookings:
        print(f"  - {booking.user.username}: {booking.start_date} to {booking.end_date} ({booking.status})")
    
    # Test 4: Test availability checking
    print(f"\n4. Testing availability checking...")
    from home.views import check_booking, get_calendar_events
    from django.test import RequestFactory
    
    # Create test dates
    today = date.today()
    test_start = today + timedelta(days=1)
    test_end = today + timedelta(days=3)
    
    is_available = check_booking(test_start, test_end, hotel.uid, hotel.room_count)
    print(f"Availability check for {test_start} to {test_end}: {'Available' if is_available else 'Not Available'}")
    
    # Test 5: Test calendar events
    print(f"\n5. Testing calendar events...")
    factory = RequestFactory()
    request = factory.get(f'/hotel-detail/{hotel.uid}/calendar-events/')
    
    try:
        response = get_calendar_events(request, hotel.uid)
        print(f"Calendar events response status: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            print(f"Calendar events: {len(data.get('events', []))} events")
        else:
            print(f"Error response: {response.content}")
    except Exception as e:
        print(f"Error testing calendar events: {e}")
    
    # Test 6: Create a test booking
    print(f"\n6. Testing booking creation...")
    try:
        user, created = User.objects.get_or_create(
            username='testuser',
            defaults={'email': 'test@example.com'}
        )
        if created:
            user.set_password('testpass')
            user.save()
            print("Created test user")
        
        if HotelBooking.objects.filter(hotel=hotel, user=user).count() == 0:
            booking = HotelBooking.objects.create(
                hotel=hotel,
                user=user,
                start_date=test_start,
                end_date=test_end,
                adults_count=2,
                children_count=0,
                babies_count=0,
                email='test@example.com',
                city='Test City',
                total_price=800,
                phone_number=9876543210,
                room_type='Non_Ac',
                status='confirmed'
            )
            print(f"Created test booking: {booking.uid}")
        else:
            print("Test booking already exists")
            
    except Exception as e:
        print(f"Error creating test booking: {e}")
    
    print(f"\n=== Test Summary ===")
    print(f"Hotel: {hotel.hotel_name}")
    print(f"Hotel UID: {hotel.uid}")
    print(f"Rooms: {RoomStatus.objects.filter(hotel=hotel).count()}")
    print(f"Bookings: {HotelBooking.objects.filter(hotel=hotel).count()}")
    print("\nYou can now test the booking system at:")
    print(f"http://127.0.0.1:8000/hotel-detail/{hotel.uid}/")

if __name__ == "__main__":
    test_booking_system()