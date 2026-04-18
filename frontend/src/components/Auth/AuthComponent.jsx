import React, { useState, useMemo } from "react";
import { useNavigate, Link } from "react-router-dom";
import aboutVideo2 from "/about_video2.mp4";
import {
  Mail, Lock, Eye, EyeOff, LogIn, UserPlus,
  ArrowLeft, KeyRound, ShieldCheck, Check, X,
} from "lucide-react";
import toast, { Toaster } from "react-hot-toast";
import "./auth.css";
import {
  login, register,
  requestPasswordReset, verifyOTP, resetPassword,
  sendVerificationCode, verifyEmailCode,
} from "../../api/auth";
import { useAuth } from "../../context/AuthContext";

// ─── Validation helpers ──────────────────────────────────────────────────────

const isValidEmail = (email) => {
  if (!email || typeof email !== "string") return false;
  // Rule 1: Must be entirely lowercase
  if (email !== email.toLowerCase()) return false;
  // Rule 2: Basic email shape
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return false;
  // Rule 3: Local part cannot be only numbers
  const localPart = email.split("@")[0];
  if (/^\d+$/.test(localPart)) return false;
  // Rule 4: Cannot start with a special character (only letters/numbers allowed at start)
  if (/^[^a-z0-9]/i.test(localPart)) return false;
  // Rule 5: Cannot contain alias tags (+)
  if (localPart.includes("+")) return false;

  // Rule 6: Cannot end with a dot or have an empty TLD
  if (email.endsWith(".")) return false;
  const parts = email.split("@");
  if (parts.length === 2) {
    const domainPart = parts[1];
    if (domainPart.endsWith(".")) return false;
    // Basic check for TLD (must have at least one dot in domain and char after it)
    if (!/^[a-z0-9.-]+\.[a-z]{2,}$/i.test(domainPart)) return false;
  }

  return true;
};

const passwordChecks = [
  { id: "length", label: "At least 8 characters", test: (p) => p.length >= 8 },
  { id: "upper", label: "One uppercase letter", test: (p) => /[A-Z]/.test(p) },
  { id: "lower", label: "One lowercase letter", test: (p) => /[a-z]/.test(p) },
  { id: "number", label: "One number", test: (p) => /\d/.test(p) },
  { id: "special", label: "One special character (@$!%*?&)", test: (p) => /[@$!%*?&]/.test(p) },
];

function getStrength(password) {
  if (!password) return { score: 0, label: "", color: "" };
  const passed = passwordChecks.filter((c) => c.test(password)).length;
  if (passed <= 1) return { score: 1, label: "Very weak", color: "#ef4444" };
  if (passed === 2) return { score: 2, label: "Weak", color: "#f97316" };
  if (passed === 3) return { score: 3, label: "Fair", color: "#eab308" };
  if (passed === 4) return { score: 4, label: "Strong", color: "#22c55e" };
  return { score: 5, label: "Very strong", color: "#10b981" };
}

// ─── Inline validation row ───────────────────────────────────────────────────

function ValidationRow({ passed, label }) {
  return (
    <div className={`validation-row ${passed ? "pass" : "fail"}`}>
      {passed ? <Check size={12} /> : <X size={12} />}
      <span>{label}</span>
    </div>
  );
}

// ─── Email validation indicator ─────────────────────────────────────────────

function EmailValidation({ email }) {
  if (!email) return null;
  const valid = isValidEmail(email);
  return (
    <div className="validation-hint">
      <ValidationRow passed={valid} label={valid ? "Valid email address" : "Enter a valid email (e.g. user@example.com)"} />
    </div>
  );
}

// ─── Password strength + checklist ──────────────────────────────────────────

