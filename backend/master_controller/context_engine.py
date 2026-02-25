"""
Context Engine for E.V.E. Master Controller
Hybrid (keyword + AI) context detection using Groq/Llama 3.3.

FIXED:
- Import paths corrected from 'backend.core.*' to 'core.*'
- Graceful fallback if Groq client fails to init
"""

from groq import Groq
from typing import List, Dict, Tuple

from core.database import get_last_n_messages
from core.config import (
    GROQ_API_KEY,
    MASTER_AI_MODEL,
    AI_MAX_TOKENS,
    REFERENCE_KEYWORDS,
    MAX_CONTEXT_MESSAGES,
    ENABLE_CONTEXT_ENGINE
)
from master_prompts import (
    build_context_detection_prompt,
    format_conversation_history,
    parse_context_detection_response
)

# Initialize Groq client (graceful if key missing)
client = None
if GROQ_API_KEY:
    try:
        client = Groq(api_key=GROQ_API_KEY)
    except Exception as e:
        print(f"⚠️  Failed to initialize Groq for context engine: {e}")


# =============================================================================
# SIMPLE CONTEXT DETECTION (keyword fallback)
# =============================================================================

def needs_context_simple(user_message: str) -> bool:
    """
    Fast keyword-based context detection.
    Checks for reference words like 'that', 'this', 'earlier'.
    """
    message_lower = user_message.lower()
    return any(keyword in message_lower for keyword in REFERENCE_KEYWORDS)


# =============================================================================
# AI-POWERED CONTEXT DETECTION
# =============================================================================

def needs_context_ai(
    user_message: str,
    conversation_history: List[Dict]
) -> Tuple[bool, str]:
    """
    Use Llama to intelligently detect if context is needed.
    Understands subtle references that keywords miss:
      - 'Can you elaborate?' → needs context (no obvious keyword)
      - 'Continue' → clearly needs context
      - 'What's 2+2?' → does not need context

    Returns: (needs_context, reason)
    """
    if not client:
        result = needs_context_simple(user_message)
        return result, "Simple keyword detection (no API key)"

    history_text = format_conversation_history(conversation_history)
    prompt = build_context_detection_prompt(user_message, history_text)

    try:
        response = client.chat.completions.create(
            model=MASTER_AI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=AI_MAX_TOKENS,
            temperature=0.3
        )
        result = response.choices[0].message.content.strip()
        needs_ctx, reason = parse_context_detection_response(result)
        return needs_ctx, reason

    except Exception as e:
        print(f"⚠️  AI context detection error: {str(e)[:100]}")
        result = needs_context_simple(user_message)
        return result, f"Fallback to keywords (error: {str(e)[:30]})"


# =============================================================================
# HYBRID DETECTION (main entry point)
# =============================================================================

def needs_context(
    user_message: str,
    conversation_history: List[Dict] = None
) -> Tuple[bool, str]:
    """
    Smart hybrid context detection.

    Strategy:
    1. Engine disabled or no history → no context possible
    2. Keyword check (fast)
    3. Keywords found → confirm with AI
    4. Short message (< 5 words) → AI double-check even without keywords
    5. Long message, no keywords → almost certainly standalone

    Returns: (needs_context, reason)
    """
    if not ENABLE_CONTEXT_ENGINE:
        return False, "Context engine disabled in config"

    if not conversation_history:
        return False, "No previous conversation"

    has_keywords = needs_context_simple(user_message)

    if has_keywords:
        if client:
            needs_ctx, reason = needs_context_ai(user_message, conversation_history)
            return needs_ctx, f"AI confirmed: {reason}"
        else:
            found = [k for k in REFERENCE_KEYWORDS if k in user_message.lower()]
            return True, f"Keywords detected: {', '.join(found[:3])}"
    else:
        word_count = len(user_message.split())
        if word_count < 5 and client:
            needs_ctx, reason = needs_context_ai(user_message, conversation_history)
            return needs_ctx, f"Short message analysis: {reason}"
        return False, "No reference keywords in substantial message"


# =============================================================================
# PROMPT BUILDER WITH CONTEXT
# =============================================================================

def build_prompt_with_context(
    conversation_id: str,
    current_message: str,
    max_messages: int = MAX_CONTEXT_MESSAGES
) -> Tuple[str, int]:
    """
    Build a complete prompt including relevant conversation history.

    Returns: (full_prompt, context_message_count)
    """
    history = get_last_n_messages(conversation_id, max_messages)

    if not history:
        return current_message, 0

    context_section = "=== Previous Conversation ===\n"
    for msg in history:
        role    = msg['role'].capitalize()
        content = msg['content']
        context_section += f"{role}: {content}\n\n"

    full_prompt = (
        f"{context_section}"
        f"=== Current Request ===\n"
        f"User: {current_message}\n\n"
        f"Instructions: Respond to the current request, taking the previous "
        f"conversation into account. Maintain consistency and reference earlier "
        f"responses when relevant."
    )

    return full_prompt, len(history)


# =============================================================================
# HELPER
# =============================================================================

def format_context_summary(conversation_id: str, limit: int = 5) -> str:
    """Format recent conversation history for display/logging."""
    history = get_last_n_messages(conversation_id, limit)
    if not history:
        return "No context available"

    summary = f"Last {len(history)} messages:\n"
    for i, msg in enumerate(history, 1):
        emoji   = "👤" if msg['role'] == 'user' else "🤖"
        content = msg['content']
        if len(content) > 60:
            content = content[:60] + "..."
        summary += f"  {i}. {emoji} {content}\n"
    return summary