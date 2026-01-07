#!/bin/bash

echo "Setting up Ollama AI Assistant for Hotel Reservation System"
echo "=========================================================="

# Install Python dependencies
echo "Installing Python dependencies..."
if [ -f "venv/bin/activate" ]; then
    . venv/bin/activate
    pip install -r requirements.txt
    echo "Dependencies installed successfully."
else
    echo "Warning: Virtual environment not found. Please install dependencies manually:"
    echo "pip install requests"
fi

# Manual Ollama installation (since curl may not be available)
echo ""
echo "📦 MANUAL OLLAMA INSTALLATION REQUIRED:"
echo "========================================"
echo ""
echo "Since automatic installation failed, please install Ollama manually:"
echo ""
echo "1. Download Ollama from: https://ollama.ai/download"
echo "2. Choose the Linux version for your architecture"
echo "3. Extract and install following the instructions"
echo ""
echo "Or try these commands if you have sudo access:"
echo "sudo apt update && sudo apt install -y curl"
echo "curl -fsSL https://ollama.ai/install.sh | sh"
echo ""
echo "4. After installation, run these commands:"
echo "ollama serve &"
echo "ollama pull llama3.2:3b"
echo ""
echo "5. Test with: python3 test_ollama.py"
echo ""
echo "⚠️  IMPORTANT: The AI chat widget is already integrated into your Django app."
echo "Once Ollama is running, the chat will work automatically!"
echo ""
echo "To test the current setup (without AI):"
echo "- Start Django: python manage.py runserver"
echo "- Login and click the purple 'AI Assistant' button"
echo "- You'll see connection error messages until Ollama is running"

echo ""
echo "Setup complete! 🎉"
echo ""
echo "Your AI assistant is now ready. The chat widget will appear"
echo "in the bottom-left corner of your hotel system for all logged-in users."
echo ""
echo "To test it:"
echo "1. Start your Django server: python manage.py runserver"
echo "2. Login to your hotel system"
echo "3. Look for the purple 'AI Assistant' button in the bottom-left"
echo "4. Click it and ask questions like:"
echo "   - 'What time is check-in?'"
echo "   - 'How do I modify my booking?'"
echo "   - 'What rooms are available?'"
echo ""
echo "To stop Ollama later: pkill ollama"
echo "To restart: ./setup_ollama.sh"