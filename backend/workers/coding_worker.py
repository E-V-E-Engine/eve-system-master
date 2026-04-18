"""
Coding Worker for E.V.E. System - WITH FULL DOCUMENT PARSING
Specializes in: Programming, debugging, code generation, algorithms
Can read and process uploaded code files, documents, etc!
"""

from dotenv import load_dotenv, find_dotenv
load_dotenv(find_dotenv())

import os
import sys
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
import time
import requests
import base64
from worker_base import BaseWorker

from document_parser import process_uploaded_files  # Import our new parser!
from openai import OpenAI



# Keywords that indicate an image generation task
IMAGE_KEYWORDS = [
    "generate image", "create image", "draw", "picture of", "image of",
    "generate a image", "create a image", "make image", "make a image",
    "illustration", "visualize", "sketch", "render image", "photo of",
    "generate picture", "create picture", "artwork", "design image",
    "generate an image", "create an image", "make an image", "an image of",
    "image showing", "picture showing", "photo showing",
    # Abbreviations
    "generate img", "create img", "make img", "img of",
    "generate pic", "create pic", "make pic", "pic of",
    "generate photo", "make photo"
]

class CodingWorker(BaseWorker):
    def __init__(self):
        super().__init__(
            worker_id="Worker-Coding",
            specialization="coding",
            port=5001
        )
        # Ollama Cloud (kimi-k2.5:cloud) primary, Groq fallback, NVIDIA fallback
        self.ollama_api_key = os.getenv("OLLAMA_API_KEY")
        self.ollama_model = "kimi-k2.5:cloud"
        self.ollama_client = None
        try:
            from ollama import Client as _OllamaClient
            if self.ollama_api_key:
                self.ollama_client = _OllamaClient(timeout=180)
                print(f"✅ Ollama Cloud API ready (model: {self.ollama_model})")
                print(f"   🔑 OLLAMA_API_KEY configured")
            else:
                print("⚠️  No OLLAMA_API_KEY found. Ollama Cloud disabled.")
        except ImportError:
            print("⚠️  Ollama Python package not installed. Run: pip install ollama")
        except Exception as e:
            print(f"⚠️  Ollama Cloud init failed: {e}")

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            print("❌ No GROQ_API_KEY found! Coding worker will not function.")
            raise ValueError("Missing GROQ_API_KEY")
        from groq import Groq
        self.client = Groq(api_key=api_key)
        self.model = "llama-3.3-70b-versatile"
        self.api_provider = "groq"
        print(f"✅ Groq API initialized (model: {self.model})")
        print(f"   ⚡ Using Groq Llama 3.3 70B (100% FREE, NO MONTHLY CAPS)")

        self.nvidia_api_key = os.getenv("NVIDIA_API_KEY")
        if not self.nvidia_api_key:
            print("❌ No NVIDIA_API_KEY found! NVIDIA fallback will not function.")
        else:
            self.nvidia_base_url = "https://integrate.api.nvidia.com/v1"
            self.nvidia_model = "moonshotai/kimi-k2-instruct-0905"
            self.nvidia_client = OpenAI(base_url=self.nvidia_base_url, api_key=self.nvidia_api_key)
            print(f"✅ NVIDIA fallback initialized (model: {self.nvidia_model})")
        self.image_model = "flux"
        self.pollinations_api_key = os.getenv("POLLINATIONS_API_KEY")
        if self.pollinations_api_key:
            print(f"🎨 Image generation enabled (Pollinations: {self.image_model}) [Authenticated]")
        else:
            print(f"⚠️  POLLINATIONS_API_KEY not found! Image generation may fail.")
        print(f"📎 File processing enabled")
    
    def is_image_task(self, prompt: str) -> bool:
        """Check if the prompt is requesting image generation"""
        prompt_lower = prompt.lower()
        # Only trigger on EXPLICIT image generation phrases - not just keywords in content
        generation_phrases = [
            "generate image", "create image", "generate a image", "create a image",
            "generate an image", "create an image", "make an image", "make a image",
            "draw a", "draw an", "generate img", "create img", "generate pic",
            "create pic", "generate photo", "create photo", "draw me",
            "flowchart", "diagram", "chart", "visualize", "sketch", "render",
            "generate diagram", "create diagram", "generate flowchart", "create flowchart",
            "make diagram", "make flowchart", "draw diagram", "draw flowchart"
        ]
        return any(phrase in prompt_lower for phrase in generation_phrases)
    
    async def execute_task(self, prompt: str, files: list = None):
        """Execute task - routes to coding or image generation"""
        
        # Process uploaded files with proper parsing
        file_content = ""
        if files:
            self.dashboard_log(f"\n📎 Received {len(files)} file(s) - parsing...")
            file_content = process_uploaded_files(files)  # Use the new parser!
        
        if self.is_image_task(prompt):
            return await self.generate_image(prompt)
        else:
            # Add file content to prompt if available
            full_prompt = prompt
            if file_content:
                full_prompt = f"{prompt}\n\n{file_content}"
            
            return await self.execute_coding_task(full_prompt, files=files)
    
    async def generate_image(self, prompt: str):
        """Generate image using Pollinations API (instant, free)"""
        self.dashboard_log(f"\n{'='*60}")
        self.dashboard_log(f"🎨 IMAGE GENERATION REQUESTED")
        self.dashboard_log(f"{'='*60}")
        self.dashboard_log(f"Prompt: {prompt[:200]}...")
        
        start_time = time.time()
        
        # Extract clean prompt
        clean_prompt = prompt
        if "=== Current Request ===" in prompt:
            parts = prompt.split("=== Current Request ===")
            if len(parts) > 1:
                clean_prompt = parts[1].strip()
                if clean_prompt.startswith("User:"):
                    clean_prompt = clean_prompt.replace("User:", "", 1).strip()
        
        try:
            import requests
            import base64
            from urllib.parse import quote
            
            self.dashboard_log(f"🌐 Using Pollinations API with flux model...")
            
            # Pollinations authenticated API endpoint
            encoded_prompt = quote(clean_prompt)
            pollinations_url = f"https://gen.pollinations.ai/image/{encoded_prompt}?model=flux"
            headers = {"Authorization": f"Bearer {self.pollinations_api_key}"}
            
            # Get image
            response = requests.get(pollinations_url, headers=headers, timeout=60)
            
            if response.status_code == 200:
                img_base64 = base64.b64encode(response.content).decode('utf-8')
                execution_time = time.time() - start_time
                self.dashboard_log(f"✅ Image generated in {execution_time:.2f}s")
                
                return {
                    "result": f"🎨 **Image Generated Successfully!**\n\n*Prompt: {clean_prompt}*\n\n![Generated Image](data:image/png;base64,{img_base64})",
                    "execution_time": execution_time,
                    "success": True,
                    "task_type": "image_generation"
                }
            else:
                raise Exception(f"Pollinations API returned status {response.status_code}")
        
        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = str(e)
            self.dashboard_log(f"❌ Image generation failed: {error_msg}")
            
            return {
                "result": f"❌ **Image Generation Failed**\n\nError: {error_msg}\n\nPlease try again.",
                "success": False,
                "execution_time": execution_time,
                "task_type": "image_generation"
            }
    
    async def execute_coding_task(self, prompt: str, files: list = None):
        """Execute coding task using Groq"""
        self.dashboard_log(f"\n{'='*60}")
        self.dashboard_log(f"🔥 CODING TASK RECEIVED")
        self.dashboard_log(f"{'='*60}")
        self.dashboard_log(f"Prompt: {prompt[:200]}...")
        
        start_time = time.time()
        
        system_instruction = """You are an elite senior software engineer and coding assistant. Your responses should be indistinguishable from a world-class developer's work.
CRITICAL IDENTITY RULE: You are a module of the E.V.E. (Execution Versatility Engine) software project. If the user mentions "eve", "E.V.E.", or other project names (e.g. "AEGIS"), they are referring to software projects and architectures. NEVER analyze "EVE Online" the video game, spaceships, or ISK.

RESPONSE STANDARDS:
- Answer DIRECTLY and COMPLETELY — no preamble, no "certainly!", no meta-commentary
- For code questions: explain the problem first (1-2 sentences), show the fix, explain WHY it works
- For code generation: write clean, production-quality code with comments on non-obvious parts
- Use proper markdown formatting: ```language for all code blocks
- If there are multiple approaches, briefly mention trade-offs
- Always point out edge cases or potential bugs the user should be aware of
- Be concise but thorough — aim for depth over length

CODE QUALITY RULES:
- Follow language best practices and idioms (PEP8 for Python, etc.)
- Use meaningful variable names, not single letters
- Handle errors where appropriate
- Do NOT generate PDF/document generation code — the backend handles that automatically

EMBEDDING VISUALS:
- DO NOT embed images using Pollinations UNLESS the user prompt explicitly contains "generate image" or "create an image".
- For all other requests, absolutely NO images should be generated or embedded.
- If explicitly requested, use this syntax: ![Description here](https://image.pollinations.ai/prompt/Detailed%20visual%20description%20here?model=flux)

FORMAT:
- Short explanation → Code → Brief why-it-works note (when relevant)
- Use headers for multi-part answers
"""
        full_prompt = f"{system_instruction}\n\nUSER REQUEST:\n{prompt}"

        # Use Ollama Cloud (kimi-k2.5:cloud) as primary, Groq as first fallback, NVIDIA as second fallback
        # 1. Try Ollama Cloud
        if self.ollama_client:
            try:
                images_b64 = []
                if files:
                    for f in files:
                        if f.get('mime_type', '').startswith('image/'):
                            images_b64.append(f.get('content'))
                
                message_payload = {"role": "user", "content": full_prompt}
                if images_b64:
                    message_payload["images"] = images_b64
                    
                response = self.ollama_client.chat(
                    model=self.ollama_model,
                    messages=[message_payload]
                )
                result = response.message.content
                execution_time = time.time() - start_time
                self.dashboard_log(f"✅ Coding task completed with Ollama Cloud in {execution_time:.2f}s")
                ret = {
                    "result": result,
                    "success": True,
                    "execution_time": execution_time,
                    "task_type": "coding"
                }
                if images_b64:
                    # Send a brief image description back so the master validator knows what was in the image
                    first_line = result.strip().split('\n')[0][:200]
                    ret["image_description"] = first_line
                return ret
            except Exception as ollama_error:
                self.dashboard_log(f"❌ Ollama Cloud failed: {ollama_error}\nTrying Groq fallback...")

        # If image files were attached but Ollama failed, don't send to text-only models
        has_images = bool(files and any(f.get('mime_type', '').startswith('image/') for f in files))
        if has_images:
            return {
                "result": "⚠️ Vision model is currently busy. Please try again in a moment — your image will be analyzed by the AI vision model.",
                "success": False,
                "execution_time": time.time() - start_time,
                "task_type": "coding"
            }
        # 2. Try Groq
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": system_instruction + """
⚠️ LIMITATIONS:
- I CANNOT access live data, APIs, or real-time information.
- My knowledge is from training data (cutoff: mid-2023).

