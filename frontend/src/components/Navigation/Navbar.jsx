// components/Navbar/Navbar.jsx
import "./navbar.css";
import React, { useState, useEffect, useRef } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { TextAlignJustify, X, LogOut, Settings, Power } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import UserProfile from "../UserProfile/UserProfile";

/* ─── Custom EVE Dialog ─────────────────────────────────────── */
function EveDialog({ type, message, onConfirm, onClose }) {
  useEffect(() => {
    const esc = (e) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [onClose]);

  const isDanger = type === "confirm";

  /* ── colour tokens ── */
  const shimmer   = isDanger ? "rgba(220,38,38,0.65)"   : "rgba(255,20,165,0.5)";
  const outerGlow = isDanger ? "rgba(220,38,38,0.06)"   : "rgba(255,20,165,0.04)";
  const ringClr   = isDanger ? "rgba(220,38,38,0.12)"   : "rgba(255,20,165,0.08)";
  const btnBg     = isDanger ? "rgba(220,38,38,0.14)"   : "rgba(255,20,165,0.12)";
  const btnBorder = isDanger ? "rgba(220,38,38,0.32)"   : "rgba(255,20,165,0.25)";
  const btnHoverBg     = isDanger ? "rgba(220,38,38,0.26)"  : "rgba(255,20,165,0.22)";
  const btnHoverBorder = isDanger ? "rgba(220,38,38,0.55)"  : "rgba(255,20,165,0.5)";
  const eyebrow   = isDanger ? "SYSTEM OVERRIDE"        : "SYSTEM NOTICE";

  return (
    <div
      onClick={onClose}
      style={{
        position: "fixed", inset: 0, zIndex: 9999,
        background: "rgba(0,0,0,0.60)",
        backdropFilter: "blur(8px)",
        display: "flex", alignItems: "center", justifyContent: "center",
        padding: 16,
        animation: "evd-in 0.2s ease-out",
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          position: "relative",
          background: "rgba(4,10,22,0.97)",
          border: "1px solid rgba(255,255,255,0.07)",
          borderRadius: 22,
          padding: "32px 28px 28px",
          width: "100%", maxWidth: 380,
          boxShadow: `0 0 0 1px ${ringClr}, 0 24px 64px rgba(0,0,0,0.65), 0 0 60px ${outerGlow}`,
          animation: "evd-up 0.28s cubic-bezier(0.22,1,0.36,1)",
          overflow: "hidden",
        }}
      >
        {/* Top shimmer line — same trick as feedback-modal::before */}
        <div style={{
          position: "absolute", top: 0, left: 22, right: 22, height: 1,
          background: `linear-gradient(90deg, transparent, ${shimmer}, transparent)`,
          borderRadius: 1,
        }} />

        {/* Close × */}
        <button
          onClick={onClose}
          style={{
            position: "absolute", top: 14, right: 14,
            background: "none", border: "none",
            color: "rgba(255,255,255,0.25)", cursor: "pointer",
            padding: 4, borderRadius: 6,
            display: "flex", alignItems: "center",
            transition: "color 0.18s, background 0.18s",
            fontSize: 16, lineHeight: 1,
          }}
          onMouseEnter={(e) => { e.currentTarget.style.color = "rgba(255,255,255,0.7)"; e.currentTarget.style.background = "rgba(255,255,255,0.06)"; }}
          onMouseLeave={(e) => { e.currentTarget.style.color = "rgba(255,255,255,0.25)"; e.currentTarget.style.background = "none"; }}
          aria-label="Close"
        >✕</button>

        {/* Eyebrow label */}
        <p style={{
          fontFamily: "'Manrope', sans-serif",
          fontSize: 10, fontWeight: 600,
          letterSpacing: "0.1em", textTransform: "uppercase",
          color: isDanger ? "rgba(248,113,113,0.7)" : "rgba(255,255,255,0.3)",
          margin: "0 0 8px",
        }}>
          {eyebrow}
        </p>

        {/* Title */}
        <p style={{
          fontFamily: "'Manrope', sans-serif",
          fontSize: 18, fontWeight: 700,
          color: "#fff",
          margin: "0 0 5px", lineHeight: 1.3,
        }}>
          {isDanger ? "Confirm Power Off" : "System Notice"}
        </p>

        {/* Subtitle / message */}
        <p style={{
          fontFamily: "'Manrope', sans-serif",
          fontSize: 13, lineHeight: 1.65,
          color: "rgba(255,255,255,0.38)",
          margin: "0 0 26px",
        }}>
          {message}
        </p>

        {/* Action button(s) */}
        {isDanger ? (
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {/* Confirm — full-width, styled like feedback-submit */}
            <button
              onClick={() => { onConfirm?.(); onClose(); }}
              style={{
                width: "100%", padding: "12px",
                background: btnBg,
                border: `1px solid ${btnBorder}`,
                borderRadius: 12,
                color: "rgba(255,255,255,0.88)",
                fontFamily: "'Manrope', sans-serif",
                fontSize: 14, fontWeight: 600,
                letterSpacing: "0.02em",
                cursor: "pointer",
                transition: "background 0.2s, border-color 0.2s, color 0.2s, transform 0.18s",
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.background = btnHoverBg;
                e.currentTarget.style.borderColor = btnHoverBorder;
                e.currentTarget.style.color = "#fff";
                e.currentTarget.style.transform = "translateY(-1px)";
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.background = btnBg;
                e.currentTarget.style.borderColor = btnBorder;
                e.currentTarget.style.color = "rgba(255,255,255,0.88)";
                e.currentTarget.style.transform = "translateY(0)";
              }}
            >
              Yes, Kill the System
            </button>

            {/* Cancel — ghost secondary */}
            <button
              onClick={onClose}
              style={{
                width: "100%", padding: "11px",
                background: "none",
                border: "1px solid rgba(255,255,255,0.08)",
                borderRadius: 12,
                color: "rgba(255,255,255,0.35)",
                fontFamily: "'Manrope', sans-serif",
                fontSize: 13, fontWeight: 500,
                cursor: "pointer",
                transition: "background 0.18s, color 0.18s",
              }}
              onMouseEnter={(e) => { e.currentTarget.style.background = "rgba(255,255,255,0.05)"; e.currentTarget.style.color = "rgba(255,255,255,0.65)"; }}
              onMouseLeave={(e) => { e.currentTarget.style.background = "none"; e.currentTarget.style.color = "rgba(255,255,255,0.35)"; }}
            >
              Cancel
            </button>
          </div>
        ) : (
          /* Info variant — single full-width button */
          <button
            onClick={() => { onConfirm?.(); onClose(); }}
            style={{
              width: "100%", padding: "12px",
              background: btnBg,
              border: `1px solid ${btnBorder}`,
              borderRadius: 12,
              color: "rgba(255,255,255,0.88)",
              fontFamily: "'Manrope', sans-serif",
              fontSize: 14, fontWeight: 600,
              letterSpacing: "0.02em",
              cursor: "pointer",
              transition: "background 0.2s, border-color 0.2s, color 0.2s, transform 0.18s",
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.background = btnHoverBg;
              e.currentTarget.style.borderColor = btnHoverBorder;
              e.currentTarget.style.color = "#fff";
              e.currentTarget.style.transform = "translateY(-1px)";
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.background = btnBg;
              e.currentTarget.style.borderColor = btnBorder;
              e.currentTarget.style.color = "rgba(255,255,255,0.88)";
              e.currentTarget.style.transform = "translateY(0)";
            }}
          >
            Got it
          </button>
        )}
      </div>

      <style>{`
        @keyframes evd-in { from { opacity: 0; } to { opacity: 1; } }
        @keyframes evd-up { from { transform: translateY(10px) scale(0.98); opacity: 0; } to { transform: translateY(0) scale(1); opacity: 1; } }
      `}</style>
    </div>
  );
}
/* ─────────────────────────────────────────────────────────────── */

export default function Navbar() {
  const [menuOpen, setMenuOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [dialog, setDialog] = useState(null); // { type, message, onConfirm }
  const location = useLocation();
  const navigate = useNavigate();
  const active = location.pathname;
  const userMenuRef = useRef(null);

  const { user, profile, loading, signOut } = useAuth();

  useEffect(() => {
    const handler = (e) => {
      if (userMenuRef.current && !userMenuRef.current.contains(e.target))
        setUserMenuOpen(false);
    };
    if (userMenuOpen) document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, [userMenuOpen]);

  useEffect(() => {
    setUserMenuOpen(false);
    setMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (menuOpen && window.innerWidth <= 768)
      document.body.classList.add("menu-open");
    else document.body.classList.remove("menu-open");
    return () => document.body.classList.remove("menu-open");
  }, [menuOpen]);

  const showDialog = (type, message, onConfirm) =>
    setDialog({ type, message, onConfirm });
  const closeDialog = () => setDialog(null);

  const handleLogout = async () => {
    try {
      await signOut();
      setUserMenuOpen(false);
      setMenuOpen(false);
      navigate("/home");
    } catch (err) {
      console.error("Logout failed:", err);
    }
  };

  const handleKillSwitch = () => {
    showDialog(
      "confirm",
      "You are about to instantly kill the entire backend system. All active connections and workers will be terminated. This action cannot be undone.",
      async () => {
        try {
          const API_BASE = import.meta.env.VITE_API_URL || "";
          const response = await fetch(`${API_BASE}/api/system/kill`, { method: "POST" });
          if (response.ok) {
            showDialog("info", "Shutdown command sent successfully. The backend is now going offline.");
          } else {
            showDialog("info", "Failed to send shutdown command. Please try again.");
          }
        } catch {
          showDialog("info", "Backend is offline or unreachable.");
        }
      }
    );
  };

  const openProfile = () => {
    setUserMenuOpen(false);
    setMenuOpen(false);
    setProfileOpen(true);
  };

  const toggleMenu = () => {
    setMenuOpen((p) => !p);
    setUserMenuOpen(false);
  };

  const AvatarBadge = ({ size = 28 }) => {
    const [imgError, setImgError] = useState(false);
    const API_BASE = import.meta.env.VITE_API_URL || "";
    const resolveUrl = (url) => {
      if (!url) return null;
      if (url.startsWith("http")) return url;
      if (url.startsWith("data:")) return url;
      return `${API_BASE}${url}`;
    };

    if (profile?.pfp_url && !imgError) {
      return (
        <img
          src={resolveUrl(profile.pfp_url)}
          alt="avatar"
          className="nav-avatar-img"
          style={{ width: size, height: size, borderRadius: 8, objectFit: "cover" }}
          onError={() => setImgError(true)}
        />
      );
    }
    const initials = profile?.full_name
      ? profile.full_name.split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase()
      : (user?.email?.[0] || "U").toUpperCase();
    return (
      <span
        className="nav-avatar-initials"
        style={{ width: size, height: size, fontSize: size * 0.38 }}
        aria-hidden="true"
      >
        {initials}
      </span>
    );
  };

  const displayName = profile?.full_name || user?.email || "";
  const shortName =
    displayName.length > 20 ? displayName.slice(0, 18) + "…" : displayName;

  const renderAuthSection = () => {
    if (loading) {
      return (
        <div
          className="nav-link-skeleton"
          style={{
            width: 100, height: 20,
            background: "rgba(255,255,255,0.1)",
            borderRadius: 4, opacity: 0.6,
          }}
        />
      );
    }

    if (!user) {
      return (
        <Link
          to="/login"
          className={`nav-link ${active === "/login" ? "active" : ""}`}
          onClick={() => setMenuOpen(false)}
        >
          Get Started
        </Link>
      );
    }

    return (
      <>
        <Link
          to="/dashboard"
          className={`nav-link ${active === "/dashboard" ? "active" : ""}`}
          onClick={() => setMenuOpen(false)}
        >
          Dashboard
        </Link>

        {user.email === "ignite.techteam33@gmail.com" && (
          <>
            <Link
              to="/master"
              className={`nav-link ${active === "/master" ? "active" : ""}`}
              onClick={() => setMenuOpen(false)}
            >
              Master
            </Link>

            <Link
              to="/agents"
              className={`nav-link ${active.includes("/agent") ? "active" : ""}`}
              onClick={() => setMenuOpen(false)}
              title="Agent Terminals"
            >
              Agents
            </Link>

            <button
              type="button"
              className="nav-link kill-switch-btn"
              onClick={handleKillSwitch}
              title="Kill Backend System"
            >
              <Power size={18} />
            </button>
          </>
        )}

        <div className="user-dropdown" ref={userMenuRef}>
          <button
            type="button"
            onClick={() => setUserMenuOpen((p) => !p)}
            aria-haspopup="true"
            aria-expanded={userMenuOpen}
          >
            <AvatarBadge size={26} />
            <span>{shortName}</span>
          </button>

          {userMenuOpen && (
            <div className="user-menu">
              <button type="button" onClick={openProfile} className="user-menu-profile">
                <Settings size={15} />
                Edit Profile
              </button>
              <div className="user-menu-separator" />
              <button type="button" onClick={handleLogout} className="user-menu-logout">
                <LogOut size={15} />
                Logout
              </button>
            </div>
          )}
        </div>
      </>
    );
  };

  return (
    <>
      <div id="navbar" className={menuOpen ? "expanded" : ""}>
        <div className="brand">
          <div className="brand-name">
            <h1>
              <Link to="/home">E.v.e</Link>
            </h1>
          </div>

          <div className={`brand-links ${menuOpen ? "open" : ""}`}>
            <Link
              to="/home"
              className={`nav-link ${active === "/home" ? "active" : ""}`}
              onClick={() => setMenuOpen(false)}
            >
              Home
            </Link>

            <Link
              to="/about"
              className={`nav-link ${active === "/about" ? "active" : ""}`}
              onClick={() => setMenuOpen(false)}
            >
              About
            </Link>

            {renderAuthSection()}
          </div>

          <button
            type="button"
            className="navbar-toggler"
            onClick={toggleMenu}
            aria-label="Toggle menu"
            aria-expanded={menuOpen}
          >
            {menuOpen ? <X /> : <TextAlignJustify />}
          </button>
        </div>
      </div>

      {profileOpen && <UserProfile onClose={() => setProfileOpen(false)} />}

      {dialog && (
        <EveDialog
          type={dialog.type}
          message={dialog.message}
          onConfirm={dialog.onConfirm}
          onClose={closeDialog}
        />
      )}
    </>
  );
}
