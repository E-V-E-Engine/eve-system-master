import React from "react";
import { Link } from "react-router-dom";
import { useRef, useEffect, useState, useCallback, useMemo } from "react";
import { createPortal } from "react-dom";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import "./Dashboard.css";
import {
  Send,
  Paperclip,
  X,
  Plus,
  Loader2,
  Sidebar,
  LogOut,
  Trash2,
  Copy,
  Check,
  MessageSquareHeart,
  Star,
  ChevronDown,
  RefreshCw,
  Download,
  Zap,
  SquareTerminal,
  ArrowDown,
} from "lucide-react";
import { Button } from "../ui/Button";
import { ScrollArea } from "../ui/Scroll-area";
import {
  HandIcon,
  ImageIcon,
  CodeIcon,
  FileIcon,
  DownloadIcon,
} from "@radix-ui/react-icons";

import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "../ui/Sheet";

import { useAuth } from "../../context/AuthContext";
import { useChat, formatConversationDate } from "../../context/ChatContext";

const loadingPhrases = [
  "Analyzing request...",
  "Routing to optimal worker...",
  "Synthesizing context...",
  "Generating response...",
  "Finalizing output...",
];

function RotatingLoadingText() {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    const interval = setInterval(() => {
      setIndex((prev) => (prev + 1) % loadingPhrases.length);
    }, 2500);
    return () => clearInterval(interval);
  }, []);

  return <span className="thinking-text-small">{loadingPhrases[index]}</span>;
}

const welcomeMessages = [
  "Ready to orchestrate intelligence?",
  "What task can I distribute for you today?",
  "Let's optimize your workflow together",
  "Your adaptive AI companion, at your service",
  "Seamless execution starts here",
  "Intelligence, distributed efficiently",
  "Master your tasks with precision",
  "Fault-tolerant intelligence awaits",
  "Let's build something remarkable",
  "Your orchestration engine is ready",
];

const namedGreetings = [
  (name) => `Welcome back, ${name}.`,
  (name) => `Good to see you again, ${name}.`,
  (name) => `Hey ${name}, ready to build something?`,
  (name) => `Hello, ${name}. What are we working on today?`,
  (name) => `${name}! Your orchestration engine is ready.`,
  (name) => `Great to have you back, ${name}.`,
  (name) => `What can I help you with today, ${name}?`,
];

const anonymousGreetings = [
  "Welcome back! Ready to orchestrate intelligence?",
  "Good to see you. What task can I distribute today?",
  "Your adaptive AI companion is ready — what's the mission?",
  "Hey there. Let's build something remarkable.",
  "Intelligence, distributed efficiently. What shall we tackle?",
  "Seamless execution starts here. What do you need?",
];

const quickActions = [
  {
    label: (
      <div className="flex">
        <HandIcon className="qicons mr-2 mt-0.5" /> Say Hi
      </div>
    ),
    prompt: "Hi!",
  },
  {
    label: (
      <div className="flex">
        <ImageIcon className="qicons mr-2 mt-0.5" /> Generate Image
      </div>
    ),
    prompt: "Generate an image of a sunset over mountains",
  },
  {
    label: (
      <div className="flex">
        <CodeIcon className="qicons mr-2 mt-0.5" /> Write Code
      </div>
    ),
    prompt: "Write a Python function to calculate fibonacci numbers",
  },
  {
    label: (
      <div className="flex">
        <FileIcon className="qicons mr-2 mt-0.5" /> Documentation
      </div>
    ),
    prompt: "Write documentation for a REST API login endpoint",
  },
];

// ─── Copy Button ─────────────────────────────────────────────────────────────
// Defined first so it can be safely used inside markdownComponents below.
function CopyButton({ text, className = "" }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      // Primary: Clipboard API (requires HTTPS / localhost)
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
      } else {
        // Fallback: execCommand (works on HTTP and older browsers)
        const el = document.createElement("textarea");
        el.value = text;
        el.style.cssText = "position:fixed;top:-9999px;left:-9999px;opacity:0";
        document.body.appendChild(el);
        el.focus();
        el.select();
        document.execCommand("copy");
        document.body.removeChild(el);
      }
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch (err) {
      console.error("Copy failed:", err);
    }
  };

  return (
    <button
      className={`copy-btn ${className}`}
      onClick={handleCopy}
      title={copied ? "Copied!" : "Copy"}
      type="button"
    >
      {copied ? <Check size={13} /> : <Copy size={13} />}
    </button>
  );
}

// ─── Markdown Components ──────────────────────────────────────────────────────
// Defined AFTER CopyButton so the reference is valid at module parse time.
const markdownComponents = {
  code({ node, inline, className, children, ...props }) {
    const match = /language-(\w+)/.exec(className || "");
    const isBlock = !inline && match;
    if (isBlock) {
      return (
        <div className="code-block-wrapper">
          <div className="code-block-header">
            <span className="code-lang">{match[1]}</span>
            <CopyButton text={String(children).replace(/\n$/, "")} />
          </div>
          <pre className={className}>
            <code className={className} {...props}>
              {children}
            </code>
          </pre>
        </div>
      );
    }
    return (
      <code className={className} {...props}>
        {children}
      </code>
    );
  },
};

