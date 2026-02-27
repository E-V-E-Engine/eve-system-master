import { Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import ProtectedRoute from "./routes/ProtectedRoute";
import AdminRoute from "./routes/AdminRoute";
import GuestRoute from "./routes/GuestRoute";
import React from "react";

import Navbar from "./components/Navigation/Navbar";
import Footer from "./components/Footer/Footer";
import Main from "./components/Home/Main";
import About from "./components/About/About";
import AuthComponent from "./components/Auth/AuthComponent";
import ChatDashboard from "./components/Chat/Dashboard";
import ScrollToTop from "./components/ScrollToTop";
import { ChatProvider } from "./context/ChatContext";
import TermsAndConditions from "./components/Legal/TermsAndConditions";

import MasterDashboard from "./pages/DashBoard";
import AgentsHub from "./pages/AgentsHub";
import CodingAgent from "./pages/CodingAgent";
import DocumentationAgent from "./pages/DocumentationAgent";
import AnalysisAgent from "./pages/AnalysisAgent";
import MiscAgent from "./pages/MiscAgent";

export default function App() {
  return (
    <div className="app">
      <AuthProvider>
        <ChatProvider>
          <ScrollToTop />
          <Navbar />

          <main className="app-main">
            <Routes>

              {/* Root redirect */}
              <Route path="/" element={<Navigate to="/home" replace />} />

              {/* Public */}
              <Route path="/home" element={<Main />} />
              <Route path="/about" element={<About />} />
              <Route path="/terms" element={<TermsAndConditions />} />

              {/* Guest-only */}
              <Route
                path="/login"
                element={
                  <GuestRoute>
                    <AuthComponent />
                  </GuestRoute>
                }
              />

              {/* Protected Chat Dashboard */}
              <Route
                path="/dashboard"
                element={
                  <ProtectedRoute>
                    <ChatDashboard />
                  </ProtectedRoute>
                }
              />

              {/* 🔥 MASTER CONTROLLER */}
              <Route
                path="/master"
                element={
                  <AdminRoute>
                    <MasterDashboard />
                  </AdminRoute>
                }
              />

              {/* 🔥 AGENT TERMINALS HUB */}
              <Route
                path="/agents"
                element={
                  <AdminRoute>
                    <AgentsHub />
                  </AdminRoute>
                }
              />

              {/* 🔥 AGENT TERMINALS */}
              <Route
                path="/agent/coding"
                element={
                  <AdminRoute>
                    <CodingAgent />
                  </AdminRoute>
                }
              />

              <Route
                path="/agent/documentation"
                element={
                  <AdminRoute>
                    <DocumentationAgent />
                  </AdminRoute>
                }
              />

              <Route
                path="/agent/analysis"
                element={
                  <AdminRoute>
                    <AnalysisAgent />
                  </AdminRoute>
                }
              />

              <Route
                path="/agent/misc"
                element={
                  <AdminRoute>
                    <MiscAgent />
                  </AdminRoute>
                }
              />

              {/* Catch-all */}
              <Route path="*" element={<Navigate to="/home" replace />} />

            </Routes>
          </main>

          <Footer />
        </ChatProvider>
      </AuthProvider>
    </div>
  );
}