"""
Gemini Worker for E.V.E. System
Specializes in: General-purpose AI tasks using Google's Gemini API
"""

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())

import os
import time
from worker_base import BaseWorker
from document_parser import process_uploaded_files


class GeminiWorker(BaseWorker):
    def __init__(self):
        super().__init__(
            worker_id="Worker-Gemini",
            specialization="gemini",
            port=5004
        )
        
        # Get Gemini API key
        self.api_key = os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            print("❌ No GEMINI_API_KEY found! Gemini worker will not function.")
            raise ValueError("Missing GEMINI_API_KEY")
        
        # Initialize Gemini
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            # Use gemini-2.0-flash (stable model)
            self.model = genai.GenerativeModel('gemini-2.0-flash')
            print(f"✅ Gemini API initialized (model: gemini-2.0-flash)")
            print(f"   🌟 Using Google's Gemini 2.0 Flash")
        except ImportError:
            print("❌ google-generativeai package not installed!")
            print("📦 Install it with: pip install google-generativeai")
            raise
        except Exception as e:
            print(f"❌ Failed to initialize Gemini: {e}")
            raise
    
    async def execute_task(self, prompt: str, files: list = None):
        """Execute task using Gemini API"""
        print(f"\n{'='*60}")
        print(f"🌟 GEMINI TASK RECEIVED")
        print(f"{'='*60}")
        print(f"Prompt: {prompt[:200]}...")
        
        start_time = time.time()
        
        # Process uploaded files if any
        file_content = ""
        if files:
            print(f"\n📎 Received {len(files)} file(s) - parsing...")
            file_content = process_uploaded_files(files)
        
        # Add file content to prompt if available
        full_prompt = prompt
        if file_content:
            full_prompt = f"{prompt}\n\n{file_content}"
        
        try:
            # Generate response using Gemini
            response = self.model.generate_content(full_prompt)
            result = response.text
            
            execution_time = time.time() - start_time
            print(f"✅ Gemini task completed in {execution_time:.2f}s")
            
            return {
                "result": result,
                "success": True,
                "execution_time": execution_time,
                "task_type": "gemini"
            }
            
        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = str(e)
            print(f"❌ Gemini task failed: {error_msg}")
            
            return {
                "result": f"❌ **Gemini Task Failed**\n\nError: {error_msg}\n\nPlease try again.",
                "success": False,
                "execution_time": execution_time,
                "task_type": "gemini"
            }


if __name__ == "__main__":
    worker = GeminiWorker()
    worker.start()  # Use BaseWorker's start method (handles registration + heartbeat)
