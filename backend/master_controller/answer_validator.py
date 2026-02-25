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
import json
from typing import Dict, Optional

from core.config import GROQ_API_KEY


class AnswerValidator:
    """
    Validates responses from workers or master before returning to user.
    Uses LLM for intelligent quality assessment with a basic fallback.
    """

    def __init__(self, groq_api_key: str):
        self.client = Groq(api_key=groq_api_key) if groq_api_key else None
        self.validation_history = []  # Track validations for learning

    # =========================================================================
    # MAIN VALIDATION ENTRY POINT
    # =========================================================================

    def validate_answer(self,
                        original_task: str,
                        response: str,
                        worker_name: str = "Unknown") -> Dict:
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

        prompt = self._build_validation_prompt(original_task, response)

        try:
            result = self.client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=400,
                temperature=0.2,
                response_format={"type": "json_object"}
            )

            validation = json.loads(result.choices[0].message.content)

            # Ensure all required fields exist
            validation.setdefault("is_complete", True)
            validation.setdefault("quality_score", 7)
            validation.setdefault("should_retry", False)
            validation.setdefault("reasoning", "Validation complete")
            validation.setdefault("confidence", 0.8)

            # Clamp numeric fields
            validation["quality_score"] = max(0, min(10, int(validation["quality_score"])))
            validation["confidence"] = max(0.0, min(1.0, float(validation["confidence"])))

            # Friendly issues string used by master_controller logging
            validation["issues"] = validation.get("reasoning", "No issues")

            # Record and display
            self.validation_history.append({
                "worker": worker_name,
                "quality": validation["quality_score"],
                "complete": validation["is_complete"],
                "retry": validation["should_retry"]
            })

            self._print_validation(validation, worker_name)
            return validation

        except Exception as e:
            print(f"⚠️  Validation error: {str(e)[:100]}")
            return self._basic_validation(response)

    # =========================================================================
    # PROMPT BUILDING
    # =========================================================================

    def _build_validation_prompt(self, task: str, response: str) -> str:
        """Build the LLM validation prompt."""
        response_preview = response[:1000] + ("..." if len(response) > 1000 else "")

        return f"""You are an answer quality validator. Evaluate if this response properly answers the task.

ORIGINAL TASK:
"{task}"

RESPONSE RECEIVED:
"{response_preview}"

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
   - YES if: quality < 6, incomplete, or error detected
   - NO  if: quality >= 6 and complete

4. Confidence (0.0-1.0): How certain are you in this evaluation?

SPECIAL CASES:
- Response contains "error", "failed", "cannot" → quality ≤ 3, retry = true
- Greeting response to a greeting → quality = 10, complete = true
- Code that looks syntactically broken → quality = 3, retry = true
- Response < 50 chars for a complex task → quality = 4, retry = true
- Image data (base64 string) for an image request → quality = 9, complete = true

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

    def _basic_validation(self, response: str) -> Dict:
        """Rule-based fallback validation when no AI is available."""
        is_error = any(
            word in response.lower()[:200]
            for word in ["error", "failed", "cannot", "unable"]
        )
        is_too_short = len(response.strip()) < 10

        quality = 3 if is_error else (4 if is_too_short else 7)
        should_retry = is_error or is_too_short

        return {
            "is_complete": not should_retry,
            "quality_score": quality,
            "should_retry": should_retry,
            "reasoning": "Basic rule-based validation (no AI available)",
            "issues": "Error detected" if is_error else ("Too short" if is_too_short else "Passed basic checks"),
            "confidence": 0.5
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