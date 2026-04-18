// api/tasks.js
// All requests go to the FastAPI backend (port 8000),
// which then proxies to the master controller (port 8001).

import { apiFetch } from "./client";


async function apiFetchForm(path, formData) {
  const configuredUrl = import.meta.env.VITE_API_URL;
  const API_BASE = (typeof window !== "undefined" && window.location.origin)
    ? window.location.origin
    : (configuredUrl || "http://parvathy.local");
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    credentials: "include",
    body: formData,
  });

  if (!res.ok) {
    let message = "API error";
    try {
      const err = await res.json();
      message = err.detail || err.message || message;
    } catch (_) { }
    throw new Error(message);
  }

  return res.json();
}

/**
 * Send a message through the backend proxy → master controller.
 * @param {string}      message        User's text
 * @param {string|null} conversationId Existing conversation ID (null = new)
 * @param {File[]}      files          Optional attachments
 * @param {boolean}     isUrgent       Mark as urgent task
 * @param {string|null} clientTime     Local HH:MM time from browser — stored in
 *                                     DB and echoed back so timestamps always
 *                                     show the user's own timezone on reload.
 */
export async function sendMessage(
  message,
  conversationId = null,
  files = [],
  isUrgent = false,
  clientTime = null,
  targetWorker = null
) {
  const form = new FormData();
  form.append("message", message);
  if (conversationId) form.append("conversation_id", conversationId);
  if (isUrgent) form.append("is_urgent", "true");
  if (targetWorker) form.append("target_worker", targetWorker);

  // ✅ Always send a local time string so the backend can store and echo it.
  // If the caller didn't supply one, generate it here as a safety fallback.
  const timeToSend = clientTime || new Date().toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).toLowerCase();
  form.append("client_time", timeToSend);

  files.forEach((f) => form.append("files", f));

  return apiFetchForm("/api/tasks/message", form);
}

/**
 * Fetch message history for a conversation (from DB — persists across sessions).
 * @param {string} conversationId
 * @param {number} limit
 */
export const getHistory = (conversationId, limit = 50) =>
  apiFetch(`/api/tasks/history/${conversationId}?limit=${limit}`);

/**
 * List all conversations for the sidebar (persists across sessions).
 */
export const listConversations = () => apiFetch("/api/tasks/conversations");

/**
 * Soft-delete a conversation.
 * @param {string} conversationId
 */
export const deleteConversation = (conversationId) =>
  apiFetch(`/api/tasks/conversations/${conversationId}`, { method: "DELETE" });