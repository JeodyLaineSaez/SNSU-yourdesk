# Hotel Reservation System (HRS) - Detailed Architecture

```mermaid
graph TB
    %% Client Layer
    subgraph "Client Layer"
        WEB[Web Browser<br/>Chrome/Firefox/Safari]
        MOBILE[Mobile Browser<br/>Responsive Design]
    end

    %% User Types
    subgraph "User Types"
        GUEST[👤 Guest User<br/>- Browse Hotels<br/>- Make Bookings<br/>- View Reservations<br/>- Submit Reviews]
        STAFF[👔 Staff User<br/>- Full System Access<br/>- Manage Everything<br/>- Generate Reports]
        HOUSEKEEPER[🧹 Housekeeper<br/>- Housekeeping Dashboard<br/>- Task Management<br/>- Room Status Updates]
    end

    %% Presentation Layer
    subgraph "Presentation Layer"
        subgraph "Django Templates"
            INDEX[index.html<br/>Hotel Listing]
            DETAIL[hotel_detail.html<br/>Booking Interface]
            RESERVATIONS[reservations.html<br/>Booking Management]
            DASHBOARD[housekeeping_dashboard.html<br/>Housekeeper Interface]
            MANAGEMENT[manage_*.html<br/>Admin Interfaces]
        end

        subgraph "Static Assets"
            CSS[CSS Files<br/>Bootstrap + Custom]
            JS[JavaScript<br/>jQuery + Custom Scripts]
            IMAGES[Hotel Images<br/>Room Photos<br/>Amenity Icons]
            FULLCALENDAR[FullCalendar.js<br/>Room Availability Calendar]
        end
    end

    %% Application Layer
    subgraph "Application Layer (Django 5.1.1)"
        subgraph "URL Configuration"
            MAIN_URL[HRS/urls.py<br/>Main Router]
            APP_URL[home/urls.py<br/>App Routes]
        end

        subgraph "View Functions (home/views.py)"
            AUTH_VIEWS[Authentication Views<br/>login_view, register_view<br/>logout_view]
            HOTEL_VIEWS[Hotel Views<br/>index, hotel_detail<br/>manage_hotels]
            BOOKING_VIEWS[Booking Views<br/>reservations, hotel_detail POST<br/>booking lifecycle actions]
            MANAGEMENT_VIEWS[Management Views<br/>manage_inventory, manage_users<br/>manage_maintenance, reports]
            API_VIEWS[API Endpoints<br/>room_availability_api<br/>ai_chat, check_availability]
        end

        subgraph "Business Logic Modules"
            BOOKING_LOGIC[Booking Logic<br/>check_booking()<br/>calculate_nights()<br/>payment processing]
            ROOM_LOGIC[Room Logic<br/>availability checking<br/>status transitions<br/>auto-housekeeping creation]
            INVENTORY_LOGIC[Inventory Logic<br/>stock management<br/>low-stock alerts<br/>category filtering]
            REPORT_LOGIC[Report Logic<br/>PDF generation<br/>Excel export<br/>data aggregation]
        end

        subgraph "Middleware"
            AUTH_MW[Django Auth Middleware<br/>Session Management]
            CSRF_MW[CSRF Protection<br/>Security Middleware]
            MSG_MW[Messages Framework<br/>User Notifications]
        end
    end

    %% Data Access Layer
    subgraph "Data Access Layer"
        subgraph "Django ORM Models (home/models.py)"
            USER_MODEL[Django User<br/>Built-in Auth]
            PROFILE_MODEL[UserProfile<br/>Role: guest/staff/housekeeper<br/>Phone, Address]
            HOTEL_MODEL[Hotel<br/>Name, Price, Description<br/>Place, Room Count]
            AMENITIES_MODEL[Amenities<br/>Amenity Types<br/>ManyToMany with Hotel]
            IMAGES_MODEL[hotelimages<br/>Hotel Photos<br/>File Upload]
            BOOKING_MODEL[HotelBooking<br/>Full Lifecycle<br/>Status: pending→confirmed→checked_in→completed<br/>Payment Tracking<br/>Assigned Room]
            ROOM_MODEL[RoomStatus<br/>Per-room tracking<br/>Status: available/occupied/dirty/maintenance<br/>Hotel relationship]
            HOUSEKEEPING_MODEL[HousekeepingSchedule<br/>Cleaning Tasks<br/>Assigned Staff<br/>Status Tracking]
            MAINTENANCE_MODEL[MaintenanceSchedule<br/>Repair Tasks<br/>Scheduled Dates<br/>Assigned Technicians]
            INVENTORY_MODEL[Inventory<br/>Per-room stock<br/>Categories, Units<br/>Min Stock Levels<br/>Supplier Tracking]
            RATE_MODEL[RoomRate<br/>Pricing per room type<br/>Standard/AC rates]
            REVIEW_MODEL[HotelReview<br/>User Reviews<br/>Rating 1-5 stars]
        end

        subgraph "Database Layer"
            SQLITE[(SQLite 3<br/>db.sqlite3<br/>Development DB)]
            MIGRATIONS[Django Migrations<br/>Schema Evolution<br/>0019 total migrations]
        end
    end

    %% External Integrations
    subgraph "External Services"
        subgraph "Communication"
            GMAIL_SMTP[Gmail SMTP Server<br/>smtp.gmail.com:587<br/>TLS Encrypted<br/>Booking Notifications<br/>Manager Alerts]
        end

        subgraph "AI Services"
            OLLAMA_SERVER[Ollama Server<br/>localhost:11434<br/>Llama 3.2 3B Model<br/>Context-aware responses<br/>Hotel assistant persona]
        end

        subgraph "Report Generation"
            REPORTLAB[ReportLab Library<br/>PDF Generation<br/>Professional Reports<br/>Booking Confirmations]
            OPENPYXL[OpenPyXL Library<br/>Excel Export<br/>.xlsx Reports<br/>Data Analysis]
        end
    end

    %% Infrastructure & Deployment
    subgraph "Infrastructure"
        subgraph "Web Server"
            DJANGO_DEV[Django Dev Server<br/>manage.py runserver<br/>Debug Mode: True]
            WSGI[WSGI Server<br/>Production Ready<br/>Gunicorn/uWSGI]
        end

        subgraph "Runtime Environment"
            PYTHON[Python 3.x<br/>Django 5.1.1<br/>Dependencies in requirements.txt]
            LINUX_OS[Linux OS<br/>Ubuntu/Debian<br/>File System Access]
        end

        subgraph "File Storage"
            MEDIA_ROOT[Media Root<br/>public/static/<br/>Uploaded Images<br/>Hotel Photos]
            STATIC_ROOT[Static Root<br/>staticfiles/<br/>Collected Static Files<br/>CSS/JS Cache]
        end
    end

    %% Data Flow Connections
    WEB --> GUEST
    MOBILE --> GUEST
    WEB --> STAFF
    MOBILE --> STAFF
    WEB --> HOUSEKEEPER

    GUEST --> INDEX
    STAFF --> MANAGEMENT
    HOUSEKEEPER --> DASHBOARD

    INDEX --> MAIN_URL
    DETAIL --> MAIN_URL
    RESERVATIONS --> MAIN_URL
    DASHBOARD --> MAIN_URL
    MANAGEMENT --> MAIN_URL

    MAIN_URL --> APP_URL
    APP_URL --> AUTH_VIEWS
    APP_URL --> HOTEL_VIEWS
    APP_URL --> BOOKING_VIEWS
    APP_URL --> MANAGEMENT_VIEWS
    APP_URL --> API_VIEWS

    AUTH_VIEWS --> AUTH_MW
    BOOKING_VIEWS --> BOOKING_LOGIC
    MANAGEMENT_VIEWS --> INVENTORY_LOGIC
    MANAGEMENT_VIEWS --> REPORT_LOGIC
    API_VIEWS --> ROOM_LOGIC

    BOOKING_LOGIC --> BOOKING_MODEL
    ROOM_LOGIC --> ROOM_MODEL
    INVENTORY_LOGIC --> INVENTORY_MODEL
    REPORT_LOGIC --> REPORTLAB
    REPORT_LOGIC --> OPENPYXL

    AUTH_VIEWS --> USER_MODEL
    HOTEL_VIEWS --> HOTEL_MODEL
    BOOKING_VIEWS --> BOOKING_MODEL
    MANAGEMENT_VIEWS --> PROFILE_MODEL
    MANAGEMENT_VIEWS --> ROOM_MODEL
    MANAGEMENT_VIEWS --> HOUSEKEEPING_MODEL
    MANAGEMENT_VIEWS --> MAINTENANCE_MODEL

    USER_MODEL --> SQLITE
    PROFILE_MODEL --> SQLITE
    HOTEL_MODEL --> SQLITE
    BOOKING_MODEL --> SQLITE
    ROOM_MODEL --> SQLITE
    HOUSEKEEPING_MODEL --> SQLITE
    MAINTENANCE_MODEL --> SQLITE
    INVENTORY_MODEL --> SQLITE
    RATE_MODEL --> SQLITE
    REVIEW_MODEL --> SQLITE

    BOOKING_VIEWS --> GMAIL_SMTP
    API_VIEWS --> OLLAMA_SERVER

    DJANGO_DEV --> PYTHON
    WSGI --> PYTHON
    PYTHON --> LINUX_OS

    IMAGES_MODEL --> MEDIA_ROOT
    CSS --> STATIC_ROOT
    JS --> STATIC_ROOT

    %% Styling
    classDef clientClass fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    classDef userClass fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    classDef presentationClass fill:#e8f5e8,stroke:#388e3c,stroke-width:2px
    classDef applicationClass fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    classDef dataClass fill:#fce4ec,stroke:#c2185b,stroke-width:2px
    classDef externalClass fill:#f5f5f5,stroke:#616161,stroke-width:2px
    classDef infraClass fill:#e0f2f1,stroke:#00695c,stroke-width:2px

    class WEB,MOBILE clientClass
    class GUEST,STAFF,HOUSEKEEPER userClass
    class INDEX,DETAIL,RESERVATIONS,DASHBOARD,MANAGEMENT,CSS,JS,IMAGES,FULLCALENDAR presentationClass
    class MAIN_URL,APP_URL,AUTH_VIEWS,HOTEL_VIEWS,BOOKING_VIEWS,MANAGEMENT_VIEWS,API_VIEWS,BOOKING_LOGIC,ROOM_LOGIC,INVENTORY_LOGIC,REPORT_LOGIC,AUTH_MW,CSRF_MW,MSG_MW applicationClass
    class USER_MODEL,PROFILE_MODEL,HOTEL_MODEL,AMENITIES_MODEL,IMAGES_MODEL,BOOKING_MODEL,ROOM_MODEL,HOUSEKEEPING_MODEL,MAINTENANCE_MODEL,INVENTORY_MODEL,RATE_MODEL,REVIEW_MODEL,SQLITE,MIGRATIONS dataClass
    class GMAIL_SMTP,OLLAMA_SERVER,REPORTLAB,OPENPYXL externalClass
    class DJANGO_DEV,WSGI,PYTHON,LINUX_OS,MEDIA_ROOT,STATIC_ROOT infraClass
```

