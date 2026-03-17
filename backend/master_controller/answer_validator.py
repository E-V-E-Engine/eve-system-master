"""
Answer Validator for E.V.E. Master v9.0
Validates worker responses before returning to the user.
Like a teacher checking student answers before handing back the paper.

FIXED:
- Import path corrected from 'backend.core.config' to 'core.config'
- get_validation_stats() now returns 'avg_quality' key (was 'avg_quality_score')
  to match what master_controller's /diagnostics endpoint expects
"""

from groq import Groq
from openai import OpenAI
import json
from typing import Dict, Optional

from core.config import GROQ_API_KEY, GROQ_API_KEY_2, CEREBRAS_API_KEY


class AnswerValidator:
    """
    Validates responses from workers or master before returning to user.
    Uses LLM for intelligent quality assessment with a basic fallback.
    """

    def __init__(self, groq_api_key: str):
        self.client = Groq(api_key=groq_api_key) if groq_api_key else None
        self.validation_history = []  # Track validations for learning

        # Backup Groq Key2 — activated on 429 before Cerebras
        self.backup_client = Groq(api_key=GROQ_API_KEY_2) if GROQ_API_KEY_2 else None

        # Cerebras fallback client (OpenAI-compatible)
        self.cerebras_client = None
        self.cerebras_model = "llama3.1-8b"
        if CEREBRAS_API_KEY:
            try:
                self.cerebras_client = OpenAI(
                    api_key=CEREBRAS_API_KEY,
                    base_url="https://api.cerebras.ai/v1",
                )
            except Exception:
                pass

    # =========================================================================
    # MAIN VALIDATION ENTRY POINT
    # =========================================================================

    def validate_answer(self,
                        original_task: str,
                        response: str,
                        worker_name: str = "Unknown",
                        has_file: bool = False) -> Dict:
        """
        Check if the response actually answers the task.

        Returns:
            {
                "is_complete":    bool,
                "quality_score":  0-10,
                "should_retry":   bool,
                "reasoning":      str,
                "confidence":     0.0-1.0,
                "issues":         str   (human-readable summary)
            }
        """
        if not self.client:
            return self._basic_validation(response)

        prompt = self._build_validation_prompt(original_task, response, has_file)

        # Check for overriding success messages first
        if "Document Ready!" in response and "Click to download" in response:
            return {
                "is_complete": True,
                "quality_score": 10,
                "should_retry": False,
                "reasoning": "Standard document generation completion message detected. Overriding validation.",
                "confidence": 1.0,
                "issues": "None"
            }

        try:
            result = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=150,
                temperature=0.1,
                response_format={"type": "json_object"}
            )
            return self._parse_validation(result.choices[0].message.content, worker_name)

        except Exception as groq_err:
            err_str = str(groq_err)
            print(f"⚠️  Validation error: {err_str[:100]}")

            # Tier 2: Backup Groq Key2
            is_rate_limit = "429" in err_str or "rate_limit" in err_str.lower()
            if is_rate_limit and self.backup_client:
                try:
                    print("   🔄 Validator switching to backup Groq key (Key2)...")
                    result = self.backup_client.chat.completions.create(
                        model="llama-3.3-70b-versatile",
                        messages=[{"role": "user", "content": prompt}],
                        max_tokens=150,
                        temperature=0.1,
                        response_format={"type": "json_object"}
                    )
                    print("   ✅ Backup Groq key (Key2) validation succeeded")
                    return self._parse_validation(result.choices[0].message.content, worker_name)
                except Exception as k2_err:
                    print(f"   ⚠️  Backup key (Key2) validation failed: {str(k2_err)[:100]}")

            # Tier 3: Cerebras fallback
            if self.cerebras_client:
                try:
                    print("   🔄 Validator using Cerebras fallback...")
                    c_result = self.cerebras_client.chat.completions.create(
                        model=self.cerebras_model,
                        messages=[{"role": "user", "content": prompt}],
                        max_tokens=150,
                        temperature=0.1,
                    )
                    return self._parse_validation(c_result.choices[0].message.content, worker_name)
                except Exception as c_err:
                    print(f"   ⚠️  Cerebras validator failed: {c_err}")

            # Final fallback — all LLM validators exhausted, assume pass to prevent retry loops
            return self._basic_validation(response)

    # =========================================================================
    # PROMPT BUILDING
    # =========================================================================

    def _build_validation_prompt(self, task: str, response: str, has_file: bool) -> str:
        """Build the LLM validation prompt."""
        response_preview = response[:1000] + ("..." if len(response) > 1000 else "")

        file_status = "YES (A file was successfully generated and attached to this response)" if has_file else "NO (No file attached)"

        return f"""You are an answer quality validator. Evaluate if this response properly answers the task.

ORIGINAL TASK:
"{task}"

RESPONSE TEXT RECEIVED:
"{response_preview}"

WAS A FILE DYNAMICALLY GENERATED OR ATTACHED FOR THIS TASK?
{file_status}

EVALUATE:

1. Is it COMPLETE? Does it fully address what was asked?
   - YES: Task is answered, nothing important missing
   - NO: Partial answer, missing key parts, or off-topic

2. Quality Score (0-10):
   - 9-10: Excellent — comprehensive, correct, helpful
   - 7-8:  Good — mostly correct with minor gaps
   - 5-6:  Acceptable — some issues but usable
   - 3-4:  Poor — major problems, misleading or incomplete
   - 0-2:  Failed — wrong, useless, or an error message

3. Should RETRY?
   - YES if: quality < 5, or critical error detected
   - NO  if: quality >= 5, even if partial or incomplete

4. Confidence (0.0-1.0): How certain are you in this evaluation?

SPECIAL CASES:
- Response contains "Error: " → quality ≤ 3, retry = true
- Greeting response to a greeting → quality = 10, complete = true
- Response contains "API Rate Limit Reached" or "rate limit" → quality = 2, retry = false
- Code that looks syntactically broken → quality = 3, retry = true
- Response < 50 chars for a complex task (except image generation) → quality = 4, retry = true
- Image data (base64 string) for an image request → quality = 9, complete = true
- CRITICAL: If the user explicitly asked to "generate a PDF", "create a document", or similar, AND the WAS A FILE DYNAMICALLY GENERATED status above is YES, you MUST score quality = 10, complete = true, retry = false. The text is just raw data for the backend; the user received the file.

Respond ONLY with valid JSON:
{{
  "is_complete": true,
  "quality_score": 8,
  "should_retry": false,
  "reasoning": "Brief explanation of the assessment",
  "confidence": 0.85
}}"""

    # =========================================================================
    # FALLBACK (no API key)
    # =========================================================================

    def _parse_validation(self, content: str, worker_name: str) -> Dict:
        """Parse and normalise the JSON from an LLM validation response."""
        validation = json.loads(content)

        validation.setdefault("is_complete", True)
        validation.setdefault("quality_score", 7)
        validation.setdefault("should_retry", False)
        validation.setdefault("reasoning", "Validation complete")
        validation.setdefault("confidence", 0.8)

        validation["quality_score"] = max(0, min(10, int(validation["quality_score"])))
        validation["confidence"]    = max(0.0, min(1.0, float(validation["confidence"])))
        validation["issues"]        = validation.get("reasoning", "No issues")

        self.validation_history.append({
            "worker":   worker_name,
            "quality":  validation["quality_score"],
            "complete": validation["is_complete"],
            "retry":    validation["should_retry"]
        })
        self._print_validation(validation, worker_name)
        return validation

    def _basic_validation(self, response: str) -> Dict:
        """Fallback when ALL LLM validators are unavailable (e.g. rate-limited).
        Defaults to PASS (7/10) to prevent pointless retry loops."""
        is_too_short = len(response.strip()) < 10

        quality      = 4 if is_too_short else 7
        should_retry = is_too_short

        return {
            "is_complete":   not should_retry,
            "quality_score": quality,
            "should_retry":  should_retry,
            "reasoning":     "Fallback validation — all LLM validators unavailable (rate-limited). Assuming pass.",
            "issues":        "Too short" if is_too_short else "Passed (LLM unavailable — no retry triggered)",
            "confidence":    0.4
        }

    # =========================================================================
    # DISPLAY
    # =========================================================================

    def _print_validation(self, validation: Dict, worker_name: str):
        """Pretty-print the validation result to console."""
        quality = validation["quality_score"]

        if quality >= 8:
            emoji = "🌟"
        elif quality >= 6:
            emoji = "✅"
        elif quality >= 4:
            emoji = "⚠️ "
        else:
            emoji = "❌"

        print(f"\n   {emoji} VALIDATION RESULT:")
        print(f"      Worker:     {worker_name}")
        print(f"      Quality:    {quality}/10")
        print(f"      Complete:   {'Yes' if validation['is_complete'] else 'No'}")
        print(f"      Action:     {'✓ Accept' if not validation['should_retry'] else '↻ Retry recommended'}")
        print(f"      Reason:     {validation['reasoning']}")
        print(f"      Confidence: {validation['confidence']:.0%}")

    # =========================================================================
    # STATISTICS
    # =========================================================================

    def get_validation_stats(self) -> Dict:
        """
        Return aggregate statistics across all validations performed.

        NOTE: Key is 'avg_quality' (not 'avg_quality_score') — this matches
        what master_controller's /diagnostics endpoint reads.
        """
        if not self.validation_history:
            return {
                "total_validations": 0,
                "avg_quality": 0,
                "retry_rate": 0.0,
                "completion_rate": 0.0
            }

        total = len(self.validation_history)
        avg_quality = sum(v["quality"] for v in self.validation_history) / total
        retry_count = sum(1 for v in self.validation_history if v["retry"])
        complete_count = sum(1 for v in self.validation_history if v["complete"])

        return {
            "total_validations": total,
            "avg_quality": round(avg_quality, 2),          # key matches diagnostics endpoint
            "retry_rate": round(retry_count / total * 100, 1),
            "completion_rate": round(complete_count / total * 100, 1)
        }


# =============================================================================
# MANUAL TEST
# =============================================================================

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("Testing Answer Validator")
    print("=" * 60)

    validator = AnswerValidator(GROQ_API_KEY)

    test_cases = [
        {
            "task": "Write a Python function to add two numbers",
            "response": "def add(a, b):\n    return a + b\n\n# Example\nprint(add(2, 3))  # 5"
        },
        {
            "task": "Explain quantum computing",
            "response": "Error: Unable to process request"
        },
        {
            "task": "Hello",
            "response": "Hello! How can I help you today?"
        },
        {
            "task": "Write a detailed analysis of climate change",
            "response": "Climate change is real."
        }
    ]

    for i, test in enumerate(test_cases, 1):
        print(f"\n{'='*60}")
        print(f"Test {i}: {test['task']}")
        print(f"Response: {test['response'][:80]}")
        validator.validate_answer(test['task'], test['response'], f"TestWorker-{i}")

    print(f"\n{'='*60}")
    print("Validation Statistics:")
    stats = validator.get_validation_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    print("=" * 60)