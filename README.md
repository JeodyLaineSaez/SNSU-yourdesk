# Hotel Reservation System (HRS)

A comprehensive Django-based hotel management system designed to streamline hotel operations, guest services, and administrative tasks. Built with modern web technologies and AI integration for enhanced user experience.

## 🚀 Features

### Core Functionality
- **User Management**: Role-based access control (Staff, Housekeeper, Guest)
- **Hotel Management**: Multi-hotel support with dynamic pricing
- **Room Management**: Real-time room status tracking and availability
- **Booking System**: Complete reservation lifecycle management
- **Payment Processing**: Integrated payment handling with receipt generation
- **Inventory Management**: Comprehensive stock tracking and alerts
- **Housekeeping**: Task assignment and status monitoring
- **Maintenance**: Scheduled maintenance tracking and management
- **Reports**: Advanced reporting with PDF export capabilities
- **AI Assistant**: Integrated Ollama-powered chat support

### Advanced Features
- **Real-time Availability**: Dynamic room availability checking
- **PDF Generation**: Automated receipt and report generation
- **Email Notifications**: Automated booking confirmations
- **Low Stock Alerts**: Proactive inventory management
- **Calendar Integration**: FullCalendar-powered scheduling
- **Responsive Design**: Mobile-friendly Bootstrap interface

## 🛠️ Technology Stack

### Backend
- **Django 5.1.1**: High-level Python web framework
- **Python 3.x**: Core programming language
- **SQLite**: Database (development) / PostgreSQL (production)

### Frontend
- **HTML5/CSS3**: Semantic markup and styling
- **Bootstrap 5**: Responsive UI framework
- **JavaScript**: Dynamic interactions
- **FullCalendar**: Calendar integration
- **Font Awesome**: Icon library

### Libraries & Tools
- **ReportLab**: PDF generation
- **OpenPyXL**: Excel report generation
- **Pillow**: Image processing
- **Requests**: HTTP client for API integrations
- **Django REST Framework**: API development (future enhancement)

### AI Integration
- **Ollama**: Local AI model serving
- **Llama 3.2 3B**: AI language model for chat assistance

## 📋 Prerequisites

Before running this application, ensure you have the following installed:

- **Python 3.8+**
- **pip** (Python package manager)
- **Git**
- **SQLite** (comes with Python) or PostgreSQL
- **Ollama** (for AI chat features)

### Optional but Recommended
- **Virtualenv** or **venv** for isolated environment
- **Git Bash** or similar terminal on Windows

## 🚀 Installation & Setup

### 1. Clone the Repository
```bash
git clone <repository-url>
cd hotel-reservation-system
```

### 2. Create Virtual Environment
```bash
# On Windows
python -m venv venv
venv\Scripts\activate

# On macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Database Setup
```bash
# Run migrations
python manage.py makemigrations
python manage.py migrate

# Create superuser (optional)
python manage.py createsuperuser
```

### 5. Setup AI Chat (Optional)
```bash
# Install Ollama
# Visit: https://ollama.ai/download

# Pull the required model
ollama pull llama3.2:3b

# Start Ollama service
ollama serve
```

### 6. Run Development Server
```bash
python manage.py runserver
```

Visit `http://127.0.0.1:8000` in your browser.

## 📁 Project Structure

```
hotel-reservation-system/
├── HRS/                    # Django project settings
│   ├── __init__.py
│   ├── settings.py        # Project configuration
│   ├── urls.py            # Main URL routing
│   ├── wsgi.py
│   └── asgi.py
├── home/                   # Main application
│   ├── migrations/        # Database migrations
│   ├── models.py          # Data models
│   ├── views.py           # Business logic
│   ├── urls.py            # App URL routing
│   ├── forms.py           # Django forms
│   ├── admin.py           # Admin interface
│   ├── apps.py
│   └── tests.py
├── templates/             # HTML templates
│   ├── layouts/          # Base templates
│   ├── components/       # Reusable components
│   └── *.html           # Page templates
├── public/               # Static files
│   ├── static/
│   │   ├── css/
│   │   ├── js/
│   │   ├── images/
│   │   └── hotels/
├── db.sqlite3            # SQLite database
├── manage.py             # Django management script
├── requirements.txt      # Python dependencies
├── README.md             # This file
└── setup_ollama.sh       # AI setup script
```

## 🔧 Configuration

### Environment Variables
Create a `.env` file in the project root:

```env
DEBUG=True
SECRET_KEY=your-secret-key-here
DATABASE_URL=sqlite:///db.sqlite3
OLLAMA_URL=http://localhost:11434
```

### Django Settings
Key configuration in `HRS/settings.py`:

