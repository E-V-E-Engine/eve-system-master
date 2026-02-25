"""
Simple Gemini API Tester for E.V.E. System
Run this directly in terminal to test Gemini API
"""

from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

def test_gemini():
    """Test Gemini API with a simple prompt"""
    
    # Get API key from environment
    api_key = os.getenv("GEMINI_API_KEY")
    
    if not api_key:
        print("❌ No GEMINI_API_KEY found in .env file!")
        return
    
    print("="*60)
    print("🧪 GEMINI API TESTER")
    print("="*60)
    print(f"✅ API Key loaded: {api_key[:20]}...")
    print()
    
    try:
        import google.generativeai as genai
        
        # Configure Gemini
        genai.configure(api_key=api_key)
        
        # Get available models
        print("📋 Available Models:")
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                print(f"   - {m.name}")
        print()
        
        # Create model instance
        model = genai.GenerativeModel('gemini-2.0-flash')
        print(f"🤖 Using model: gemini-2.0-flash")
        print()
        
        # Test prompt
        print("💬 Sending test prompt: 'Hello! Can you help me with coding?'")
        print()
        
        response = model.generate_content('Hello! Can you help me with coding?')
        
        print("="*60)
        print("📨 RESPONSE:")
        print("="*60)
        print(response.text)
        print()
        print("="*60)
        print("✅ Test completed successfully!")
        print("="*60)
        
    except ImportError:
        print("❌ google-generativeai package not installed!")
        print("📦 Install it with: pip install google-generativeai")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        print()
        print("Possible issues:")
        print("- Invalid API key")
        print("- API key doesn't have Gemini access")
        print("- Network connectivity issues")
        print("- API quota exceeded")


def interactive_mode():
    """Interactive testing mode"""
    
    api_key = os.getenv("GEMINI_API_KEY")
    
    if not api_key:
        print("❌ No GEMINI_API_KEY found in .env file!")
        return
    
    try:
        import google.generativeai as genai
        
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-2.0-flash')
        
        print("="*60)
        print("💬 GEMINI INTERACTIVE MODE")
        print("="*60)
        print("Type your questions below. Type 'exit' or 'quit' to stop.")
        print()
        
        while True:
            user_input = input("You: ").strip()
            
            if user_input.lower() in ['exit', 'quit', 'q']:
                print("\n👋 Goodbye!")
                break
            
            if not user_input:
                continue
            
            try:
                print("\n🤖 Gemini: ", end="", flush=True)
                response = model.generate_content(user_input)
                print(response.text)
                print()
                
            except Exception as e:
                print(f"\n❌ Error: {e}\n")
    
    except ImportError:
        print("❌ google-generativeai package not installed!")
        print("📦 Install it with: pip install google-generativeai")
        
    except Exception as e:
        print(f"❌ Setup error: {e}")


if __name__ == "__main__":
    import sys
    
    print()
    print("╔" + "="*58 + "╗")
    print("║" + " "*10 + "GEMINI API TESTER FOR E.V.E. SYSTEM" + " "*12 + "║")
    print("╚" + "="*58 + "╝")
    print()
    
    if len(sys.argv) > 1 and sys.argv[1] == "--interactive":
        interactive_mode()
    else:
        test_gemini()
        print()
        print("💡 Tip: Run with --interactive flag for interactive mode:")
        print("   python test_gemini.py --interactive")
        print()