function FeedbackModal({ onClose, messageContent, conversationId }) {
  const [rating, setRating] = useState(0);
  const [hovered, setHovered] = useState(0);
  const [message, setMessage] = useState("");
  const [sending, setSending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async () => {
    if (rating === 0) {
      setError("Please select a rating.");
      return;
    }
    setSending(true);
    setError("");
    try {
      const API_BASE = import.meta.env.VITE_API_URL || "";
      const res = await fetch(`${API_BASE}/api/feedback/send`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          rating,
          message,
          conversation_id: conversationId || null,
          ai_message_snippet: messageContent
            ? messageContent.slice(0, 200)
            : null,
        }),
      });
      if (!res.ok) throw new Error("Failed");
      setSent(true);
      setTimeout(onClose, 2000);
    } catch (_) {
      setError("Failed to send. Please try again.");
    } finally {
      setSending(false);
    }
  };

  const labels = ["", "Poor", "Fair", "Good", "Great", "Excellent"];
  return (
    <div className="feedback-overlay" onClick={onClose}>
      <div className="feedback-modal" onClick={(e) => e.stopPropagation()}>
        <button className="feedback-close" onClick={onClose}>
          <X size={15} />
        </button>
        {sent ? (
          <div className="feedback-sent">
            <div className="feedback-sent-icon">
              <Check size={22} style={{ color: "#ff14a5" }} />
            </div>
            <p>Feedback received</p>
            <span>Thanks for helping us improve E.V.E.</span>
          </div>
        ) : (
          <>
            <p className="feedback-label">Response quality</p>
            <h3 className="feedback-title">How did we do?</h3>
            <p className="feedback-subtitle">Your feedback helps us improve.</p>
            <div className="feedback-stars">
              {[1, 2, 3, 4, 5].map((s) => (
                <button
                  key={s}
                  className={`feedback-star ${s <= (hovered || rating) ? "active" : ""}`}
                  onMouseEnter={() => setHovered(s)}
                  onMouseLeave={() => setHovered(0)}
                  onClick={() => setRating(s)}
                  title={labels[s]}
                >
                  <Star
                    size={28}
                    strokeWidth={1.5}
                    fill={s <= (hovered || rating) ? "#ff14a5" : "none"}
                    stroke={
                      s <= (hovered || rating)
                        ? "#ff14a5"
                        : "rgba(255,255,255,0.2)"
                    }
                  />
                </button>
              ))}
            </div>
            <textarea
              className="feedback-textarea"
              placeholder="Anything else to share? (optional)"
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              rows={3}
            />
            {error && <p className="feedback-error">{error}</p>}
            <button
              className="feedback-submit"
              onClick={handleSubmit}
              disabled={sending}
            >
              {sending ? (
                <Loader2 size={14} className="spin" />
              ) : (
                "Submit feedback"
              )}
            </button>
          </>
        )}
      </div>
    </div>
  );
}

