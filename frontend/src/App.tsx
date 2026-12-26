import type { ReactNode } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { useAuth } from './context/auth-context';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { ApiSettingsPage } from './pages/ApiSettingsPage';
import { AuthPage } from './pages/AuthPage';
import { CharacterLibraryPage } from './pages/CharacterLibraryPage';
import { CostMonitoringPage } from './pages/CostMonitoringPage';
import { DashboardPage } from './pages/DashboardPage';
import { LandingPage } from './pages/LandingPage';
import { LanguageManagerPage } from './pages/LanguageManagerPage';
import { ProjectDetailPage } from './pages/ProjectDetailPage';
import { ProjectsLibraryPage } from './pages/ProjectsLibraryPage';
import { PublishingStudioPage } from './pages/PublishingStudioPage';
import { ResearchStudioPage } from './pages/ResearchStudioPage';
import { SceneManagerPage } from './pages/SceneManagerPage';
import { ScriptEditorPage } from './pages/ScriptEditorPage';
import { VideoEditorPage } from './pages/VideoEditorPage';
import { VideoStudioPage } from './pages/VideoStudioPage';
import { VoiceStudioPage } from './pages/VoiceStudioPage';

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#060911] flex items-center justify-center text-sm text-slate-400">
        Verifying session...
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/auth" replace />;
  }

  return <>{children}</>;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/auth" element={<AuthPage />} />

          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <DashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/projects"
            element={
              <ProtectedRoute>
                <ProjectsLibraryPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/projects/:projectId"
            element={
              <ProtectedRoute>
                <ProjectDetailPage />
              </ProtectedRoute>
            }
          />

          {/* Phase 2, 3 & 4 Active Studios */}
          <Route
            path="/studio/research"
            element={
              <ProtectedRoute>
                <ResearchStudioPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/studio/scripts"
            element={
              <ProtectedRoute>
                <ScriptEditorPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/studio/scenes"
            element={
              <ProtectedRoute>
                <SceneManagerPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/studio/characters"
            element={
              <ProtectedRoute>
                <CharacterLibraryPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/studio/video"
            element={
              <ProtectedRoute>
                <VideoStudioPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/studio/voice"
            element={
              <ProtectedRoute>
                <VoiceStudioPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/studio/languages"
            element={
              <ProtectedRoute>
                <LanguageManagerPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/studio/editor"
            element={
              <ProtectedRoute>
                <VideoEditorPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/ops/cost"
            element={
              <ProtectedRoute>
                <CostMonitoringPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/ops/settings"
            element={
              <ProtectedRoute>
                <ApiSettingsPage />
              </ProtectedRoute>
            }
          />

          {/* Phase 5 Publishing & Analytics Studios */}
          <Route
            path="/studio/publishing"
            element={
              <ProtectedRoute>
                <PublishingStudioPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/ops/analytics"
            element={
              <ProtectedRoute>
                <AnalyticsPage />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