function PasswordStrength({ password }) {
  if (!password) return null;
  const strength = getStrength(password);

  return (
    <div className="password-strength-wrap">
      {/* Segmented bar */}
      <div className="strength-bar-row">
        {[1, 2, 3, 4, 5].map((seg) => (
          <div
            key={seg}
            className="strength-segment"
            style={{
              background: seg <= strength.score ? strength.color : "rgba(255,255,255,0.1)",
            }}
          />
        ))}
        <span className="strength-label" style={{ color: strength.color }}>
          {strength.label}
        </span>
      </div>

      {/* Individual checks */}
      <div className="validation-hint">
        {passwordChecks.map((c) => (
          <ValidationRow key={c.id} passed={c.test(password)} label={c.label} />
        ))}
      </div>
    </div>
  );
}

// ─── ForgotStep1 ─────────────────────────────────────────────────────────────

function ForgotStep1({ onBack, onNext }) {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [touched, setTouched] = useState(false);

  const emailOk = isValidEmail(email);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setTouched(true);
    if (!emailOk) return;
    setLoading(true);
    try {
      await requestPasswordReset(email);
      toast.success("Check your email for the reset code!");
      onNext(email);
    } catch (err) {
      toast.error(err.message || "Something went wrong");
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="input-form forgot-form">
      <button type="button" className="back-btn" onClick={onBack}>
        <ArrowLeft size={16} /> Back
      </button>
      <div className="intro">
        <div className="forgot-icon-wrap"><KeyRound size={28} color="#FF14A5" /></div>
        <h1 className="intro-title">Forgot Password</h1>
        <p className="intro-desc">Enter your email and we'll send you a 6-digit code.</p>
      </div>
      <div className="fields">
        <div className="field-wrapper">
          <Mail />
          <input type="email" value={email}
            onChange={(e) => { setEmail(e.target.value); setTouched(true); }}
            placeholder="Email Address" required autoComplete="email" />
        </div>
        {touched && <EmailValidation email={email} />}
        <button type="submit" className="submit-btn" disabled={loading}>
          {loading ? <span className="spinner" /> : <>Send Reset Code</>}
        </button>
      </div>
    </form>
  );
}

// ─── ForgotStep2 ─────────────────────────────────────────────────────────────

function ForgotStep2({ email, onBack, onNext }) {
  const [otp, setOtp] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const data = await verifyOTP(email, otp.trim());
      toast.success("Code verified!");
      onNext(data.reset_token);
    } catch (err) {
      toast.error(err.message || "Invalid or expired code");
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="input-form forgot-form">
      <button type="button" className="back-btn" onClick={onBack}>
        <ArrowLeft size={16} /> Back
      </button>
      <div className="intro">
        <div className="forgot-icon-wrap"><ShieldCheck size={28} color="#FF14A5" /></div>
        <h1 className="intro-title">Enter Code</h1>
        <p className="intro-desc">
          We sent a 6-digit code to{" "}
          <strong style={{ color: "rgba(255,255,255,0.8)" }}>{email}</strong>
        </p>
      </div>
      <div className="fields">
        <div className="field-wrapper">
          <KeyRound />
          <input type="text" value={otp}
            onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
            placeholder="000000" required maxLength={6} inputMode="numeric"
            autoComplete="one-time-code"
            style={{ letterSpacing: "0.25em", fontSize: "20px", fontWeight: 700 }} />
        </div>
        <button type="submit" className="submit-btn" disabled={loading || otp.length < 6}>
          {loading ? <span className="spinner" /> : <>Verify Code</>}
        </button>
      </div>
    </form>
  );
}

// ─── ForgotStep3 ─────────────────────────────────────────────────────────────