function MarkdownContent({ content }) {
  return (
    <div className="message-markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={markdownComponents}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}

function downloadFile(fileData) {
  try {
    const byteCharacters = atob(fileData.content);
    const bytes = new Uint8Array(byteCharacters.length);
    for (let i = 0; i < byteCharacters.length; i++)
      bytes[i] = byteCharacters.charCodeAt(i);
    const blob = new Blob([bytes], { type: fileData.mime_type });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = fileData.filename;
    document.body.appendChild(a);
    a.click();
    URL.revokeObjectURL(url);
    document.body.removeChild(a);
  } catch (e) {
    console.error("Download failed", e);
  }
}

function resolveAvatarUrl(url) {
  if (!url) return null;
  if (url.startsWith("http")) return url;
  if (url.startsWith("data:")) return url;
  const API_BASE = import.meta.env.VITE_API_URL || "";
  return `${API_BASE}${url}`;
}

function formatDividerDate(isoString) {
  if (!isoString) return "";
  const msgDate = new Date(isoString);
  const today = new Date();
  const yesterday = new Date();
  yesterday.setDate(today.getDate() - 1);

  if (msgDate.toDateString() === today.toDateString()) {
    return "Today";
  } else if (msgDate.toDateString() === yesterday.toDateString()) {
    return "Yesterday";
  } else {
    return msgDate.toLocaleDateString("en-US", { month: "short", day: "numeric", year: msgDate.getFullYear() !== today.getFullYear() ? "numeric" : undefined });
  }
}

function MessageBubble({ message, conversationId, userAvatarUrl, onRetry }) {
  const isUser = message.type === "user";
  const isError = message.type === "error";
  let content = message.content ?? "";

  if (
    isError &&
    (content.includes("429") ||
      content.toLowerCase().includes("rate limit") ||
      content.toLowerCase().includes("error with all ai providers") ||
      content.toLowerCase().includes("insufficient_quota"))
  ) {
    content =
      "### 🛑 Daily Limit Reached\nYou have reached your daily conversational limit. \nYour quota will automatically reset tonight at **12:00 AM**.\n\nPlease try again tomorrow! 🌙";
  }

  const [feedbackOpen, setFeedbackOpen] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const urlMatch =
    content.match(/!\[.*?\]\((data:image\/[^)]+)\)/) ||
    content.match(/!\[.*?\]\((https?:\/\/[^\s)]+)\)/) ||
    (content.includes("pollinations.ai") &&
      content
        .slice(0, 200)
        .match(/(https?:\/\/[^\s]+pollinations[^\s]*)/));
  const imageUrl = urlMatch ? urlMatch[1] ?? urlMatch[0] : null;

  return (
    <>
      <div
        className={`message ${isUser ? "user-message" : isError ? "error-message" : "ai-message"
          }`}
      >
        <div className="message-content">
          {!isUser && (
            <div className="message-avatar ai-avatar">
              <img src="/eve.jpeg" alt="EVE" className="avatar-eve" />
            </div>
          )}
          <div className="message-bubble-wrapper">
            <div
              className={`message-bubble ${imageUrl ? "message-bubble--image-only" : ""
                }`}
            >
              {/* Generated image */}
              {!isUser && imageUrl && (
                <div style={{ marginBottom: message.file ? "12px" : "0" }}>
                  <p className="image-label">Generated image:</p>
                  <img
                    src={imageUrl}
                    alt="Generated"
                    className="generated-image"
                    onClick={() => setIsFullscreen(true)}
                    role="button"
                    tabIndex={0}
                    onError={(e) => {
                      e.target.style.display = "none";
                    }}
                  />
                </div>
              )}

              {isUser ? (
                <>
                  {message.is_urgent && (
                    <div className="urgent-badge">
                      <Zap size={10} fill="currentColor" /> Urgent
                    </div>
                  )}
                  {message.target_worker && (
                    <div className="operator-badge">
                      <SquareTerminal size={10} /> EVE-CODE
                    </div>
                  )}
                  {content && <p style={{ whiteSpace: "pre-wrap", margin: 0 }}>{content}</p>}
                  {message.files && message.files.length > 0 && (
                    <div className="user-files-grid">
                      {message.files.map((f, i) => {
                        const ext = f.name.split('.').pop().toLowerCase();
                        const isCode = ['py','js','ts','jsx','tsx','java','c','cpp','cs','go','rb','php','sh','json','yaml','yml','xml','html','css'].includes(ext);
                        const isPdf = ext === 'pdf';
                        const isImg = ['png','jpg','jpeg','gif','webp','svg'].includes(ext);
                        const accent = isPdf ? '#f87171' : isImg ? '#34d399' : isCode ? '#60a5fa' : '#a78bfa';
                        return (
                          <div key={i} className="user-file-card" style={{ borderColor: `${accent}40`, background: `${accent}0d` }}>
                            <div className="user-file-icon" style={{ color: accent }}>
                              <FileIcon size={18} />
                            </div>
                            <div className="user-file-info">
                              <span className="user-file-name" title={f.name}>{f.name}</span>
                              <span className="user-file-meta">{ext.toUpperCase()} · {(f.size / 1024).toFixed(1)} KB</span>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </>
              ) : (
                <>
                  {message.ai_provider && (
                    <div
                      className={`ai-provider-badge provider-${message.ai_provider}`}
                      style={{
                        display: "inline-block",
                        fontSize: "0.75rem",
                        padding: "2px 8px",
                        borderRadius: "12px",
                        marginBottom: "8px",
                        fontWeight: "500",
                        ...(message.ai_provider === "operator"
                          ? {
                            backgroundColor: "rgba(255, 20, 165, 0.15)",
                            color: "#ff14a5",
                            border: "1px solid rgba(255, 20, 165, 0.4)",
                            boxShadow: "0 0 10px rgba(255, 20, 165, 0.2)",
                          }
                          : message.ai_provider === "ollama"
                          ? {
                            backgroundColor: "rgba(147, 51, 234, 0.15)",
                            color: "#d8b4fe",
                            border: "1px solid rgba(147, 51, 234, 0.3)",
                          }
                          : message.ai_provider === "groq"
                            ? {
                              backgroundColor: "rgba(34, 197, 94, 0.15)",
                              color: "#86efac",
                              border: "1px solid rgba(34, 197, 94, 0.3)",
                            }
                            : {
                              backgroundColor: "rgba(239, 68, 68, 0.15)",
                              color: "#fca5a5",
                              border: "1px solid rgba(239, 68, 68, 0.3)",
                            }),
                      }}
                    >
                      {message.ai_provider === "operator"
                        ? "⚡ E.V.E. Operator-Alpha"
                        : message.ai_provider === "ollama"
                        ? "⚡ Kimi K2.5 (Ollama)"
                        : message.ai_provider === "groq"
                          ? "🟢 Groq llama-3.3-70b"
                          : "🔴 Groq Backup"}
                    </div>
                  )}
                  {!imageUrl && <MarkdownContent content={content} />}
                </>
              )}

              {/* Download card */}
              {message.file && (
                <div
                  className="file-attachment-card"
                  onClick={() => downloadFile(message.file)}
                  role="button"
                  tabIndex={0}
                >
                  <div className="file-attachment-icon">
                    <FileIcon style={{ width: 22, height: 22 }} />
                  </div>
                  <div className="file-attachment-info">
                    <span className="file-attachment-name">
                      {message.file.filename}
                    </span>
                    <span className="file-attachment-sub">
                      Click to download document
                    </span>
                  </div>
                  <div className="file-attachment-action">
                    <DownloadIcon style={{ width: 18, height: 18 }} />
                  </div>
                </div>
              )}

              <span className="message-time">{message.timestamp}</span>
            </div>

            {/* Action buttons row */}
            <div
              className={`message-actions ${isUser ? "message-actions--user" : "message-actions--ai"
                }`}
            >
              <CopyButton text={content} />

              {isUser && onRetry && (
                <button
                  className="retry-trigger-btn"
                  onClick={() => onRetry(message)}
                  title="Retry this prompt"
                  type="button"
                >
                  <RefreshCw size={13} />
                </button>
              )}

              {!isUser && !isError && (
                <button
                  className="feedback-trigger-btn"
                  onClick={() => setFeedbackOpen(true)}
                  title="Give feedback"
                  type="button"
                >
                  <MessageSquareHeart size={13} />
                </button>
              )}

              {isError && onRetry && (
                <button
                  className="retry-trigger-btn"
                  onClick={() => onRetry()}
                  title="Retry request"
                  type="button"
                >
                  <RefreshCw size={13} />
                </button>
              )}
            </div>
          </div>

          {isUser && (
            <div className="message-avatar user-avatar">
              {userAvatarUrl ? (
                <img
                  src={userAvatarUrl}
                  alt="You"
                  style={{
                    width: "100%",
                    height: "100%",
                    objectFit: "cover",
                    borderRadius: "inherit",
                  }}
                  onError={(e) => {
                    e.target.style.display = "none";
                  }}
                />
              ) : (
                <span className="avatar-text">You</span>
              )}
            </div>
          )}
        </div>
      </div>

      {feedbackOpen && (
        <FeedbackModal
          onClose={() => setFeedbackOpen(false)}
          messageContent={content}
          conversationId={conversationId}
        />
      )}

      {isFullscreen &&
        imageUrl &&
        createPortal(
          <div
            className="image-modal-overlay"
            onClick={() => setIsFullscreen(false)}
          >
            <button
              className="image-modal-download"
              onClick={(e) => {
                e.stopPropagation();
                const a = document.createElement("a");
                a.href = imageUrl;
                a.download = `EVE_Generated_Image_${Date.now()}.png`;
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
              }}
              title="Download Image"
              type="button"
            >
              <Download size={20} color="white" />
            </button>
            <button
              className="image-modal-close"
              onClick={() => setIsFullscreen(false)}
              title="Close"
              type="button"
            >
              <X size={24} color="white" />
            </button>
            <img
              src={imageUrl}
              alt="Enlarged generated"
              className="image-modal-content"
              onClick={(e) => e.stopPropagation()}
            />
          </div>,
          document.body
        )}
    </>
  );
}

// ─────────────── Dashboard ──────────────────────
export default function Dashboard() {
  const { user, signOut, profile } = useAuth();
  const {
    messages,
    isLoading,
    hasStartedChat,
    conversations,
    conversationId,
    conversationsLoading,
    deletingIds,
    send,
    retry,
    loadConversation,
    startNewConversation,
    removeConversation,
  } = useChat();

  const [inputValue, setInputValue] = useState("");
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [isUrgent, setIsUrgent] = useState(false);
  const [activeOperator, setActiveOperator] = useState(null);
  const [availableOperators, setAvailableOperators] = useState([]);
  const [showOperatorMenu, setShowOperatorMenu] = useState(false);
  const [workspaceFiles, setWorkspaceFiles] = useState([]); // files persisted in the DB workspace
  const [workspaceExpanded, setWorkspaceExpanded] = useState(false);
  const MAX_FILES = 20;

  const greetingIdxRef = useRef(
    Math.floor(Math.random() * namedGreetings.length)
  );
  const anonIdxRef = useRef(
    Math.floor(Math.random() * anonymousGreetings.length)
  );

  const welcomeGreeting = useMemo(() => {
    const name = profile?.full_name?.trim();
    if (name) return namedGreetings[greetingIdxRef.current](name);
    return anonymousGreetings[anonIdxRef.current];
  }, [profile?.full_name]);

  const [currentWelcome] = useState(
    () => welcomeMessages[Math.floor(Math.random() * welcomeMessages.length)]
  );
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [convLoading, setConvLoading] = useState(false);
  const [showScrollButton, setShowScrollButton] = useState(false);
  const [isAutoScroll, setIsAutoScroll] = useState(true);

  const textareaRef = useRef(null);
  const fileInputRef = useRef(null);
  const messagesEndRef = useRef(null);
  const scrollRef = useRef(null);
  const userJustSentRef = useRef(false);

  const userAvatarUrl = resolveAvatarUrl(profile?.pfp_url);

  useEffect(() => {
    document.body.classList.add("dashboard-active");
    return () => document.body.classList.remove("dashboard-active");
  }, []);

  // Fetch active operators periodically
  useEffect(() => {
    let interval;
    const fetchOperators = async () => {
      try {
        const API_BASE = import.meta.env.VITE_API_URL || "";
        const res = await fetch(`${API_BASE}/api/logs/worker-status`);
        if (res.ok) {
          const data = await res.json();
          const agents = data.db_agents || data.workers || [];
          const ops = agents.filter(a => 
               a.status !== "offline" && 
               a.status !== "dead" && 
               (a.specialization === "operator" || (a.name && a.name.toLowerCase().includes("operator")))
          );
          setAvailableOperators(ops);
        }
      } catch (e) { }
    };
    fetchOperators();
    interval = setInterval(fetchOperators, 5000);
    return () => clearInterval(interval);
  }, []);

  // Auto-resize textarea
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 150) + "px";
  }, [inputValue]);

  const scrollToBottom = useCallback((behavior = "smooth") => {
    const el = scrollRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior });
  }, []);

  useEffect(() => {
    if (!hasStartedChat) {
      setShowScrollButton(false);
      return;
    }
    const el = scrollRef.current;
    if (!el) return;
    const check = () => {
      const isAtBottom =
        el.scrollHeight - el.scrollTop - el.clientHeight < 100;
      setIsAutoScroll(isAtBottom);
      setShowScrollButton(!isAtBottom && messages.length > 0);
    };
    check();
    el.addEventListener("scroll", check, { passive: true });
    return () => el.removeEventListener("scroll", check);
  }, [hasStartedChat, messages]);

  useEffect(() => {
    if (!hasStartedChat) return;
    const el = scrollRef.current;
    if (!el) return;
    if (userJustSentRef.current || isAutoScroll) {
      el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
      userJustSentRef.current = false;
    }
  }, [messages, isLoading, hasStartedChat, isAutoScroll]);

  // Fetch workspace file metadata whenever the conversation changes
  useEffect(() => {
    if (!conversationId) { setWorkspaceFiles([]); return; }
    const API_BASE = import.meta.env.VITE_API_URL || "";
    fetch(`${API_BASE}/api/tasks/workspace/${conversationId}`, { credentials: "include" })
      .then(r => r.ok ? r.json() : null)
      .then(data => { if (data) setWorkspaceFiles(data.files || []); })
      .catch(() => {});
  }, [conversationId]);

  const clearWorkspace = useCallback(async () => {
    if (!conversationId) return;
    const API_BASE = import.meta.env.VITE_API_URL || "";
    try {
      await fetch(`${API_BASE}/api/tasks/workspace/${conversationId}`, {
        method: "DELETE", credentials: "include"
      });
      setWorkspaceFiles([]);
    } catch {}
  }, [conversationId]);

  const handleFileChange = (e) => {
    const incoming = Array.from(e.target.files);
    setUploadedFiles((prev) => {
      const combined = [...prev, ...incoming];
      if (combined.length > MAX_FILES) {
        alert(`Maximum ${MAX_FILES} files allowed per message. Only the first ${MAX_FILES} will be kept.`);
        return combined.slice(0, MAX_FILES);
      }
      return combined;
    });
    // Auto-expand workspace panel so user sees their files immediately
    setWorkspaceExpanded(true);
    e.target.value = "";
  };

  const removeFile = (idx) =>
    setUploadedFiles((prev) => prev.filter((_, i) => i !== idx));

  const handleSend = (e) => {
    e?.preventDefault();
    let text = inputValue.trim();
    if ((!text && uploadedFiles.length === 0) || isLoading) return;

    let urgent = isUrgent;
    if (text.startsWith("@imp ") || text.startsWith("@imp\n")) {
      text = text.slice(5).trim();
      urgent = true;
    } else if (text.toLowerCase() === "@imp") {
      return;
    }

    const files = [...uploadedFiles];
    setInputValue("");
    setUploadedFiles([]);
    setIsUrgent(false);
    if (fileInputRef.current) fileInputRef.current.value = "";
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
    userJustSentRef.current = true;
    send(text, files, urgent, activeOperator);
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend(e);
    }
  };

  const handleLoadConversation = useCallback(
    async (convId) => {
      setConvLoading(true);
      setUploadedFiles([]);
      if (fileInputRef.current) fileInputRef.current.value = "";
      try {
        await loadConversation(convId);
      } finally {
        setConvLoading(false);
      }
      setSidebarOpen(false);
    },
    [loadConversation]
  );

  const downloadChatAsTxt = useCallback(() => {
    if (!messages || messages.length === 0) return;

    let text = "=========================================================\n";
    text += "               E.V.E. ORCHESTRATION TRANSCRIPT           \n";
    text += "=========================================================\n\n";

    messages.forEach(m => {
      const sender = m.type === 'user' ? (profile?.full_name || "USER").toUpperCase() : "E.V.E.";
      text += `[${m.timestamp || new Date().toLocaleTimeString()}] ${sender}:\n`;
      text += `---------------------------------------------------------\n`;
      if (m.content) {
        text += `${m.content}\n`;
      }
      if (m.file) {
        text += `\n[📎 Attached Document: ${m.file.filename}]\n`;
      }
      text += `\n\n`;
    });

    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `EVE_Transcript_${new Date().toISOString().replace(/[:.]/g, "-")}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }, [messages, profile]);

  const handleDelete = useCallback(
    async (e, convId) => {
      e.stopPropagation();
      await removeConversation(convId);
    },
    [removeConversation]
  );

  return (
    <div className="dashboard-container">
      {/* ── Sidebar & Header Actions ── */}
      <div className="dashboard-header" style={{ display: 'flex', gap: '8px' }}>
        <Sheet open={sidebarOpen} onOpenChange={setSidebarOpen}>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon" className="hamburger-btn">
              <Sidebar />
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="chat-history-sidebar">
            <SheetHeader>
              <SheetTitle className="history-title">Chat History</SheetTitle>
            </SheetHeader>
            {user && (
              <div className="sidebar-user">
                <span className="sidebar-user-email">{user.email}</span>
                <button
                  className="sidebar-signout flex justify-between"
                  onClick={signOut}
                  type="button"
                >
                  <LogOut className="w-4 h-3 mt-0.5 mr-1.5" /> Log out
                </button>
              </div>
            )}
            <button
              className="new-chat-btn"
              type="button"
              onClick={() => {
                startNewConversation();
                setSidebarOpen(false);
              }}
            >
              <Plus size={16} /> New conversation
            </button>
            <ScrollArea className="history-scroll">
              <div className="history-list">
                {conversationsLoading ? (
                  <div className="history-loading">
                    <span className="loading-dot" />
                    <span className="loading-dot" />
                    <span className="loading-dot" />
                  </div>
                ) : conversations.length === 0 ? (
                  <p className="history-empty">No conversations yet.</p>
                ) : (
                  conversations.map((conv) => (
                    <div
                      key={conv.conversation_id}
                      className={[
                        "history-item",
                        conv.conversation_id === conversationId
                          ? "history-item--active"
                          : "",
                        deletingIds.has(conv.conversation_id)
                          ? "history-item--deleting"
                          : "",
                      ]
                        .filter(Boolean)
                        .join(" ")}
                      onClick={() =>
                        !deletingIds.has(conv.conversation_id) &&
                        handleLoadConversation(conv.conversation_id)
                      }
                    >
                      <div className="history-item-top">
                        <div className="history-item-title">
                          {conv.preview
                            ? conv.preview.slice(0, 48) +
                            (conv.preview.length > 48 ? "…" : "")
                            : "New conversation"}
                        </div>
                        <button
                          className="history-delete-btn"
                          type="button"
                          onClick={(e) =>
                            handleDelete(e, conv.conversation_id)
                          }
                          disabled={deletingIds.has(conv.conversation_id)}
                        >
                          {deletingIds.has(conv.conversation_id) ? (
                            <Loader2 size={13} className="spin" />
                          ) : (
                            <Trash2 size={13} />
                          )}
                        </button>
                      </div>
                      <div className="history-item-meta">
                        <span>
                          {formatConversationDate(conv.last_updated)}
                        </span>
                        <span className="history-item-count">
                          {conv.message_count} messages
                        </span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </ScrollArea>
          </SheetContent>
        </Sheet>

        {/* ── Download Chat Button ── */}
        {hasStartedChat && (
          <Button
            variant="ghost"
            size="icon"
            className="download-chat-btn hamburger-btn"
            onClick={downloadChatAsTxt}
            style={{ marginLeft: '10px' }}
            title="Export Chat History as TXT"
          >
            <Download size={18} />
          </Button>
        )}
      </div>

      {/* ── Chat area ── */}
      <div className="chat-content">
        {convLoading ? (
          <div className="conv-loading-screen">
            <div className="conv-loading-dots">
              <span className="loading-dot" />
              <span className="loading-dot" />
              <span className="loading-dot" />
            </div>
            <p className="conv-loading-text">Loading conversation…</p>
          </div>
        ) : !hasStartedChat ? (
          <div className="welcome-screen">
            <h1 className="welcome-text">{welcomeGreeting}</h1>
            <p className="welcome-subtitle">{currentWelcome}</p>
            <div className="video-container">
              <video
                className="agent-video"
                autoPlay
                loop
                muted
                playsInline
                src="/agent.mp4"
              />
            </div>
            <div className="quick-actions">
              {quickActions.map((qa, idx) => (
                <button
                  key={idx}
                  className="quick-action-chip"
                  type="button"
                  onClick={() => {
                    // Send the quick action instantly
                    send(qa.prompt, [...uploadedFiles], isUrgent, activeOperator);
                    
                    // Clear inputs just in case there was residual text or files
                    setInputValue("");
                    setUploadedFiles([]);
                    setIsUrgent(false);
                    if (fileInputRef.current) fileInputRef.current.value = "";
                    if (textareaRef.current) textareaRef.current.style.height = "auto";
                    userJustSentRef.current = true;
                  }}
                >
                  {qa.label}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div ref={scrollRef} className="messages-container">
            <div className="messages-inner">
              {messages.map((msg, idx) => {
                const prevMsg = idx > 0 ? messages[idx - 1] : null;
                const currentDateStr = formatDividerDate(msg.rawDate);
                const prevDateStr = prevMsg ? formatDividerDate(prevMsg.rawDate) : null;
                const showDivider = currentDateStr && currentDateStr !== prevDateStr;

                return (
                  <React.Fragment key={msg.id}>
                    {showDivider && (
                      <div className="time-divider">
                        <span>{currentDateStr}</span>
                      </div>
                    )}
                    <MessageBubble
                      message={msg}
                      conversationId={conversationId}
                      userAvatarUrl={userAvatarUrl}
                      onRetry={retry}
                    />
                  </React.Fragment>
                );
              })}
              {isLoading && (
                <div className="message ai-message">
                  <div className="message-content">
                    <div className="message-avatar ai-avatar">
                      <img src="/eve.jpeg" alt="EVE" className="avatar-eve" />
                    </div>
                    <div className="message-bubble skeleton-bubble">
                      <div className="skeleton-content typing-indicator">
                        <span className="typing-cursor">▌</span>
                      </div>
                      <div className="thinking-status">
                        <Loader2 size={13} className="spin thinking-spinner-small" />
                        <RotatingLoadingText />
                      </div>
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          </div>
        )}
      </div>


      {/* ── Workspace panel (saved files only) ── */}
      {workspaceFiles.length > 0 && (
        <div className="workspace-panel">
          <div className="workspace-panel-header" onClick={() => setWorkspaceExpanded(v => !v)}>
            <span className="workspace-panel-title">
              <FileIcon style={{ marginRight: 6, verticalAlign: 'middle' }} />
              Workspace
              <span className="workspace-count-badge">
                {workspaceFiles.length > 0 && (
                  <span className="ws-badge ws-badge--saved">{workspaceFiles.length} saved</span>
                )}
              </span>
            </span>
            <span className="workspace-panel-actions">
              <button
                className="ws-clear-btn"
                type="button"
                title="Clear workspace"
                onClick={(e) => { e.stopPropagation(); clearWorkspace(); }}
              >
                <X size={12} /> Clear
              </button>
              <ChevronDown
                size={14}
                style={{ transform: workspaceExpanded ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s' }}
              />
            </span>
          </div>

          {workspaceExpanded && (
            <div className="workspace-files-grid">
              {workspaceFiles.map((file, idx) => (
                <div key={`saved-${idx}`} className="ws-file-chip ws-file-chip--saved">
                  <span className="ws-file-name" title={file.filename}>{file.filename}</span>
                  <span className="ws-file-size">{((file.file_size || 0) / 1024).toFixed(1)}KB</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ── Input bar ── */}
      <div className={`input-area${isUrgent ? " input-area--urgent" : ""}${activeOperator ? " input-area--evecode" : ""}`}>
        {showScrollButton && (
          <button 
            className="scroll-to-bottom-chip" 
            onClick={() => scrollToBottom("smooth")}
            type="button"
          >
            <ArrowDown size={14} /> Scroll to bottom
          </button>
        )}

      {/* Hidden file input — outside form so clicks never trigger submit */}
          <input
            id={`file-upload-${conversationId || "new"}`}
            ref={fileInputRef}
            type="file"
            multiple
            style={{ display: "none" }}
            onChange={handleFileChange}
          />

        {/* ── Pending file strip ── lives inside fixed input-area so it's always visible */}
        {uploadedFiles.length > 0 && (
          <div className="pending-files-strip pending-files-strip--inline">
            <span className="pending-files-label"><Paperclip size={12} /> {uploadedFiles.length} file{uploadedFiles.length > 1 ? 's' : ''} to send</span>
            <div className="pending-files-chips">
              {uploadedFiles.map((file, idx) => (
                <div key={`pending-${idx}`} className="pending-file-chip">
                  <span className="pending-file-name" title={file.name}>{file.name}</span>
                  <span className="pending-file-size">{(file.size / 1024).toFixed(1)}KB</span>
                  <button
                    type="button"
                    className="pending-file-remove"
                    onClick={() => removeFile(idx)}
                    title="Remove"
                  >
                    <X size={10} />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        <form onSubmit={handleSend} className={`input-form${activeOperator ? " chat-input--evecode-form" : ""}`}>

          <div className="attach-btn-wrapper">
            <button
              type="button"
              className={`attach-btn${uploadedFiles.length > 0 ? ' attach-btn--has-files' : ''}`}
              title={""} /* Removed native title to replace with custom tooltip */
              onClick={(e) => { e.preventDefault(); fileInputRef.current?.click(); }}
              style={{ position: 'relative' }}
            >
              <Paperclip size={18} />
              {uploadedFiles.length > 0 && (
                <span style={{
                  position: 'absolute',
                  top: '-6px',
                  right: '-6px',
                  width: '16px',
                  height: '16px',
                  borderRadius: '50%',
                  background: '#fbbf24',
                  color: '#000',
                  fontSize: '9px',
                  fontWeight: '800',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  lineHeight: 1,
                }}>
                  {uploadedFiles.length}
                </span>
              )}
            </button>
            <div className="attach-tooltip">Attach files (max 20)</div>
          </div>

          <button
            type="button"
            className={`urgent-btn${isUrgent ? " urgent-btn--active" : ""}`}
            onClick={() => setIsUrgent((v) => !v)}
            title={
              isUrgent
                ? "Urgent mode ON — click to disable"
                : "Mark as urgent task"
            }
          >
            <Zap size={16} />
          </button>

          <div className="relative">
            <button
              type="button"
              className={`urgent-btn eve-btn${activeOperator ? " eve-btn--active" : ""}`}
              onClick={() => setShowOperatorMenu((v) => !v)}
              title={activeOperator ? `Target: ${activeOperator}` : "Select Target Laptop"}
            >
              <SquareTerminal size={16} />
            </button>
            {showOperatorMenu && (
              <div className="absolute bottom-full mb-2 right-0 bg-[#0f1623] border border-slate-700/50 rounded-lg shadow-2xl py-2 w-56 z-50">
                <div className="text-xs px-3 pb-2 text-slate-500 border-b border-slate-800 mb-2 font-mono">REMOTE EXECUTION:</div>
                <button 
                  type="button"
                  className={`w-full text-left px-4 py-2 hover:bg-[#151e32] transition text-sm ${!activeOperator ? "text-cyan-400 font-bold" : "text-slate-400"}`}
                  onClick={() => { setActiveOperator(null); setShowOperatorMenu(false); }}
                >
                  (Auto Routing)
                </button>
                {availableOperators.length === 0 && (
                   <div className="px-4 py-3 text-xs text-slate-500 italic">No operators online</div>
                )}
                {availableOperators.map(op => (
                  <button
                    key={op.id || op.name}
                    type="button"
                    className={`w-full text-left px-4 py-2 hover:bg-[#151e32] transition text-sm flex items-center justify-between ${activeOperator === (op.name || op.id) ? "text-orange-400 font-bold" : "text-slate-300"}`}
                    onClick={() => { setActiveOperator(op.name || op.id); setShowOperatorMenu(false); }}
                  >
                    <div className="flex items-center gap-2">
                       <div className="relative flex items-center justify-center">
                         <span className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${(op.status||'').toLowerCase() === "busy" ? "bg-yellow-400" : "bg-green-500 relative z-10"}`} />
                         {(op.status||'').toLowerCase() !== "busy" && (
                           <span className="animate-ping absolute inline-flex h-2.5 w-2.5 rounded-full bg-green-400 opacity-75"></span>
                         )}
                       </div>
                       <span className="truncate">{op.name || op.id}</span>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>

          <textarea
            ref={textareaRef}
            rows={1}
            placeholder={
              activeOperator
                ? `⚡ Command ${activeOperator} (Local)...`
                : isUrgent 
                ? "⚡ Type your urgent task..." 
                : "Message E.V.E..."
            }
            value={inputValue}
            onChange={(e) => {
              setInputValue(e.target.value);
              e.target.style.height = "auto";
              e.target.style.height = Math.min(e.target.scrollHeight, 150) + "px";
            }}
            onKeyDown={handleKeyDown}
            className={`chat-input${activeOperator ? " chat-input--evecode" : ""}`}
            style={{ resize: "none", overflowY: inputValue.length > 0 ? "auto" : "hidden" }}
            data-testid="chat-input"
            disabled={isLoading}
          />

          <button
            type="submit"
            className="send-button"
            disabled={
              isLoading || (!inputValue.trim() && uploadedFiles.length === 0)
            }
          >
            {isLoading ? (
              <Loader2 size={18} className="spin" />
            ) : (
              <Send size={18} />
            )}
          </button>
        </form>
        {/* ── AI Disclaimer ── */}
        <p className="ai-disclaimer">
          E.V.E. can make mistakes. AI&#8209;generated content may be inaccurate — verify important information.
        </p>
      </div>
    </div>
  );
}