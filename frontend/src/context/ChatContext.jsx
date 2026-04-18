// context/ChatContext.jsx
import React, {
  createContext,
  useContext,
  useState,
  useCallback,
  useEffect,
} from "react";
import { sendMessage, getHistory, listConversations, deleteConversation } from "../api/tasks";
import { useAuth } from "./AuthContext";

const ChatContext = createContext(null);

// ── Helper: current local time as HH:MM (24h) ────────────────────────────────
// Used for live messages. No timezone conversion needed — new Date() is always
// in the user's local time already.
function nowTime() {
  return new Date().toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).toLowerCase();
}

// ── Helper: format a stored timestamp for display ────────────────────────────
// On reload, messages carry either:
//   - client_time: "14:28"  (preferred — exact local time the user sent it)
//   - timestamp:   "2026-03-30T08:58:35Z"  (UTC fallback from DB)
// We always prefer client_time when available.
function displayTime(clientTime, utcTimestamp) {
  if (clientTime) {
    // If it's already am/pm format, return it
    if (clientTime.toLowerCase().includes("am") || clientTime.toLowerCase().includes("pm")) {
      return clientTime.toLowerCase();
    }
    // Convert legacy "14:28" (24h) format to "2:28 pm" (12h)
    const parts = clientTime.split(":");
    if (parts.length >= 2) {
      let hour = parseInt(parts[0], 10);
      const minute = parts[1];
      if (!isNaN(hour)) {
        const ampm = hour >= 12 ? "pm" : "am";
        hour = hour % 12 || 12;
        return `${hour}:${minute} ${ampm}`;
      }
    }
    return clientTime;
  }
  if (!utcTimestamp) return "";
  // UTC ISO string → local time
  return new Date(utcTimestamp).toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).toLowerCase();
}

