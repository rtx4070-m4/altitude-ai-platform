import axios, { AxiosInstance, AxiosResponse } from 'axios';
import { useAuthStore } from '../store/authStore';

const BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

// ─── Create Axios Instance ────────────────────────────────────────

export const apexApi: AxiosInstance = axios.create({
  baseURL: BASE_URL,
  timeout: 30_000,
  headers: {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
    'X-APEX-Client': 'dashboard/1.0.0',
  },
});

// ─── Request Interceptor: Attach JWT ─────────────────────────────

apexApi.interceptors.request.use(
  (config) => {
    const token = useAuthStore.getState().accessToken;
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// ─── Response Interceptor: Token Refresh ─────────────────────────

let isRefreshing = false;
let failedQueue: Array<{ resolve: (v: unknown) => void; reject: (r: unknown) => void }> = [];

const processQueue = (error: Error | null, token: string | null) => {
  failedQueue.forEach(({ resolve, reject }) => {
    if (error) reject(error);
    else resolve(token);
  });
  failedQueue = [];
};

apexApi.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    if (error.response?.status === 401 && !originalRequest._retry) {
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        }).then(token => {
          originalRequest.headers.Authorization = `Bearer ${token}`;
          return apexApi(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      const refreshToken = useAuthStore.getState().refreshToken;
      if (!refreshToken) {
        useAuthStore.getState().clearAuth();
        window.location.href = '/login';
        return Promise.reject(error);
      }

      try {
        const response = await axios.post(`${BASE_URL}/api/v1/auth/refresh`, {
          refresh_token: refreshToken,
        });
        const { access_token } = response.data;
        useAuthStore.getState().updateToken(access_token);
        processQueue(null, access_token);
        originalRequest.headers.Authorization = `Bearer ${access_token}`;
        return apexApi(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError as Error, null);
        useAuthStore.getState().clearAuth();
        window.location.href = '/login';
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

// ─── Typed API Methods ────────────────────────────────────────────

export const api = {
  // Auth
  auth: {
    login:   (email: string, password: string) =>
      apexApi.post('/api/v1/auth/login', { email, password }),
    logout:  () => apexApi.post('/api/v1/auth/logout'),
    refresh: (refreshToken: string) =>
      apexApi.post('/api/v1/auth/refresh', { refresh_token: refreshToken }),
  },

  // Patients
  patients: {
    list:         (params?: Record<string, unknown>) => apexApi.get('/api/v1/patients', { params }),
    get:          (id: string) => apexApi.get(`/api/v1/patients/${id}`),
    create:       (data: unknown) => apexApi.post('/api/v1/patients', data),
    update:       (id: string, data: unknown) => apexApi.put(`/api/v1/patients/${id}`, data),
    getVitals:    (id: string, params?: unknown) => apexApi.get(`/api/v1/patients/${id}/vitals`, { params }),
    getLabs:      (id: string) => apexApi.get(`/api/v1/patients/${id}/labs`),
    getRisk:      (id: string) => apexApi.get(`/api/v1/patients/${id}/risk`),
    getFhir:      (id: string) => apexApi.get(`/api/v1/patients/${id}/fhir`),
    recordVitals: (id: string, data: unknown) => apexApi.post(`/api/v1/patients/${id}/vitals`, data),
  },

  // Predictions
  predictions: {
    risk:  (data: unknown) => apexApi.post('/api/v1/predict/risk', data),
    batch: (data: unknown) => apexApi.post('/api/v1/predict/batch', data),
    models: () => apexApi.get('/api/v1/predict/models'),
  },

  // Federated Learning
  federated: {
    startSession: (config: unknown) => apexApi.post('/api/v1/federated/sessions', config),
    getRound:     (id: string)       => apexApi.get(`/api/v1/federated/rounds/${id}`),
    submitGradient: (roundId: string, formData: FormData) =>
      apexApi.post(`/api/v1/federated/rounds/${roundId}/submit`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      }),
    listNodes:    () => apexApi.get('/api/v1/federated/nodes'),
    history:      (modelName?: string) =>
      apexApi.get('/api/v1/federated/history', { params: { model_name: modelName } }),
    privacyBudget: () => apexApi.get('/api/v1/federated/privacy-budget'),
  },

  // Simulation
  simulation: {
    run:    (params: unknown) => apexApi.post('/api/v1/simulation/run', params),
    get:    (id: string)      => apexApi.get(`/api/v1/simulation/${id}`),
  },

  // Analytics
  analytics: {
    cohort: (params?: unknown) => apexApi.get('/api/v1/analytics/cohort', { params }),
    trends: (params?: unknown) => apexApi.get('/api/v1/analytics/trends', { params }),
  },

  // Training
  training: {
    start:  (config: unknown) => apexApi.post('/api/v1/models/train', config),
    jobs:   ()                => apexApi.get('/api/v1/models/jobs'),
    getJob: (id: string)      => apexApi.get(`/api/v1/models/jobs/${id}`),
  },
};