- **Database**: SQLite for development, PostgreSQL for production
- **Static Files**: Served via Django in development
- **Email**: SMTP configuration for notifications
- **Security**: CSRF protection, secure cookies

## 👥 User Roles & Permissions

### 1. Guest
- Browse hotels and availability
- Make reservations
- View booking history
- Access AI chat support
- Print booking confirmations

### 2. Housekeeper
- View assigned rooms
- Update room status
- Manage housekeeping tasks
- Access inventory (limited)

### 3. Staff (Administrator)
- Full system access
- User management
- Hotel and room configuration
- Financial reporting
- Inventory management
- Maintenance scheduling

## 📊 Key Features Explained

### Booking Management
- **Real-time Availability**: AJAX-powered availability checking
- **Dynamic Pricing**: Room type-based pricing with surcharges
- **Payment Processing**: Cash and GCash payment methods
- **Receipt Generation**: PDF receipts with payment details
- **Status Tracking**: Complete booking lifecycle management

### Inventory System
- **Multi-category Support**: Room services, food supplies, toiletries, etc.
- **Stock Alerts**: Automatic low stock notifications
- **Supplier Tracking**: Supplier information and ordering dates
- **Expiry Management**: Expiry date tracking for perishable items
- **Status Management**: Available, In Use, Out of Stock tracking

### AI Integration
- **Contextual Responses**: Role-based AI assistance
- **Local Processing**: Privacy-focused local AI model
- **Multi-language Support**: Natural language processing
- **Hotel Knowledge**: Trained on hotel operations and policies

## 🔍 API Endpoints

### Core Endpoints
- `/` - Homepage with hotel listings
- `/login/` - User authentication
- `/register/` - Guest registration
- `/reservation/` - Booking management dashboard
- `/hotel-detail/<uid>/` - Individual hotel pages
- `/payment/<booking_uid>/` - Payment processing
- `/print-booking/<booking_uid>/` - PDF receipt generation

### Management Endpoints
- `/manage-hotels/` - Hotel administration
- `/manage-users/` - User management
- `/manage-inventory/` - Inventory control
- `/manage-housekeeping/` - Housekeeping tasks
- `/manage-maintenance/` - Maintenance scheduling
- `/reports/` - Report generation

### AJAX Endpoints
- `/api/room-availability/` - Real-time availability data
- `/ai-chat/` - AI assistant integration

## 🧪 Testing

### Running Tests
```bash
# Run all tests
python manage.py test

# Run specific app tests
python manage.py test home

# Run with coverage
coverage run manage.py test
coverage report
```

### Manual Testing Checklist
- [ ] User registration and login
- [ ] Hotel browsing and booking
- [ ] Payment processing and receipt generation
- [ ] Inventory management operations
- [ ] Housekeeping task management
- [ ] Report generation and export
- [ ] AI chat functionality

## 🚀 Deployment

### Production Setup
1. **Database**: Switch to PostgreSQL
2. **Static Files**: Configure CDN or cloud storage
3. **Email**: Setup SMTP server
4. **Security**: Enable HTTPS, configure firewall
5. **Monitoring**: Setup logging and error tracking

### Docker Deployment (Recommended)
```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["gunicorn", "HRS.wsgi:application", "--bind", "0.0.0.0:8000"]
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Guidelines
- Follow PEP 8 style guidelines
- Write comprehensive tests
- Update documentation
- Ensure responsive design
- Test across different browsers

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support & Troubleshooting

### Common Issues

**AI Chat Not Working**
```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Restart Ollama service
ollama serve
```

**PDF Generation Issues**
- Ensure ReportLab is installed: `pip install reportlab`
- Check file permissions for PDF generation

**Database Issues**
```bash
# Reset database
python manage.py flush
python manage.py migrate
```

### Getting Help
- Check the [Issues](../../issues) page
- Review the [Wiki](../../wiki) for detailed guides
- Contact the development team

## 🔄 Recent Updates

### Version 2.0.0
- ✅ Enhanced inventory management with supplier tracking
- ✅ Improved payment processing with detailed receipts
- ✅ AI chat integration with Ollama
- ✅ Advanced reporting with PDF/Excel export
- ✅ Responsive design improvements
- ✅ Role-based access control enhancements

### Version 1.5.0
- ✅ Real-time room availability
- ✅ Housekeeping task management
- ✅ Maintenance scheduling system
- ✅ Email notification system
- ✅ Low stock alert system

## 🙏 Acknowledgments

- **Django Community** - For the excellent web framework
- **Bootstrap Team** - For the responsive UI framework
- **Ollama** - For making local AI accessible
- **ReportLab** - For PDF generation capabilities
- **FullCalendar** - For calendar integration

---

**Built with ❤️ for efficient hotel management**

For more information, visit the [project documentation](docs/) or contact the development team.