export function formatConversationDate(ts) {
  if (!ts) return "";
  const date = new Date(ts); // ts is always a Z-suffixed ISO string from backend
  const now = new Date();
  const diffMs = now - date;
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  if (diffDays === 0) return "Today";
  if (diffDays === 1) return "Yesterday";
  if (diffDays < 7) return `${diffDays} days ago`;
  return date.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

export function ChatProvider({ children }) {
  const { user } = useAuth();

  const [messages, setMessages] = useState([]);
  const [conversationId, setConversationId] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [conversationsLoading, setConversationsLoading] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [hasStartedChat, setHasStartedChat] = useState(false);
  const [deletingIds, setDeletingIds] = useState(new Set());

  // Reset ALL chat state whenever the user changes (login / logout)
  useEffect(() => {
    setMessages([]);
    setConversationId(null);
    setHasStartedChat(false);
    setConversations([]);
    setDeletingIds(new Set());
    setIsLoading(false);
  }, [user]);

  const refreshConversations = useCallback(async () => {
    if (!user) { setConversations([]); return; }
    try {
      const data = await listConversations();
      setConversations(data.conversations || []);
    } catch (_) { }
  }, [user]);

  useEffect(() => {
    if (user) {
      setConversationsLoading(true);
      listConversations()
        .then((data) => setConversations(data.conversations || []))
        .catch(() => { })
        .finally(() => setConversationsLoading(false));
    } else {
      setConversations([]);
    }
  }, [user]);

  // ── Load a conversation from history ───────────────────────────────────────
  const loadConversation = useCallback(async (convId) => {
    try {
      const data = await getHistory(convId, 50);
      const loaded = (data.messages || []).map((m, i) => ({
        id: `hist-${convId}-${i}`,
        type: m.role === "user" ? "user" : "ai",
        content: m.content,
        // ✅ Use client_time (stored local time) when available,
        //    fall back to UTC→local conversion of the DB timestamp.
        timestamp: displayTime(m.client_time, m.timestamp),
        rawDate: m.timestamp,
        file: m.file || null,
      }));
      setMessages(loaded);
      setConversationId(convId);
      setHasStartedChat(loaded.length > 0);
    } catch (err) {
      console.error("Failed to load conversation:", err);
    }
  }, []);

  // ── Send a message ──────────────────────────────────────────────────────────
  const send = useCallback(
    async (text, files = [], isUrgent = false, targetWorker = null) => {
      if ((!text.trim() && files.length === 0) || isLoading) return;

      // ✅ Capture local time ONCE for both the user bubble and the AI reply
      const localTime = nowTime();

      const userMsg = {
        id: `user-${Date.now()}`,
        type: "user",
        originalText: text,
        originalFiles: files,
        is_urgent: isUrgent,
        target_worker: targetWorker,
        content: text,
        files: files.map((f) => ({ name: f.name, size: f.size, type: f.type })),
        timestamp: localTime,
        rawDate: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, userMsg]);
      setHasStartedChat(true);
      setIsLoading(true);

      try {
        // ✅ Pass localTime and targetWorker to backend
        const data = await sendMessage(text, conversationId, files, isUrgent, localTime, targetWorker);

        const returnedId = data.conversation_id;
        if (returnedId && returnedId !== conversationId) {
          setConversationId(returnedId);
          refreshConversations();
        }

        let responseText = data.response || "";
        if (typeof responseText === "string") {
          responseText = responseText
            .replace(/\\n/g, "\n")
            .replace(/\\"/g, '"');
          if (responseText.includes("Heres the image:")) {
            responseText = responseText.replace("Heres the image:", "🎨 Generated image:");
          }
        }

        // ✅ Use the echoed client_time from backend (same time as user message)
        const aiMsg = {
          id: `ai-${Date.now()}`,
          type: "ai",
          content: responseText,
          timestamp: data.client_time || localTime,
          rawDate: data.timestamp || new Date().toISOString(),
          file: data.file || null,
        };

        setMessages((prev) => [...prev, aiMsg]);
        refreshConversations();
      } catch (err) {
        setMessages((prev) => [
          ...prev,
          {
            id: `err-${Date.now()}`,
            type: "error",
            content: `❌ ${err.message}`,
            timestamp: localTime,
            rawDate: new Date().toISOString(),
          },
        ]);
      } finally {
        setIsLoading(false);
      }
    },
    [conversationId, isLoading, refreshConversations]
  );

  // ── Retry a message ─────────────────────────────────────────────────────────
  const retry = useCallback(
    (specificMessage = null) => {
      if (isLoading || messages.length === 0) return;

      let textToResend;
      let filesToResend;
      let urgentToResend;
      let workerToResend;

      if (specificMessage && specificMessage.type === "user") {
        textToResend = specificMessage.originalText ?? specificMessage.content;
        filesToResend = specificMessage.originalFiles || [];
        urgentToResend = specificMessage.is_urgent || false;
        workerToResend = specificMessage.target_worker || null;
        setTimeout(() => send(textToResend, filesToResend, urgentToResend, workerToResend), 0);
        return;
      }

      const lastUserMsgIndex = [...messages].reverse().findIndex((m) => m.type === "user");
      if (lastUserMsgIndex === -1) return;

      const actualIndex = messages.length - 1 - lastUserMsgIndex;
      const lastUserMsg = messages[actualIndex];

      textToResend = lastUserMsg.originalText ?? lastUserMsg.content;
      filesToResend = lastUserMsg.originalFiles || [];
      urgentToResend = lastUserMsg.is_urgent || false;
      workerToResend = lastUserMsg.target_worker || null;

      setMessages((prev) => prev.slice(0, actualIndex));
      setTimeout(() => send(textToResend, filesToResend, urgentToResend, workerToResend), 0);
    },
    [isLoading, messages, send]
  );

  // ── Remove a conversation ───────────────────────────────────────────────────
  const removeConversation = useCallback(
    async (convId) => {
      setDeletingIds((prev) => new Set([...prev, convId]));

      try {
        await deleteConversation(convId);
      } catch (err) {
        setDeletingIds((prev) => {
          const next = new Set(prev);
          next.delete(convId);
          return next;
        });
        console.error("Failed to delete conversation:", err);
        return;
      }

      setTimeout(() => {
        setConversations((prev) =>
          prev.filter((c) => c.conversation_id !== convId)
        );
        setDeletingIds((prev) => {
          const next = new Set(prev);
          next.delete(convId);
          return next;
        });
        if (convId === conversationId) {
          setMessages([]);
          setConversationId(null);
          setHasStartedChat(false);
        }
      }, 350);
    },
    [conversationId]
  );

  const startNewConversation = useCallback(() => {
    setMessages([]);
    setConversationId(null);
    setHasStartedChat(false);
  }, []);

  return (
    <ChatContext.Provider
      value={{
        messages,
        conversationId,
        conversations,
        conversationsLoading,
        deletingIds,
        isLoading,
        hasStartedChat,
        send,
        retry,
        loadConversation,
        startNewConversation,
        removeConversation,
        refreshConversations,
      }}
    >
      {children}
    </ChatContext.Provider>
  );
}

export const useChat = () => useContext(ChatContext);