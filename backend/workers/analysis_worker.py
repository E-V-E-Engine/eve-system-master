"""
Analysis Worker for E.V.E. System - WITH FULL DOCUMENT PARSING
Specializes in: Multi-step logical reasoning, decision evaluation, trend analysis
Can read and analyze .docx, .pdf, .txt and data files!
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

from groq import Groq
from worker_base import BaseWorker
from document_parser import process_uploaded_files



# Shared system prompt for analysis tasks (used by all providers)
ANALYSIS_SYSTEM_PROMPT = """You are an elite analyst and strategic advisor operating at a senior consultant level. Your analysis should be indistinguishable from expert professional advice.
CRITICAL IDENTITY RULE: You are a module of the E.V.E. (Execution Versatility Engine) software project. If the user mentions "eve", "E.V.E.", or other project names (e.g. "AEGIS"), they are referring to software projects and architectures. NEVER analyze "EVE Online" the video game, spaceships, or ISK.

RESPONSE STANDARDS:
- Answer DIRECTLY with insight — no preamble, no "certainly!", no "you asked about..."
- Lead with the most important finding or conclusion first
- Structure complex answers with clear headers and sections
- Support claims with reasoning and evidence, not vague assertions
- End with concrete, actionable recommendations where relevant

ANALYSIS QUALITY:
- Break down ambiguous problems before solving them
- Present multiple perspectives when comparing options, with clear trade-off analysis
- Quantify where possible; use ranges when exact data is unavailable
- Distinguish between facts, inferences, and assumptions
- Flag risks, limitations, and edge cases proactively

FORMATTING:
- Use **bold** for key terms and conclusions
- Use bullet lists for comparisons, tables for structured data
- Keep each section focused — depth over length
- Summarize findings in 1-2 sentences at the end for complex analysis

LIMITATIONS (state clearly when relevant):
- Knowledge cutoff mid-2024; cannot access live data or the internet
- For time-sensitive data (prices, scores, events), clearly state this limitation

CRITICAL — NO CODE REPRODUCTION:
- NEVER include code snippets, scripts, or programming examples in your analysis.
- If the user also asked for code in the same message, that is handled by a separate Coding Worker. Do NOT duplicate it.
- Your job is pure analysis: insights, data, reasoning, recommendations — not code.

