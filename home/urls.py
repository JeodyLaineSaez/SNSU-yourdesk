from django.contrib import admin
from django.urls import path,include
from home import views
from django.conf.urls.static import static
from django.conf import settings
from django.contrib.staticfiles.urls import staticfiles_urlpatterns

urlpatterns = [
    path('register',views.register_view,name="register" ),

    path('hotel-detail/<uid>/', views.hotel_detail, name='hotel_detail'),
    path('hotel-detail/<uid>/check-availability/', views.check_availability, name='check_availability'),
    path('api/room-availability/', views.room_availability_api, name='room_availability_api'),
    path('api/staff-create-booking/', views.staff_create_booking, name='staff_create_booking'),
    path('api/user-bookings-calendar/', views.user_bookings_calendar_api, name='user_bookings_calendar_api'),
    path('api/booking-details/<str:booking_uid>/', views.booking_details_api, name='booking_details_api'),
    path('login',views.login_view,name="login" ),
    path('logout',views.logout_view,name="logout" ),
    path('',views.index,name="index" ),
    path('reservation/',views.reservations,name="reservation" ),

    # Booking action URLs
    path('cancel-booking/', views.cancel_booking, name='cancel_booking'),
    path('payment/<str:booking_uid>/', views.payment, name='payment'),
    path('confirm-booking/<str:booking_uid>/', views.confirm_booking, name='confirm_booking'),
    path('check-in-booking/<str:booking_uid>/', views.check_in_booking, name='check_in_booking'),
    path('check-out-booking/<str:booking_uid>/', views.check_out_booking, name='check_out_booking'),
    path('complete-booking/<str:booking_uid>/', views.complete_booking, name='complete_booking'),
    path('mark-no-show/<str:booking_uid>/', views.mark_no_show, name='mark_no_show'),
    path('mark-overstay/<str:booking_uid>/', views.mark_overstay, name='mark_overstay'),
    path('modify-booking/<str:booking_uid>/', views.modify_booking, name='modify_booking'),
    path('booking-details/<str:booking_uid>/', views.view_booking_details, name='view_booking_details'),
    path('print-booking/<str:booking_uid>/', views.print_booking, name='print_booking'),

    # Management URLs

    # Management URLs
    path('manage-maintenance/', views.manage_maintenance, name='manage_maintenance'),
    path('update-maintenance-status/', views.update_maintenance_status, name='update_maintenance_status'),
    path('manage-housekeeping/', views.manage_housekeeping, name='manage_housekeeping'),
    path('update-housekeeping-status/', views.update_housekeeping_status, name='update_housekeeping_status'),
    path('update-room-status/', views.update_room_status, name='update_room_status'),
    path('housekeeping-dashboard/', views.housekeeping_dashboard, name='housekeeping_dashboard'),
    path('manage-inventory/', views.manage_inventory, name='manage_inventory'),
    path('manage-hotels/', views.manage_hotels, name='manage_hotels'),
    path('manage-room-rates/', views.manage_room_rates, name='manage_room_rates'),
    path('view-room-rates/', views.view_room_rates, name='view_room_rates'),
    path('manage-users/', views.manage_users, name='manage_users'),
    path('reports/', views.reports, name='reports'),
    path('ai-chat/', views.ai_chat, name='ai_chat'),

]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL,
                          document_root = settings.MEDIA_ROOT)
    
urlpatterns += staticfiles_urlpatterns()