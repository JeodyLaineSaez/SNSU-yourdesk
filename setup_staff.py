from django.contrib.auth.models import User
from home.models import UserProfile

# Update admin role to staff
try:
    admin_user = User.objects.get(username='admin')
    admin_profile = admin_user.userprofile
    admin_profile.role = 'staff'
    admin_profile.save()
    print(f'✓ Updated admin role to: {admin_profile.role}')
except User.DoesNotExist:
    print('✗ Admin user not found')

# Create staff1 user
staff_user, created = User.objects.get_or_create(
    username='staff1',
    defaults={'email': 'staff@example.com'}
)
if created:
    staff_user.set_password('staff123')
    staff_user.save()
    print('✓ Created staff1 user with password: staff123')
else:
    print('✓ staff1 user already exists')

# Ensure staff1 has staff role
staff_profile, _ = UserProfile.objects.get_or_create(user=staff_user)
staff_profile.role = 'staff'
staff_profile.save()
print(f'✓ Set staff1 role to: {staff_profile.role}')

# Create housekeeper user
housekeeper_user, created = User.objects.get_or_create(
    username='housekeeper1',
    defaults={'email': 'housekeeper@example.com'}
)
if created:
    housekeeper_user.set_password('house123')
    housekeeper_user.save()
    print('✓ Created housekeeper1 user with password: house123')
else:
    print('✓ housekeeper1 user already exists')

# Ensure housekeeper1 has housekeeper role
housekeeper_profile, _ = UserProfile.objects.get_or_create(user=housekeeper_user)
housekeeper_profile.role = 'housekeeper'
housekeeper_profile.save()
print(f'✓ Set housekeeper1 role to: {housekeeper_profile.role}')

print('\n=== Summary ===')
profiles = UserProfile.objects.all()
for profile in profiles:
    print(f'User: {profile.user.username:15} | Role: {profile.role:12} | Active: {profile.user.is_active}')