// context/AuthContext.jsx
import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { getMe, logout } from "../api/auth";
import { getProfile, updateProfile, uploadAvatar, deleteAvatar } from "../api/profile";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user,    setUser]    = useState(null);
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);

  
  useEffect(() => {
    getMe()
      .then((u) => {
        setUser(u);
        return getProfile();
      })
      .then(setProfile)
      .catch(() => {
        setUser(null);
        setProfile(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const fetchProfile = useCallback(async () => {
    try {
      const data = await getProfile();
      setProfile(data);
      return data;
    } catch (_) {
      setProfile(null);
    }
  }, []);

  
  const signIn = useCallback(async (userObj) => {
   
    setUser(userObj);
    
    setProfile(null);
    try {
      const data = await getProfile();
      setProfile(data);
    } catch (_) {
      setProfile(null);
    }
  }, []);

  const signOut = useCallback(async () => {
    await logout();
    setUser(null);
    setProfile(null);
  }, []);

 
  const saveProfile = useCallback(async (data) => {
    const updated = await updateProfile(data);
    setProfile(updated);
    return updated;
  }, []);

 
  const saveAvatar = useCallback(async (file) => {
    const result = await uploadAvatar(file);
    setProfile((prev) => ({ ...prev, pfp_url: result.pfp_url }));
    return result;
  }, []);

  const removeAvatar = useCallback(async () => {
    const result = await deleteAvatar();
    setProfile((prev) => ({ ...prev, pfp_url: null }));
    return result;
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        profile,
        setProfile,
        loading,
        signIn,
        signOut,
        fetchProfile,
        saveProfile,
        saveAvatar,
        removeAvatar,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);