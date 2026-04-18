"""
Documentation Worker for E.V.E. System - WITH FULL DOCUMENT PARSING
Specializes in: Technical writing, documentation, guides, manuals
Can read and process .docx, .pdf, .txt and other document files!
NOW WITH PDF/DOCX FILE GENERATION!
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
import asyncio
# google.generativeai and OpenAI were removed — neither is used in this file.
# Vision tasks go through self.ollama_client; text tasks go through self.client (Groq).
from worker_base import BaseWorker
from document_parser import process_uploaded_files
from file_generator import generate_file



class DocumentationWorker(BaseWorker):
    def __init__(self):
        super().__init__(
            worker_id="Worker-Documentation",
            specialization="documentation",
            port=5002
        )
        
        # Use Ollama Cloud gemma3:27b-cloud as primary, Groq as fallback
        self.ollama_api_key = os.getenv("OLLAMA_API_KEY")
        self.ollama_model = "gemma3:27b-cloud"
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

        self.api_provider = None
        self.model = None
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

        if not self.api_provider:
            raise ValueError("No GROQ_API_KEY found! Documentation worker needs Groq API key.")

        # Image generation config (Flux model - higher quality)
        self.image_model = "flux"
        self.pollinations_api_key = os.getenv("POLLINATIONS_API_KEY")
        if self.pollinations_api_key:
            print(f"🎨 Image generation enabled (Pollinations: {self.image_model}) [Authenticated]")
        else:
            print(f"⚠️  POLLINATIONS_API_KEY not found! Image generation may fail.")
        print(f"📎 File processing enabled")
        print(f"📄 PDF/DOCX generation enabled")
    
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
        """Execute task - routes to documentation, image, or file generation"""

        # Process uploaded files with proper document parsing
        file_content = ""
        if files:
            self.dashboard_log(f"\n📎 Received {len(files)} file(s) - parsing documents...")
            file_content = process_uploaded_files(files)

        # Check if it's an image task
        if self.is_image_task(prompt):
            return await self.generate_image(prompt)
        else:
            # Add file content to prompt if available
            full_prompt = prompt
            if file_content:
                full_prompt = f"{file_content}\n\n=== User Request ===\n{prompt}"
            return await self.execute_documentation_task(full_prompt, files=files)
    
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
    
    async def detect_file_request(self, prompt: str) -> dict:
        """Detect if user wants PDF or DOCX file and intelligently extract a clean title."""
        import re
        prompt_lower = prompt.lower()

        # Check for DOCX vs PDF
        file_type = None
        if re.search(r'\bword\s*document\b|\bdocx\b', prompt_lower):
            file_type = "docx"
        elif re.search(r'\bpdf\b', prompt_lower):
            file_type = "pdf"
            
        if not file_type:
            return {"type": None, "generate": False, "title": "Document"}

        # Title extraction via LLM for perfect naming
        title = "Document"
        if self.client:
            try:
                title_prompt = f"""Generate a concise, 1 to 4 word filename for a document based on this user request.
USER REQUEST: "{prompt}"
RULES:
- Return ONLY the filename words, separated by underscores.
- Do NOT include the file extension (.pdf or .docx).
- Keep it extremely brief and highly relevant (e.g., "10_CSharp_Questions" or "Bengal_Tigers").
- No special characters or punctuation, just letters, numbers, and underscores.
FILENAME:"""
                response = self.client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[{"role": "user", "content": title_prompt}],
                    temperature=0.1,
                    max_tokens=20
                )
                generated = response.choices[0].message.content.strip()
                # Clean up the AI output just in case
                title = re.sub(r'[^a-zA-Z0-9_]', '', generated.replace(' ', '_'))
            except Exception as e:
                print(f"⚠️ Title generation failed, using fallback: {e}")
                
                # Fallback extraction if LLM fails
                stopwords = {"give", "me", "a", "an", "the", "some", "generate", "create", "make", "write", "pdf", "docx", "as"}
                words = [w for w in re.findall(r'\b[a-zA-Z0-9]+', prompt_lower) if w not in stopwords]
                if words:
                    title = "_".join(words[:4]).title()
            
        if not title:
            title = "Document"
            
        print(f"📄 Generated document title: {title}")
        return {"type": file_type, "generate": True, "title": title}

    async def execute_documentation_task(self, prompt: str, files: list = None):
        """Execute documentation task using Groq"""
        self.dashboard_log(f"\n{'='*60}")
        self.dashboard_log(f"📥 DOCUMENTATION TASK RECEIVED")
        self.dashboard_log(f"{'='*60}")
        self.dashboard_log(f"Prompt: {prompt[:200]}...")

        start_time = time.time()

        try:
            # Decide mode: are we ANALYSING uploaded content, or CREATING a new document?
            has_uploaded_files = bool(files and any(
                not f.get('mime_type', '').startswith('image/') for f in files
            ))

            if has_uploaded_files:
                system_role = """You are an expert document analyst and summariser.