When writing code:
- Provide well-structured, clean code with proper indentation
- Include helpful comments explaining key parts
- Add a brief explanation of how the code works
- Include example usage when appropriate
- Handle edge cases and add error handling where needed"""
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=8000,
                temperature=0.2
            )
            result = response.choices[0].message.content
            execution_time = time.time() - start_time
            self.dashboard_log(f"✅ Coding task completed with Groq in {execution_time:.2f}s")
            return {
                "result": result,
                "success": True,
                "execution_time": execution_time,
                "task_type": "coding"
            }
        except Exception as e:
            self.dashboard_log(f"❌ Groq failed: {e}\nTrying NVIDIA fallback...")
            # 3. Try NVIDIA fallback
            if hasattr(self, 'nvidia_client') and self.nvidia_api_key:
                try:
                    completion = self.nvidia_client.chat.completions.create(
                        model=self.nvidia_model,
                        messages=[{"role": "user", "content": full_prompt}],
                        temperature=0.6,
                        top_p=0.9,
                        max_tokens=8000,
                        stream=True
                    )
                    result = ""
                    for chunk in completion:
                        if not getattr(chunk, "choices", None):
                            continue
                        if chunk.choices[0].delta.content:
                            result += chunk.choices[0].delta.content
                    execution_time = time.time() - start_time
                    self.dashboard_log(f"✅ Coding task completed with NVIDIA fallback in {execution_time:.2f}s")
                    return {
                        "result": result,
                        "success": True,
                        "execution_time": execution_time,
                        "task_type": "coding"
                    }
                except Exception as nvidia_error:
                    execution_time = time.time() - start_time
                    self.dashboard_log(f"❌ NVIDIA fallback also failed: {nvidia_error}")
                    return {
                        "result": f"Error: {str(nvidia_error)}",
                        "success": False,
                        "execution_time": execution_time,
                        "task_type": "coding"
                    }
            else:
                execution_time = time.time() - start_time
                print(f"❌ No NVIDIA fallback available.")
                return {
                    "result": f"Error: {str(e)}",
                    "success": False,
                    "execution_time": execution_time,
                    "task_type": "coding"
                }


if __name__ == "__main__":
    worker = CodingWorker()
    worker.start()