## Architecture Legend

### 🎯 **Key Workflows**

**Guest Booking Flow:**

1. Browse hotels → Check availability → Make booking → Email confirmation → Payment → Check-in → Stay → Check-out → Review

**Staff Management Flow:**

1. Login → Dashboard → Manage bookings/rooms/inventory → Generate reports → Handle maintenance requests

**Housekeeping Flow:**

1. Login → View assigned tasks → Update room status → Complete cleaning → Mark task done

### 🔐 **Security Features**

- Django authentication with session management
- CSRF protection on all forms
- Role-based access control (RBAC)
- Secure password hashing
- Email verification for bookings

### 📊 **Database Relationships**

- **UserProfile** → **User** (OneToOne)
- **HotelBooking** → **Hotel**, **User**, **RoomStatus**
- **RoomStatus** → **Hotel**
- **HousekeepingSchedule** → **Hotel**, **RoomStatus**, **User**
- **MaintenanceSchedule** → **RoomStatus**, **User**
- **Inventory** → **RoomStatus**
- **RoomRate** → **Hotel**
- **HotelReview** → **Hotel**, **User**
- **hotelimages** → **Hotel**
- **Hotel** → **Amenities** (ManyToMany)

### 🔄 **Automated Processes**

- **Post-checkout housekeeping**: Auto-creates cleaning tasks
- **Room status transitions**: Automatic status updates during booking lifecycle
- **Low-stock alerts**: Inventory monitoring with notifications
- **Email notifications**: Automated booking confirmations and updates

### 📈 **Scalability Considerations**

- SQLite suitable for development/small deployments
- Django ORM allows easy migration to PostgreSQL/MySQL
- Modular architecture supports microservices conversion
- External services (Ollama, Email) can be made configurable

### 🚀 **Deployment Architecture**

- **Development**: Django dev server + SQLite
- **Production**: WSGI server (Gunicorn) + PostgreSQL + Nginx
- **Static Files**: Collected and served by web server
- **Media Files**: User-uploaded content with proper permissions
