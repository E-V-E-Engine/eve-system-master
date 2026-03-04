import React from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

/**
 * AdminRoute — protects pages that only admins should see.
 *
 * How it works:
 *   The backend /auth/me endpoint now returns { is_admin: true/false }
 *   derived from the user's role column in the database.
 *
 *   To make a user an admin, run this SQL once on your database:
 *     UPDATE users SET role = 'admin' WHERE email = 'your@email.com';
 *
 *   That's it — no code changes, no redeploy needed to change who is admin.
 */
const AdminRoute = ({ children }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-[#0b1220]">
        <div className="text-cyan-400 font-mono text-sm animate-pulse">
          [ AUTHENTICATING... ]
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  // Primary check: backend-provided is_admin flag (from role column)
  if (user.is_admin === true) {
    return children;
  }

  // Fallback: VITE_ADMIN_EMAIL env var (only needed if backend doesn't
  // return is_admin yet — remove this once your DB role is set correctly)
  const adminEmail = import.meta.env.VITE_ADMIN_EMAIL;
  if (adminEmail && user.email === adminEmail) {
    return children;
  }

  // Not an admin
  return <Navigate to="/dashboard" replace />;
};

export default AdminRoute;