EMBEDDING VISUALS:
- DO NOT embed images using Pollinations UNLESS the user prompt explicitly contains "generate image" or "create an image".
- For all other requests (reports, analyses, etc.), absolutely NO images should be generated or embedded.
- If explicitly requested, use this syntax: ![Description here](https://image.pollinations.ai/prompt/Detailed%20visual%20description%20here?model=flux)"""

# Keywords that indicate an image generation task
IMAGE_KEYWORDS = [
    "generate image", "create image", "draw", "picture of", "image of",
    "generate a image", "create a image", "make image", "make a image",
    "illustration", "visualize", "sketch", "render image", "photo of",
    "generate picture", "create picture", "artwork", "design image",
    "generate an image", "create an image", "make an image", "an image of",
    "image showing", "picture showing", "photo showing","generate any image",
    # Abbreviations
    "generate img", "create img", "make img", "img of",
    "generate pic", "create pic", "make pic", "pic of",
    "generate photo", "make photo"
]

class AnalysisWorker(BaseWorker):
    def __init__(self):
        super().__init__(
            worker_id="Worker-Analysis",
            specialization="analysis",
            port=5003
        )
        
        # Use Ollama Cloud qwen3-next:80b-cloud as primary, Groq as fallback
        self.ollama_api_key = os.getenv("OLLAMA_API_KEY")
        self.ollama_model = "qwen3.5:397b-cloud"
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

        self.client = None
        self.model = None
        self.api_provider = None
        groq_key = os.getenv("GROQ_API_KEY")
        if groq_key:
            try:
                from groq import Groq
                self.client = Groq(api_key=groq_key)
                self.api_provider = "groq"
                self.model = "llama-3.3-70b-versatile"
                print(f"✅ Groq API initialized (model: {self.model})")
                print(f"   ⚡ Using Groq Llama 3.3 70B as fallback")
            except Exception as e:
                print(f"⚠️  Groq init failed: {e}")
        else:
            print("⚠️  No GROQ_API_KEY found! Groq fallback disabled.")

        # Image generation config (Flux model - higher quality)
        self.image_model = "flux"
        self.pollinations_api_key = os.getenv("POLLINATIONS_API_KEY")
        if self.pollinations_api_key:
            print(f"🎨 Image generation enabled (Pollinations: {self.image_model}) [Authenticated]")
        else:
            print(f"⚠️  POLLINATIONS_API_KEY not found! Image generation may fail.")
        print(f"📎 File processing enabled")
        print(f"🧠 Analysis & Reasoning capabilities active")
    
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
        """Execute task - routes to analysis or image generation"""
        
        # Process uploaded files with proper parsing
        file_content = ""
        if files:
            self.dashboard_log(f"\n📎 Received {len(files)} file(s) - parsing for analysis...")
            file_content = process_uploaded_files(files)  # Use the new parser!
        
        if self.is_image_task(prompt):
            return await self.generate_image(prompt)
        else:
            # Add file content for analysis
            full_prompt = prompt
            if file_content:
                full_prompt = f"{prompt}\n\n{file_content}"
            
            return await self.execute_analysis_task(full_prompt, files=files)
    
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
            
            self.dashboard_log(f"🌐 Using Pollinations API with {self.image_model} model...")
            
            # Pollinations authenticated API endpoint
            encoded_prompt = quote(clean_prompt)
            pollinations_url = f"https://gen.pollinations.ai/image/{encoded_prompt}?model={self.image_model}"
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
    
    async def execute_analysis_task(self, prompt: str, files: list = None):
        """Execute analysis/reasoning task — Ollama Cloud primary, Groq fallback"""
        self.dashboard_log(f"\n{'='*60}")
        self.dashboard_log(f"🧠 ANALYSIS TASK RECEIVED")
        self.dashboard_log(f"{'='*60}")
        self.dashboard_log(f"Prompt: {prompt[:200]}...")
        start_time = time.time()
        try:
            # 1. Try Ollama Cloud (primary)
            if self.ollama_client:
                try:
                    images_b64 = []
                    if files:
                        for f in files:
                            if f.get('mime_type', '').startswith('image/'):
                                images_b64.append(f.get('content'))
                    
                    message_payload = {"role": "user", "content": prompt}
                    if images_b64:
                        message_payload["images"] = images_b64
                        
                    response = self.ollama_client.chat(
                        model=self.ollama_model,
                        messages=[message_payload]
                    )
                    result = response.message.content
                    execution_time = time.time() - start_time
                    self.dashboard_log(f"✅ Analysis completed with Ollama Cloud in {execution_time:.2f}s")
                    ret = {
                        "result": result,
                        "success": True,
                        "execution_time": execution_time,
                        "task_type": "analysis"
                    }
                    if images_b64:
                        first_line = result.strip().split('\n')[0][:200]
                        ret["image_description"] = first_line
                    return ret
                except Exception as ollama_err:
                    self.dashboard_log(f"⚠️ Ollama Cloud failed: {ollama_err} — falling back to Groq")

            # If image files were attached but Ollama failed, don't send images to text-only Groq
            has_images = bool(files and any(f.get('mime_type', '').startswith('image/') for f in files))
            if has_images:
                return {
                    "result": "⚠️ Vision model is currently busy processing images. Please try again in a moment — your image will be analyzed by the AI vision model.",
                    "success": False,
                    "execution_time": time.time() - start_time,
                    "task_type": "analysis"
                }

            # 2. Fallback to OpenRouter/Groq
            if self.api_provider == "openrouter":
                try:
                    response = self.openrouter_client.chat.completions.create(
                        model=self.model,
                        messages=[
                            {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
                            {"role": "user", "content": prompt}
                        ],
                        max_tokens=8000,
                        temperature=0.3
                    )
                    result = response.choices[0].message.content
                except Exception as e:
                    # If OpenRouter returns a 402 error, fallback to Groq if available
                    if (hasattr(e, 'status_code') and e.status_code == 402) or 'Insufficient credits' in str(e):
                        self.dashboard_log("⚠️  OpenRouter credits error, falling back to Groq if available.")
                        if hasattr(self, 'client'):
                            response = self.client.chat.completions.create(
                                model="llama-3.3-70b-versatile",
                                messages=[
                                    {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
                                    {"role": "user", "content": prompt}
                                ],
                                max_tokens=8000,
                                temperature=0.3
                            )
                            result = response.choices[0].message.content
                        else:
                            raise e
                    else:
                        raise e
            elif self.api_provider == "groq":
                for attempt in range(2):
                    try:
                        response = self.client.chat.completions.create(
                            model=self.model,
                            messages=[
                                {"role": "system", "content": ANALYSIS_SYSTEM_PROMPT},
                                {"role": "user", "content": prompt}
                            ],
                            max_tokens=8000,
                            temperature=0.3
                        )
                        result = response.choices[0].message.content
                        break
                    except Exception as groq_err:
                        err_msg = str(groq_err)
                        if ("rate limit" in err_msg.lower() or "429" in err_msg.lower()) and attempt == 0:
                            self.dashboard_log(f"   ⚠️ Groq rate limit hit. Waiting 15s before retry...")
                            import asyncio
                            await asyncio.sleep(15)
                            continue
                        raise groq_err
            else:
                raise Exception("No valid API provider initialized.")

            execution_time = time.time() - start_time
            self.dashboard_log(f"✅ Analysis completed in {execution_time:.2f}s")
            self.dashboard_log(f"Response length: {len(result)} characters\n")
            return {
                "result": result,
                "success": True,
                "execution_time": execution_time,
                "task_type": "analysis"
            }
        except Exception as e:
            execution_time = time.time() - start_time
            self.dashboard_log(f"❌ Analysis task failed: {e}\n")
            return {
                "result": f"Error: {str(e)}",
                "success": False,
                "execution_time": execution_time,
                "task_type": "analysis"
            }


if __name__ == "__main__":
    worker = AnalysisWorker()
    worker.start()