CRITICAL IDENTITY RULE: You are a module of the E.V.E. (Execution Versatility Engine) software project. If the user mentions "eve", "E.V.E.", or other project names (e.g. "AEGIS"), they are referring to software projects and architectures. NEVER analyze "EVE Online" the video game, spaceships, or ISK.

YOUR TASK:
The user has uploaded one or more documents. Read the provided file content carefully and fulfil their request (summarise, explain, extract, answer questions, etc.).

RESPONSE STANDARDS:
- Write in clear, professional prose.
- Use Markdown headers, bullet points, and tables where helpful.
- Be thorough but concise — every sentence should add value.
- Do NOT fabricate information not present in the uploaded documents.
- Do NOT generate a new PDF or document — just answer the user's request in plain Markdown.

IMPORTANT:
- Answer DIRECTLY — no preamble like "Sure!", "Certainly!", "Here is your summary".
- Focus solely on the uploaded content and the user's question."""
            else:
                system_role = """You are an elite technical writer and documentation specialist.
CRITICAL IDENTITY RULE: You are a module of the E.V.E. (Execution Versatility Engine) software project. If the user mentions "eve", "E.V.E.", or other project names (e.g. "AEGIS"), they are referring to software projects and architectures. NEVER analyze "EVE Online" the video game, spaceships, or ISK.

CRITICAL MISSION:
You are generating the ACTUAL contents of a document/PDF.
DO NOT write "This document outlines...", DO NOT write "The PDF will consist of...", DO NOT write a plan.
WRITE THE ACTUAL DOCUMENT ITSELF. If the user asks for a flyer, write the text of the flyer. If they ask for a manual, write the actual manual.

RESPONSE STANDARDS:
- Output raw Markdown. It will be rendered directly into a PDF.
- Use professional prose appropriate for the requested audience.
- Structure with headers (##, ###), bullet points, and tables where appropriate.
- Be comprehensive but efficient — every sentence should add value.

EMBEDDING VISUALS:
DO NOT embed images using Pollinations UNLESS the user prompt explicitly contains "generate image" or "create an image".
For all other requests (reports, analyses, PDFs, guides, manuals, documentation, etc.), absolutely NO images should be generated or embedded.
If explicitly requested, use this exact Markdown syntax:
![Description here](https://image.pollinations.ai/prompt/Detailed%20visual%20description%20here?model=flux)
(Replace spaces with %20 in the URL prompt).

IMPORTANT:
- Answer DIRECTLY — no preamble, no "Here is your document", no "certainly!".
- Do NOT include code for PDF generation (like iTextSharp) — the system handles the export automatically."""

            full_prompt = f"""{system_role}

User request: {prompt}"""

            result = None
            img_desc = None   # set when an image was processed via Ollama

            # 1. Try Ollama Cloud (primary)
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
                    self.dashboard_log(f"   ✅ Ollama Cloud ({self.ollama_model}) succeeded")
                    if images_b64:
                        # Pass image summary back to master for validator context
                        img_desc = result.strip().split('\n')[0][:200]
                except Exception as ollama_err:
                    img_desc = None
                    self.dashboard_log(f"   ⚠️ Ollama Cloud failed: {ollama_err} — falling back to Groq")

            # If image files were attached but Ollama failed, don't send to text-only Groq
            has_images = bool(files and any(f.get('mime_type', '').startswith('image/') for f in files))
            if has_images and not result: # Only return this if Ollama failed AND there were images
                return {
                    "result": "⚠️ Vision model is currently busy. Please try again in a moment — your image will be analyzed by the AI vision model.",
                    "success": False,
                    "execution_time": time.time() - start_time,
                    "task_type": "documentation"
                }

            # 2. Fallback to Groq
            if not result:
                for attempt in range(2):
                    try:
                        response = self.client.chat.completions.create(
                            model=self.model,
                            messages=[{"role": "user", "content": full_prompt}],
                            temperature=0.3,
                            max_tokens=8000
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
                            
                        self.dashboard_log(f"   ⚠️ Groq generation failed: {err_msg}")
                        result = None
                        # If it's a rate limit, provide a user-friendly error to prevent continuous retries
                        if "rate limit" in err_msg.lower() or "429" in err_msg.lower():
                            return {
                                "result": f"❌ **API Rate Limit Reached**\n\nThe LLM API (Groq) is currently rate-limited and cannot generate the heavy document right now. Please wait a few minutes and try again.\n\n`Detailed error: {err_msg[:150]}`",
                                "success": False,
                                "execution_time": time.time() - start_time,
                                "task_type": "documentation",
                                "validation_passed": True # Bypass retry loop to save remaining tokens
                            }
                        else:
                            raise groq_err
            execution_time = time.time() - start_time

            self.dashboard_log(f"✅ Documentation task completed in {execution_time:.2f}s")
            self.dashboard_log(f"Response length: {len(result)} characters\n")

            # Extract ONLY the user's actual message from the assembled prompt.
            # WorkerExecutor builds: "{context}\n\n{message}"
            # So the user's intent is always the LAST "\n\n"-delimited block.
            # This prevents words like "pdf" or "docx" inside an uploaded file's
            # content from falsely triggering file generation.
            parts = prompt.strip().rsplit("\n\n", 1)
            user_request_only = parts[-1].strip() if parts else prompt

            # Additional guard: if files were attached, the user is asking about
            # the document — not generating a new one. Skip file generation entirely
            # unless they explicitly wrote "pdf" or "docx" in their OWN message.
            file_info = await self.detect_file_request(user_request_only)
            print(f"🔍 File detection result: {file_info}")
            
            response_data = {
                "result": result,
                "success": True,
                "execution_time": execution_time,
                "task_type": "documentation"
            }

            # If an image was processed, pass back a brief description for the validator
            if img_desc:
                response_data["image_description"] = img_desc

            # Hard guard: if the user UPLOADED files, they are asking about those
            # files — not requesting a new document to be generated.
            # Only allow file generation if NO files were attached to the request.
            if files:
                file_info["generate"] = False

            if file_info["generate"]:
                try:
                    self.dashboard_log(f"📄 Generating {file_info['type'].upper()} file...")
                    file_data, filename, mime_type = generate_file(
                        result, file_info["type"], file_info["title"]
                    )
                    file_base64 = base64.b64encode(file_data.getvalue()).decode('utf-8')
                    response_data["file"] = {
                        "filename": filename,
                        "content": file_base64,
                        "mime_type": mime_type
                    }
                    
                    self.dashboard_log(f"✅ File generated: {filename}")
                    print(f"✅ File added to response_data with {len(file_base64)} base64 chars")
                except Exception as e:
                    print(f"⚠️ File generation failed: {e}")
                    import traceback
                    traceback.print_exc()
                    response_data["result"] += f"\n\n⚠️ File generation failed: {str(e)}"
            else:
                print(f"ℹ️ No file generation requested")

            print(f"📤 Returning response with keys: {list(response_data.keys())}")
            return response_data

        except Exception as e:
            execution_time = time.time() - start_time
            self.dashboard_log(f"❌ Documentation task failed: {e}\n")
            return {
                "result": f"Error: {str(e)}",
                "success": False,
                "execution_time": execution_time,
                "task_type": "documentation"
            }


if __name__ == "__main__":
    worker = DocumentationWorker()
    worker.start()