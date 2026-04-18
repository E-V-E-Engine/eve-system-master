// api/profile.js
import { apiFetch } from "./client";

export const getProfile = () => apiFetch("/api/profile");

export const updateProfile = (data) =>
  apiFetch("/api/profile", {
    method: "PUT",
    body: JSON.stringify(data),
  });

export const uploadAvatar = async (file) => {
  const configuredUrl = import.meta.env.VITE_API_URL;
  const API_BASE = (typeof window !== "undefined" && window.location.origin) 
    ? window.location.origin 
    : (configuredUrl || "http://parvathy.local");

  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE}/api/profile/avatar`, {
    method: "POST",
    credentials: "include",
    body: formData,
  });

  if (!res.ok) {
    let message = "Upload failed";
    try {
      const err = await res.json();
      message = err.detail || err.message || message;
    } catch (_) { }
    throw new Error(message);
  }

  return res.json();
};

export const deleteAvatar = () =>
  apiFetch("/api/profile/avatar", { method: "DELETE" });