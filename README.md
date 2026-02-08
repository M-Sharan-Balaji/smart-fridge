# Smart Fridge Vision Kiosk

A computer vision-based smart fridge system that tracks items using background subtraction, visual fingerprinting, and user codes.

## Features

- **Handheld item detection**: Items presented to camera inside a capture zone
- **Background subtraction**: Real-time background subtraction with contour detection
- **Category classification**: Automatic categorization (bottle / carton_box / container / other)
- **Visual fingerprinting**: Center-crop dHash + HSV histogram for item identification
- **Sticker code system**: User writes code on a label (no QR required)
- **Deposit/Retrieve flows**: Complete item management workflows
- **Security**: Door open/close "arming" + alert if item removed without verification

## Setup (Windows PowerShell)

```powershell
# Create virtual environment
python -m venv .venv

# Set execution policy (if needed)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Install dependencies
python -m pip install -U pip
python -m pip install -r requirements.txt
```

## Running the Application

```powershell
# Seed initial users
python scripts/seed_users.py

# Start the application
python app/main.py
```

## Quick Vision Test

```powershell
python scripts/vision_smoketest.py
```

## Demo Tips

For best reliability during demos:
- Put a plain matte card behind the capture zone if possible
- Keep camera fixed in position
- Hold item centered in the box and stay still for 1–2 seconds

## Project Structure

```
smart-fridge/
├── app/           # Main application logic
├── db/            # Database schema and repository
├── ui/            # User interface (Tkinter)
├── vision/        # Computer vision modules
├── scripts/        # Utility scripts
└── data/          # Data storage (database, captures, settings)
```

## Requirements

See `requirements.txt` for Python dependencies.
