# Hotel Reservation System - User Accounts

## Issues Fixed

1. **Login Form Issue**: Fixed the login template to properly bind with Django's AuthenticationForm
2. **Missing User Profiles**: Created UserProfile entries for all existing users
3. **Inactive Accounts**: Activated all user accounts that were previously set as inactive
4. **Role-Based Access**: Set up proper roles for staff and administrative accounts

## Available User Accounts

### Staff Accounts (Full Management Access)
These accounts have access to all management features including maintenance, inventory, and room rates:

- **Username**: `admin`
  - **Password**: *(use existing password)*
  - **Role**: Staff
  - **Access**: Full management privileges

- **Username**: `staff1`
  - **Password**: `staff123`
  - **Role**: Staff
  - **Access**: Full management privileges

### Housekeeper Accounts (Limited Access)
These accounts have access to maintenance and room status updates:

- **Username**: `housekeeper1`
  - **Password**: `house123`
  - **Role**: Housekeeper
  - **Access**: Maintenance and room status management

### Guest Accounts (Regular Users)
These accounts can browse hotels, make bookings, and write reviews:

- **Username**: `onkar`, `ram123`, `abc`, `swapnil`, `dupuw`, `nothing`, `Aryan`, `dirk`, `user`, `biboy`, `testuser`
  - **Role**: Guest
  - **Access**: Booking and review features only

## Testing the Login

You can now log in with any of the above credentials. For example:

1. Go to `/login`
2. Enter username: `staff1`
3. Enter password: `staff123`
4. Click Login

The staff account will have access to the "Manage" dropdown menu with options for:
- Manage Maintenance
- Update Room Status
- Manage Inventory
- Manage Room Rates

## Creating New Staff Accounts

To create new staff or housekeeper accounts, you can:

1. Use the Django admin panel at `/admin`
2. Or run the setup script again with different usernames
3. Or use Django shell to create users with specific roles

## Role Definitions

- **staff**: Full access to all management features
- **housekeeper**: Access to maintenance schedules and room status updates
- **guest**: Regular user access (bookings and reviews)