function ForgotStep3({ resetToken, onDone }) {
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [showCnf, setShowCnf] = useState(false);
  const [loading, setLoading] = useState(false);
  const [touched, setTouched] = useState(false);

  const allChecksPassed = passwordChecks.every((c) => c.test(password));
  const passwordsMatch = password === confirm;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setTouched(true);
    if (!allChecksPassed) return;
    if (!passwordsMatch) return;
    setLoading(true);
    try {
      await resetPassword(resetToken, password);
      toast.success("Password reset! Please sign in.");
      onDone();
    } catch (err) {
      toast.error(err.message || "Reset failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="input-form forgot-form">
      <div className="intro">
        <div className="forgot-icon-wrap"><Lock size={28} color="#FF14A5" /></div>
        <h1 className="intro-title">New Password</h1>
        <p className="intro-desc">Choose a strong password for your account.</p>
      </div>
      <div className="fields">
        <div className="field-wrapper">
          <Lock />
          <input type={showPw ? "text" : "password"} value={password}
            onChange={(e) => { setPassword(e.target.value); setTouched(true); }}
            placeholder="New Password" required autoComplete="new-password" />
          <button type="button" className="password-toggle" onClick={() => setShowPw(!showPw)}>
            {showPw ? <EyeOff /> : <Eye />}
          </button>
        </div>
        {password && <PasswordStrength password={password} />}

        <div className="field-wrapper">
          <Lock />
          <input type={showCnf ? "text" : "password"} value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
            placeholder="Confirm Password" required autoComplete="new-password" />
          <button type="button" className="password-toggle" onClick={() => setShowCnf(!showCnf)}>
            {showCnf ? <EyeOff /> : <Eye />}
          </button>
        </div>
        {confirm && (
          <div className="validation-hint">
            <ValidationRow passed={passwordsMatch} label={passwordsMatch ? "Passwords match" : "Passwords do not match"} />
          </div>
        )}

        <button type="submit" className="submit-btn" disabled={loading}>
          {loading ? <span className="spinner" /> : <>Reset Password</>}
        </button>
      </div>
    </form>
  );
}

// ─── VerifyEmailStep ──────────────────────────────────────────────────────────

function VerifyEmailStep({ email, onBack, onVerified }) {
  const [otp, setOtp] = useState("");
  const [loading, setLoading] = useState(false);
  const [resending, setResending] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      await verifyEmailCode(email, otp.trim());
      toast.success("Email verified!");
      onVerified();
    } catch (err) {
      toast.error(err.message || "Invalid or expired code");
    } finally {
      setLoading(false);
    }
  };

  const handleResend = async () => {
    setResending(true);
    try {
      await sendVerificationCode(email);
      toast.success("New code sent!");
    } catch (err) {
      toast.error(err.message || "Could not resend");
    } finally {
      setResending(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="input-form forgot-form">
      <button type="button" className="back-btn" onClick={onBack}>
        <ArrowLeft size={16} /> Back
      </button>
      <div className="intro">
        <div className="forgot-icon-wrap"><ShieldCheck size={28} color="#FF14A5" /></div>
        <h1 className="intro-title">Verify Email</h1>
        <p className="intro-desc">
          We sent a 6-digit code to{" "}
          <strong style={{ color: "rgba(255,255,255,0.8)" }}>{email}</strong>.
          Enter it below to complete signup.
        </p>
      </div>
      <div className="fields">
        <div className="field-wrapper">
          <KeyRound />
          <input
            type="text"
            value={otp}
            onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
            placeholder="000000"
            required
            maxLength={6}
            inputMode="numeric"
            autoComplete="one-time-code"
            style={{ letterSpacing: "0.25em", fontSize: "20px", fontWeight: 700 }}
          />
        </div>
        <button type="submit" className="submit-btn" disabled={loading || otp.length < 6}>
          {loading ? <span className="spinner" /> : <>Verify & Create Account</>}
        </button>
        <button
          type="button"
          className="forgot-link"
          onClick={handleResend}
          disabled={resending}
          style={{ marginTop: "8px", display: "block", textAlign: "center", width: "100%" }}
        >
          {resending ? "Sending…" : "Resend code"}
        </button>
      </div>
    </form>
  );
}

// ─── Main AuthComponent ───────────────────────────────────────────────────────

export default function AuthComponent() {
  const [view, setView] = useState("login");
  const [forgotEmail, setForgotEmail] = useState("");
  const [forgotResetToken, setForgotResetToken] = useState("");
  const [pendingEmail, setPendingEmail] = useState("");
  const [pendingPassword, setPendingPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [touched, setTouched] = useState({ email: false, password: false, confirm: false });
  const [formData, setFormData] = useState({ email: "", password: "", confirmPassword: "" });
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [termsTouched, setTermsTouched] = useState(false);
  const [apiError, setApiError] = useState("");

  const navigate = useNavigate();
  const { signIn } = useAuth();

  const isLogin = view === "login";

  const resetForm = () => {
    setFormData({ email: "", password: "", confirmPassword: "" });
    setTouched({ email: false, password: false, confirm: false });
    setTermsAccepted(false);
    setTermsTouched(false);
    setApiError("");
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData({ ...formData, [name]: value });
    setTouched({ ...touched, [name === "confirmPassword" ? "confirm" : name]: true });
    setApiError("");
  };

  const emailOk = isValidEmail(formData.email);
  const allPassChecks = passwordChecks.every((c) => c.test(formData.password));
  const passwordsMatch = formData.password === formData.confirmPassword;

  const handleSubmit = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setTouched({ email: true, password: true, confirm: true });

    if (!emailOk) return;

    setLoading(true);

    if (isLogin) {
      try {
        const data = await login(formData.email, formData.password);
        await signIn(data);
        // Don't toast on login, just navigate smoothly
        resetForm();
        setTimeout(() => navigate("/dashboard"), 300);
      } catch (err) {
        setApiError(err.message || "Invalid credentials. Please try again.");
      } finally {
        setLoading(false);
      }
      return;
    }

    // Registration
    setTermsTouched(true);
    if (!allPassChecks || !passwordsMatch || !termsAccepted) {
      setLoading(false);
      return;
    }

    try {
      await sendVerificationCode(formData.email);
      toast.success("Verification code sent to your email!");
      setPendingEmail(formData.email);
      setPendingPassword(formData.password);
      setView("verify-email");
    } catch (err) {
      toast.error(err.message || "Could not send verification email");
    } finally {
      setLoading(false);
    }
  };

  const handleEmailVerified = async () => {
    setLoading(true);
    try {
      const data = await register(pendingEmail, pendingPassword);
      await signIn(data);
      // Smooth internal transition without toast
      resetForm();
      setTimeout(() => navigate("/dashboard"), 300);
    } catch (err) {
      toast.error(err.message || "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  const isForgotView = view.startsWith("forgot");

  const renderRight = () => {
    if (view === "verify-email")
      return (
        <VerifyEmailStep
          email={pendingEmail}
          onBack={() => setView("register")}
          onVerified={handleEmailVerified}
        />
      );

    if (view === "forgot-1")
      return (
        <ForgotStep1
          onBack={() => setView("login")}
          onNext={(email) => { setForgotEmail(email); setView("forgot-2"); }}
        />
      );

    if (view === "forgot-2")
      return (
        <ForgotStep2
          email={forgotEmail}
          onBack={() => setView("forgot-1")}
          onNext={(token) => { setForgotResetToken(token); setView("forgot-3"); }}
        />
      );

    if (view === "forgot-3")
      return (
        <ForgotStep3
          resetToken={forgotResetToken}
          onDone={() => { setView("login"); resetForm(); }}
        />
      );

    return (
      <>
        {!isForgotView && (
          <div className="togglebt">
            <button type="button" className={`loginbt ${isLogin ? "active" : ""}`}
              onClick={() => { setView("login"); resetForm(); }}>
              <LogIn /> Login
            </button>
            <button type="button" className={`registerbt ${!isLogin ? "active" : ""}`}
              onClick={() => { setView("register"); resetForm(); }}>
              <UserPlus /> Register
            </button>
          </div>
        )}

        <form onSubmit={handleSubmit} className="input-form">
          <div className="intro">
            <h1 className="intro-title">
              {isLogin ? "Welcome Back!" : "Create Account"}
            </h1>
            <p className="intro-desc">
              {isLogin
                ? "Enter your credentials to access your account"
                : "Join the E.V.E. community today"}
            </p>
          </div>

          {apiError && (
            <div className="api-error-box">
              <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="12" r="10"></circle>
                <line x1="12" y1="8" x2="12" y2="12"></line>
                <line x1="12" y1="16" x2="12.01" y2="16"></line>
              </svg>
              <span>{apiError}</span>
            </div>
          )}

          <div className="fields">
            {/* Email */}
            <div className="field-wrapper">
              <Mail />
              <input type="email" name="email" value={formData.email}
                onChange={handleInputChange} placeholder="Email Address"
                required autoComplete="email" />
            </div>
            {touched.email && <EmailValidation email={formData.email} />}

            {/* Password */}
            <div className="field-wrapper">
              <Lock />
              <input type={showPassword ? "text" : "password"} name="password"
                value={formData.password} onChange={handleInputChange}
                placeholder="Password" required
                autoComplete={isLogin ? "current-password" : "new-password"} />
              <button type="button" className="password-toggle"
                onClick={() => setShowPassword(!showPassword)}
                aria-label="Toggle password visibility">
                {showPassword ? <EyeOff /> : <Eye />}
              </button>
            </div>

            {/* Password strength — register only */}
            {!isLogin && formData.password && (
              <PasswordStrength password={formData.password} />
            )}

            {/* Confirm password — register only */}
            {!isLogin && (
              <>
                <div className="field-wrapper">
                  <Lock />
                  <input type={showConfirmPassword ? "text" : "password"}
                    name="confirmPassword" value={formData.confirmPassword}
                    onChange={handleInputChange} placeholder="Confirm Password"
                    required minLength={6} autoComplete="new-password" />
                  <button type="button" className="password-toggle"
                    onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                    aria-label="Toggle confirm password visibility">
                    {showConfirmPassword ? <EyeOff /> : <Eye />}
                  </button>
                </div>
                {touched.confirm && formData.confirmPassword && (
                  <div className="validation-hint">
                    <ValidationRow
                      passed={passwordsMatch}
                      label={passwordsMatch ? "Passwords match" : "Passwords do not match"}
                    />
                  </div>
                )}

                {/* Terms & Conditions checkbox */}
                <div className="terms-checkbox-wrap">
                  <label className="terms-checkbox-label">
                    <input
                      type="checkbox"
                      className="terms-checkbox"
                      checked={termsAccepted}
                      onChange={(e) => { setTermsAccepted(e.target.checked); setTermsTouched(true); }}
                    />
                    <span className="terms-checkbox-custom" />
                    <span className="terms-checkbox-text">
                      I agree to the{" "}
                      <Link to="/terms" className="forgot-link" style={{ display: "inline" }}>
                        terms and conditions
                      </Link>
                    </span>
                  </label>
                  {termsTouched && !termsAccepted && (
                    <div className="validation-hint" style={{ marginTop: "4px" }}>
                      <ValidationRow passed={false} label="You must accept the terms and conditions" />
                    </div>
                  )}
                </div>
              </>
            )}

            <button type="submit" className="submit-btn" disabled={loading}>
              {loading ? (
                <span className="spinner" />
              ) : (
                <>
                  {isLogin ? <LogIn /> : <UserPlus />}
                  {isLogin ? "Sign In" : "Continue"}
                </>
              )}
            </button>
          </div>

          {isLogin && (
            <div className="forgot-password">
              <button type="button" className="forgot-link"
                onClick={() => setView("forgot-1")}>
                Forgot Password?
              </button>
            </div>
          )}
        </form>
      </>
    );
  };

  return (
    <div id="authform">
      <Toaster position="top-center" />
      <div className="form">
        <div className="left">
          <video className="auth-video" src={aboutVideo2} autoPlay playsInline muted loop />
        </div>
        <div className="right">{renderRight()}</div>
      </div>
    </div>
  );
}