#!/usr/bin/env python3
"""
Test script to check if Ollama is working properly
Run this before testing the Django AI chat integration
"""

import requests
import json

def test_ollama_connection():
    """Test basic connection to Ollama"""
    try:
        print("🔍 Testing Ollama connection...")

        # Test if Ollama is running
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            models = response.json().get('models', [])
            print(f"✅ Ollama is running. Available models: {[m['name'] for m in models]}")

            # Check if our model is available
            model_names = [m['name'] for m in models]
            if 'llama3.2:3b' in model_names:
                print("✅ llama3.2:3b model is available")
            else:
                print("❌ llama3.2:3b model not found. Run: ollama pull llama3.2:3b")
                return False
        else:
            print(f"❌ Ollama not responding (status: {response.status_code})")
            return False

    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to Ollama. Make sure it's running with: ollama serve")
        return False
    except Exception as e:
        print(f"❌ Error testing Ollama: {e}")
        return False

    return True

def test_ai_generation():
    """Test AI text generation"""
    try:
        print("\n🤖 Testing AI text generation...")

        payload = {
            "model": "llama3.2:3b",
            "prompt": "You are a hotel assistant. Say hello and mention check-in time.",
            "stream": False,
            "options": {
                "temperature": 0.7,
                "num_predict": 50
            }
        }

        response = requests.post("http://localhost:11434/api/generate", json=payload, timeout=30)

        if response.status_code == 200:
            result = response.json()
            ai_response = result.get('response', '').strip()
            print(f"✅ AI Response: {ai_response}")
            return True
        else:
            print(f"❌ AI generation failed (status: {response.status_code})")
            print(f"Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Error testing AI generation: {e}")
        return False

def main():
    print("🧪 Ollama AI Test Script")
    print("=" * 30)

    # Test connection
    if not test_ollama_connection():
        print("\n❌ Ollama setup incomplete. Please:")
        print("1. Install Ollama: curl -fsSL https://ollama.ai/install.sh | sh")
        print("2. Start Ollama: ollama serve")
        print("3. Download model: ollama pull llama3.2:3b")
        return

    # Test AI generation
    if test_ai_generation():
        print("\n🎉 Ollama is working perfectly!")
        print("The Django AI chat should now work in your hotel system.")
    else:
        print("\n❌ AI generation failed. Check Ollama logs for details.")

if __name__ == "__main__":
    main()