"""
Task Planner for E.V.E. Master v9.0
Breaks complex tasks into sequential steps.

FIXED:
- Import path made resilient: tries 'core.config' first, falls back to env var
- Fast-path image detection unchanged (correct)
- Added 'analysis' to valid_types (was missing in original aliases)
"""

from groq import Groq
import json
import os
from typing import List, Dict, Optional

try:
    from core.config import GROQ_API_KEY, GROQ_API_KEY_2
except ImportError:
    GROQ_API_KEY   = os.getenv("GROQ_API_KEY", "")
    GROQ_API_KEY_2 = os.getenv("GROQ_API_KEY_2", "")


class TaskPlanner:
    """
    Intelligent task planning system.
    Breaks complex tasks into typed execution steps.
    """

    def __init__(self, groq_api_key: str):
        self.client = Groq(api_key=groq_api_key) if groq_api_key else None
        self.backup_client = Groq(api_key=GROQ_API_KEY_2) if GROQ_API_KEY_2 else None
        if self.backup_client:
            print("   ✅ TaskPlanner: backup Groq key loaded (Key2)")



    # =========================================================================
    # MAIN PLANNING
    # =========================================================================

    def plan_task(self, message: str, files: List[Dict] = None) -> Dict:
        """
        Break a task into execution steps.
        Returns: {"steps": [...], "is_multi_step": bool, "reasoning": str}
        """
        _URGENCY_KEYWORDS = [
            "urgent", "asap", "immediately", "critical", "emergency",
            "right now", "quickly", "hurry", "rush", "priority",
            "important", "fast", "need it now", "time sensitive"
        ]
        _is_urgent_fast = any(kw in message.lower() for kw in _URGENCY_KEYWORDS)

        if not self.client:
            return {
                "steps": ["general"],
                "is_multi_step": False,
                "is_urgent": _is_urgent_fast,
                "reasoning": "No AI planner available — single step",
            }

        # Fast-path: image requests (generate/create/draw) → image_generation worker
        if self._is_image_request(message):
            print("\n📋 TASK PLAN (fast-path):")
            print("   Steps: image_generation")
            print("   Reason: Explicit image generation request")
            return {
                "steps": ["image_generation"],
                "is_multi_step": False,
                "is_urgent": _is_urgent_fast,
                "reasoning": "User wants to generate an image",
            }

        # Fast-path: image file attached + design/code/build request → coding only
        # The coding worker (kimi-k2.5:cloud) has vision and can see the image directly.
        # No need to route through analysis first.
        if files and any(f.get('mime_type', '').startswith('image/') for f in files):
            design_keywords = [
                'design', 'build', 'clone', 'replicate', 'recreate', 'code', 'page',
                'webpage', 'website', 'ui', 'similar', 'like this', 'like the', 'same as'
            ]
            msg_lower = message.lower()
            if any(kw in msg_lower for kw in design_keywords):
                print("\n📋 TASK PLAN (fast-path):")
                print("   Steps: coding")
                print("   Reason: Image attached with design/code request — routing directly to vision-capable coding worker")
                return {
                    "steps": ["coding"],
                    "is_multi_step": False,
                    "is_urgent": _is_urgent_fast,
                    "reasoning": "Image file attached with a design/code request — sending directly to coding worker which has vision",
                }
            

        # Fast-path: non-image file attached + analysis/summary request → analysis worker
        # (saves LLM tokens and prevents wrong routing to documentation)
        _ANALYSIS_KEYWORDS = [
            'summarise', 'summarize', 'summary', 'brief me', 'brief',
            'explain', 'what does', 'what is in', 'what does this', 'read this',
            'analyze it', 'analyse it', 'analyze the', 'analyse the',
            'tell me about', 'what does the file', 'what does the document',
        ]
        has_non_image_files = files and any(
            not f.get('mime_type', '').startswith('image/') for f in files
        )
        if has_non_image_files:
            msg_lower = message.lower()
            if any(kw in msg_lower for kw in _ANALYSIS_KEYWORDS):
                print("\n[*] TASK PLAN (fast-path):")
                print("   Steps: analysis")
                print("   Reason: Non-image file attached with summarize/explain request — routing to analysis")
                return {
                    "steps": ["analysis"],
                    "is_multi_step": False,
                    "is_urgent": _is_urgent_fast,
                    "reasoning": "User uploaded a file and wants it summarized or explained",
                }

        # Fast-path: Explicit document generation requests
        # BUT only if there are no other-task keywords alongside it.
        # e.g. "give me html code and make that a pdf" → let AI planner handle (multi-step)
        # e.g. "generate a pdf on WW2" → fast-path documentation (pure doc request)
        _MIXED_INTENT_KEYWORDS = [
            # Analysis/research intent
            "analysis", "analyse", "analyze", "research", "compare", "comparison",
            "evaluate", "evaluation", "review", "examine", "study", "investigate",
            "breakdown", "break down", "pros and cons", "advantages", "disadvantages",
            # Coding intent
            "code", "html", "css", "javascript", "python", "java", "script",
            "program", "function", "algorithm", "build", "create a", "write a",
            "implement", "develop", "snippet", "class", "api",
        ]
        _msg_lower_doc = message.lower()
        _has_other_intent = any(kw in _msg_lower_doc for kw in _MIXED_INTENT_KEYWORDS)

        if self._is_document_request(message) and not _has_other_intent:
            print("\n📋 TASK PLAN (fast-path):")
            print("   Steps: documentation")
            print("   Reason: Explicit document generation request")
            return {
                "steps": ["documentation"],
                "is_multi_step": False,
                "is_urgent": _is_urgent_fast,
                "reasoning": "User explicitly asked for a document/PDF",
            }
        prompt = self._build_planning_prompt(message, files)

        # ── TIER 1: Groq primary (llama-3.3-70b-versatile) ───────────
        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=400,
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            result = json.loads(response.choices[0].message.content)
            print("   🟡 TaskPlanner: Groq Key1")
            return self._parse_plan_result(result)

        except Exception as e:
            err_str = str(e)
            print(f"⚠️  Planning error: {err_str[:100]}")

            # ── TIER 3: Backup Groq key ───────────────────────────────────
            is_rate_limit = "429" in err_str or "rate_limit" in err_str.lower()
            if is_rate_limit and self.backup_client:
                try:
                    print("   🔄 Planner switching to backup Groq key (Key2)...")
                    response = self.backup_client.chat.completions.create(
                        model="llama-3.3-70b-versatile",
                        messages=[{"role": "user", "content": prompt}],
                        max_tokens=400,
                        temperature=0.1,
                        response_format={"type": "json_object"},
                    )
                    result = json.loads(response.choices[0].message.content)
                    print("   🔴 TaskPlanner: Groq Key2 [fallback]")
                    return self._parse_plan_result(result)
                except Exception as k2_err:
                    print(f"   ⚠️  Backup Groq key (Key2) failed: {str(k2_err)[:100]}")

            return self._default_plan()

    # =========================================================================
    # RESULT PARSING
    # =========================================================================

    def _parse_plan_result(self, result: Dict) -> Dict:
        """Validate and normalise the plan dict returned by an LLM."""
        if "steps" not in result or not isinstance(result["steps"], list):
            return self._default_plan()

        valid_types = {
            "coding", "documentation", "analysis",
            "general", "image_generation"
        }
        type_aliases = {
            "code": "coding", "programming": "coding", "development": "coding",
            "doc": "documentation", "docs": "documentation", "writing": "documentation",
            "analyze": "analysis", "research": "analysis", "data": "analysis",
            "image": "image_generation", "picture": "image_generation",
            "draw": "image_generation", "generate_image": "image_generation",
            "img": "image_generation", "pic": "image_generation",
        }

        valid_steps = []
        for step in result["steps"]:
            s = step.lower().strip()
            s = type_aliases.get(s, s)
            if s in valid_types:
                valid_steps.append(s)

        if not valid_steps:
            valid_steps = ["general"]

        # Safely extract and map step sub-prompts
        raw_prompts = result.get("step_prompts", {})
        step_prompts = {}
        for step in valid_steps:
            prompt_for_step = raw_prompts.get(step, f"Take care of the {step} part of the user's request.")
            step_prompts[step] = prompt_for_step

        step_dependencies = result.get("step_dependencies", {})
        step_headings = result.get("step_headings", {})

        plan = {
            "steps": valid_steps,
            "step_prompts": step_prompts,
            "step_headings": step_headings,
            "step_dependencies": step_dependencies,
            "is_multi_step": len(valid_steps) > 1,
            "is_urgent": result.get("is_urgent", False),
            "reasoning": result.get("reasoning", "AI task planning"),
        }
        arrow = " \u2192 "
        print(f"\n[*] TASK PLAN:")
        print(f"   Steps:      {arrow.join(plan['steps'])}")
        print(f"   Multi-step: {plan['is_multi_step']}")
        print(f"   Reason:     {plan['reasoning']}")
        return plan

    # =========================================================================
    # IMAGE DETECTION
    # =========================================================================

    _IMAGE_PHRASES = [
        # Only VERY EXPLICIT image generation phrases — must have generate/create/draw/make + image/photo/picture
        "generate image", "generate an image", "generate a image",
        "create image", "create an image", "create a image",
        "make image", "make an image", "make a image",
        "draw a ", "draw an ", "draw me",
        "generate img", "create img", "make img",
        "generate pic", "create pic", "make pic",
        "generate photo", "create photo", "make photo",
        "generate picture", "create picture", "make picture",
        "show me a picture", "show me an image",
        # NOTE: Intentionally removed: 'image of', 'picture of', 'photo of', 'visualize', 'render'
        # These are too broad and catch phrases like 'analysis report of WW2'
    ]

    def _is_image_request(self, message: str) -> bool:
        """Return True if the message clearly requests image generation."""
        msg = message.lower()
        return any(phrase in msg for phrase in self._IMAGE_PHRASES)

    _DOC_PHRASES = [
        "generate pdf", "create pdf", "make pdf", "pdf on ", "pdf about ", "a pdf",
        "generate docx", "create docx", "make docx", "docx on ", "docx about ", "a docx",
        "word document", "generate document", "create document"
    ]

    def _is_document_request(self, message: str) -> bool:
        """Return True if the message clearly requests PDF/DOCX generation."""
        import re
        msg = message.lower()
        # Direct regex match for word boundaries catches "as pdf", "a pdf", etc.
        if re.search(r'\b(pdf|docx)\b', msg):
            return True
        return any(phrase in msg for phrase in self._DOC_PHRASES)

    # =========================================================================
    # PROMPT
    # =========================================================================

    def _build_planning_prompt(self, message: str, files: List[Dict]) -> str:
        file_context = ""
        if files:
            types = [f.get("filename", "").split(".")[-1] for f in files]
            file_context = f"\n\nAttached files: {len(files)} ({', '.join(types)})"

        return f"""You are a smart task planner. Understand what the user REALLY wants and break it into logical steps.

USER REQUEST: "{message}"{file_context}

STEP CATEGORIES:
- "coding"           → Creating/fixing/working with programs or code
- "documentation"    → Writing explanatory content, reports, guides, documents
- "analysis"         → Researching, analyzing, comparing, or evaluating information
- "image_generation" → Generating, creating, drawing, or rendering ANY image/picture/photo/artwork
- "general"          → Other tasks

CRITICAL — IMAGE ATTACHMENTS:
If the user has attached an IMAGE file in the request, and they want to code/build/clone/design a page similar to it:
- Use ONLY ["coding"] — the coding worker can directly see and understand the image.
- Do NOT add "analysis" as a prior step. The coding worker handles vision natively.

CRITICAL — IMAGE GENERATION:
ANY request to generate, create, draw, make, or render an image/picture/photo/artwork MUST use
"image_generation" — NEVER "coding", even if it sounds like code could produce it.
The user wants an actual image, not code that would generate one.

CRITICAL — DOCUMENT GENERATION (PDF/DOCX):
"documentation" MUST ONLY be used when the user EXPLICITLY says the words "PDF", "DOCX", "word document", "make a document", or "create a report as a file".
The word "report" alone, "analysis report", "detailed report", or "write a report" does NOT mean PDF. It just means write text.
Do NOT add a documentation step to produce a PDF unless the user literally used the word PDF or DOCX.

CRITICAL — IMAGE GENERATION:
"image_generation" MUST ONLY be used when the user EXPLICITLY says "generate image", "create image", "draw", "make a picture", etc.
The phrase "picture of the situation" or "image of the problem" is NOT an image request. It is a figure of speech — route to ["analysis"] or ["coding"] instead.

CRITICAL — FILE ANALYSIS (summarize/explain/read an uploaded file):
When the user uploads a file (pdf, docx, txt, etc.) and asks to summarise, explain, or analyze it — route to ["analysis"].
Do NOT route file summarization or explanation tasks to "documentation".

★ GOLDEN RULE — DEFAULT TO THE SIMPLEST PLAN:
- If in any doubt about which multi-step plan to use → use a SINGLE step.
- "write me code and an analysis" → ["coding", "analysis"] (NOT documentation)
- "give me a detailed analysis report on X" → ["analysis"] (NOT documentation; user said 'report' not 'PDF')
- "give me code for X and a report on Y" → ["coding", "analysis"] (still NOT documentation)
- Only add "documentation" if the user literally writes PDF, DOCX, or 'as a file/document'.

PLANNING RULES:
1. DEFAULT to SINGLE STEP — most requests need just one type of work.
2. Use MULTIPLE steps only when the user clearly wants TWO DIFFERENT output types.
3. Maximum 3 steps.
4. DEPENDENCIES: If step B REQUIRES the output of step A, add it to step_dependencies. If two steps are COMPLETELY UNRELATED, leave dependencies empty.
5. SUB-PROMPT ISOLATION: In a multi-step plan, explicitly tell each worker ONLY what it needs to do. 
   - If generating a PDF/document is part of the user's request, the "documentation" step handles it. Do NOT tell the "coding" step about the PDF. The "coding" step should NOT write scripts (like using fpdf) to generate PDFs.

Examples:
- "write code for fibonacci AND give me a PDF of it"  → ["coding", "documentation"] (doc depends on coding. coding prompt: "write fibonacci code". doc prompt: "convert the code to PDF")
- "analyze data and write a report"                   → ["analysis"] (report = text, NOT a PDF)
- "give me a detailed report on WW2"                  → ["analysis"] (report alone is NOT a PDF request)
- "write code for fibonacci and analyze sorting"      → ["coding", "analysis"] (two unrelated tasks, parallel)
- "write code to analyze X"                           → ["coding"] (single — just code)
- "generate a PDF on sorting algorithms"              → ["documentation"] (user said PDF explicitly)

Respond with JSON:
{{
  "steps": ["type1", "type2"],
  "is_urgent": false,  // Set to true ONLY if the user explicitly implies urgency or importance (e.g. "urgent", "asap", "emergency", "important", "critical")
  "step_prompts": {{
    "type1": "Specific instruction for the first worker",
    "type2": "Specific instruction for the second worker"
  }},
  "step_headings": {{
    "type1": "Short, natural display title for this section (e.g. 'Python Code for X' or 'Analysis of Y')",
    "type2": "Short, natural display title for this section"
  }},
  "step_dependencies": {{
    "type2": ["type1"]  // Example: type2 requires type1 to finish first. Leave empty [] if independent.
  }},
  "reasoning": "what the user wants to accomplish"
}}"""

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _default_plan(self) -> Dict:
        return {
            "steps": ["general"],
            "step_prompts": {"general": ""},
            "is_multi_step": False,
            "is_urgent": False,
            "reasoning": "Default single-step plan",
        }

    def should_continue_to_next_step(
        self, current_step: int, total_steps: int, current_result: str
    ) -> bool:
        """
        Return False only for definitive hard failures (exceptions, blank output).
        Courtesy disclaimers from non-final workers (e.g. "I cannot generate PDF") must
        NOT halt the pipeline — those are expected side-effects of a focused sub-prompt.
        """
        # Only halt on truly catastrophic / blank outputs
        result_stripped = current_result.strip()
        if not result_stripped:
            print(f"   ⚠️  Step {current_step + 1} returned empty output — halting")
            return False

        # Definitive failure phrases that indicate the worker completely crashed
        hard_failure_indicators = [
            "unhandled exception",
            "traceback (most recent call last)",
            "internal server error",
            "worker error:",
            "worker timeout",
        ]
        result_lower = result_stripped.lower()[:300]
        for indicator in hard_failure_indicators:
            if indicator in result_lower:
                print(f"   ⚠️  Step {current_step + 1} hard failure detected — halting")
                return False

        if current_step < total_steps - 1:
            print(f"   ✅ Step {current_step + 1}/{total_steps} done — continuing")
        else:
            print(f"   ✅ Final step {current_step + 1}/{total_steps} done")

        return True


# =============================================================================
# SELF-TEST
# =============================================================================

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Testing Task Planner")
    print("=" * 60)

    planner = TaskPlanner(GROQ_API_KEY)

    test_tasks = [
        "Write a Python function to calculate fibonacci",
        "Create a sorting algorithm and document how it works",
        "Debug this code and explain the fix",
        "Hello, how are you?",
        "Analyze sales data and write a summary report",
        "Generate an image of a sunset",
        "Create a picture of a mountain",
        "Draw a cat sitting on a mat",
        "Make an image of a futuristic city",
    ]

    for task in test_tasks:
        print(f"\n📝 Task: {task}")
        plan = planner.plan_task(task)
        print(f"   → {plan['steps']} — {plan['reasoning']}")

    print("\n" + "=" * 60)