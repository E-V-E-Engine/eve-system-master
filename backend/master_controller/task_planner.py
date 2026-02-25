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
    from core.config import GROQ_API_KEY
except ImportError:
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")


class TaskPlanner:
    """
    Intelligent task planning system.
    Breaks complex tasks into typed execution steps.
    """

    def __init__(self, groq_api_key: str):
        self.client = Groq(api_key=groq_api_key) if groq_api_key else None

    # =========================================================================
    # MAIN PLANNING
    # =========================================================================

    def plan_task(self, message: str, files: List[Dict] = None) -> Dict:
        """
        Break a task into execution steps.
        Returns: {"steps": [...], "is_multi_step": bool, "reasoning": str}
        """
        if not self.client:
            return {
                "steps": ["general"],
                "is_multi_step": False,
                "reasoning": "No AI planner available — single step",
            }

        # Fast-path: image requests are NEVER misrouted to coding/docs
        if self._is_image_request(message):
            print("\n📋 TASK PLAN (fast-path):")
            print("   Steps: image_generation")
            print("   Reason: Explicit image generation request")
            return {
                "steps": ["image_generation"],
                "is_multi_step": False,
                "reasoning": "User wants to generate an image",
            }

        prompt = self._build_planning_prompt(message, files)

        try:
            response = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500,
                temperature=0.2,
                response_format={"type": "json_object"},
            )

            result = json.loads(response.choices[0].message.content)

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

            plan = {
                "steps": valid_steps,
                "is_multi_step": len(valid_steps) > 1,
                "reasoning": result.get("reasoning", "AI task planning"),
            }

            print(f"\n📋 TASK PLAN:")
            print(f"   Steps:      {' → '.join(plan['steps'])}")
            print(f"   Multi-step: {plan['is_multi_step']}")
            print(f"   Reason:     {plan['reasoning']}")
            return plan

        except Exception as e:
            print(f"⚠️  Planning error: {str(e)[:100]}")
            return self._default_plan()

    # =========================================================================
    # IMAGE DETECTION
    # =========================================================================

    _IMAGE_PHRASES = [
        "generate image", "generate an image", "generate a image",
        "create image", "create an image", "create a image",
        "make image", "make an image", "make a image",
        "draw a", "draw an", "draw me",
        "generate img", "create img", "make img",
        "generate pic", "create pic", "make pic",
        "generate photo", "create photo", "make photo",
        "generate picture", "create picture", "make picture",
        "image of", "picture of", "photo of",
        "render image", "render a", "visualize",
        "show me a picture", "show me an image",
    ]

    def _is_image_request(self, message: str) -> bool:
        """Return True if the message clearly requests image generation."""
        msg = message.lower()
        return any(phrase in msg for phrase in self._IMAGE_PHRASES)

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

CRITICAL — IMAGE GENERATION:
ANY request to generate, create, draw, make, or render an image/picture/photo/artwork MUST use
"image_generation" — NEVER "coding", even if it sounds like code could produce it.
The user wants an actual image, not code that would generate one.

PLANNING RULES:
1. DEFAULT to SINGLE STEP — most requests need just one type of work.
2. Use MULTIPLE STEPS only when the user explicitly wants multiple DIFFERENT output types.
3. Maximum 3 steps.

Examples:
- "write code and a report"          → ["coding", "documentation"]
- "analyze data and write report"    → ["analysis", "documentation"]
- "write code to analyze"            → ["coding"]  (single — just code)
- "generate an image of a cat"       → ["image_generation"]
- "research X and write about it"    → ["analysis", "documentation"]

Respond with JSON:
{{"steps": ["type1"], "reasoning": "what the user wants to accomplish"}}"""

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _default_plan(self) -> Dict:
        return {
            "steps": ["general"],
            "is_multi_step": False,
            "reasoning": "Default single-step plan",
        }

    def should_continue_to_next_step(
        self, current_step: int, total_steps: int, current_result: str
    ) -> bool:
        """
        Return False if the current step's result looks like a failure,
        signalling multi-step execution to halt early.
        """
        error_indicators = [
            "error", "failed", "cannot", "unable to",
            "sorry", "apologize", "something went wrong",
        ]
        result_lower = current_result.lower()[:200]
        for indicator in error_indicators:
            if indicator in result_lower:
                print(f"   ⚠️  Step {current_step + 1} appears to have failed — halting")
                return False

        if current_step < total_steps - 1:
            print(f"   ✅ Step {current_step + 1}/{total_steps} done — continuing")
            return True

        return False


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