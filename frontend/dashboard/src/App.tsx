import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Toaster } from 'react-hot-toast';
import { AnimatePresence } from 'framer-motion';

import { useAuthStore } from './store/authStore';
import Layout from './components/Layout';
import LoadingScreen from './components/ui/LoadingScreen';
import ProtectedRoute from './components/auth/ProtectedRoute';

// Lazy load pages for code splitting
const Dashboard      = lazy(() => import('./pages/Dashboard'));
const Patients       = lazy(() => import('./pages/Patients'));
const PatientDetail  = lazy(() => import('./pages/PatientDetail'));
const RiskPrediction = lazy(() => import('./pages/RiskPrediction'));
const Federated      = lazy(() => import('./pages/FederatedLearning'));
const Simulation     = lazy(() => import('./pages/Simulation'));
const Analytics      = lazy(() => import('./pages/Analytics'));
const ModelRegistry  = lazy(() => import('./pages/ModelRegistry'));
const Settings       = lazy(() => import('./pages/Settings'));
const Login          = lazy(() => import('./pages/Login'));
const NotFound       = lazy(() => import('./pages/NotFound'));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60 * 5,      // 5 minutes
      gcTime: 1000 * 60 * 30,         // 30 minutes
      retry: (failureCount, error: any) => {
        if (error?.response?.status === 401) return false;
        return failureCount < 3;
      },
      refetchOnWindowFocus: false,
    },
  },
});

export default function App() {
  const isAuthenticated = useAuthStore(s => s.isAuthenticated);

  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AnimatePresence mode="wait">
          <Suspense fallback={<LoadingScreen />}>
            <Routes>
              {/* Public routes */}
              <Route path="/login" element={
                isAuthenticated ? <Navigate to="/" replace /> : <Login />
              } />

              {/* Protected routes */}
              <Route element={<ProtectedRoute />}>
                <Route element={<Layout />}>
                  <Route index element={<Dashboard />} />
                  <Route path="patients"          element={<Patients />} />
                  <Route path="patients/:id"      element={<PatientDetail />} />
                  <Route path="predict"           element={<RiskPrediction />} />
                  <Route path="federated"         element={<Federated />} />
                  <Route path="simulation"        element={<Simulation />} />
                  <Route path="analytics"         element={<Analytics />} />
                  <Route path="models"            element={<ModelRegistry />} />
                  <Route path="settings"          element={<Settings />} />
                </Route>
              </Route>

              <Route path="*" element={<NotFound />} />
            </Routes>
          </Suspense>
        </AnimatePresence>
      </BrowserRouter>

      <Toaster
        position="top-right"
        toastOptions={{
          duration: 4000,
          style: {
            background: '#1e293b',
            color: '#f1f5f9',
            border: '1px solid #334155',
            borderRadius: '8px',
            fontSize: '0.875rem',
          },
          success: { iconTheme: { primary: '#22c55e', secondary: '#fff' } },
          error:   { iconTheme: { primary: '#ef4444', secondary: '#fff' } },
        }}
      />
    </QueryClientProvider>
  );
}
