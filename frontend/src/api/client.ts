import axios, { AxiosError } from 'axios';
import type {
  ApiErrorEnvelope,
  ComplaintDetail,
  ComplaintFilterParams,
  ComplaintListResponse,
  TokenResponse,
  TrendsResponse,
} from './types';

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').trim().replace(/\/+$/, '');

let currentToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setAuthToken(token: string | null): void {
  currentToken = token;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
});

// Attach JWT wristband to every outgoing request automatically.
apiClient.interceptors.request.use((config) => {
  if (currentToken) {
    config.headers.Authorization = `Bearer ${currentToken}`;
  }
  return config;
});

// If any protected endpoint rejects our token (401), log out automatically.
apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorEnvelope>) => {
    const requestUrl = error.config?.url ?? '';
    const isLoginRequest = requestUrl.includes('/auth/token');
    if (error.response?.status === 401 && !isLoginRequest && unauthorizedHandler) {
      unauthorizedHandler();
    }
    return Promise.reject(error);
  },
);

export function extractApiErrorMessage(err: unknown, fallback: string): string {
  if (!API_BASE_URL) {
    return 'API base URL is not configured (set VITE_API_BASE_URL).';
  }
  if (axios.isAxiosError<ApiErrorEnvelope>(err)) {
    const serverMessage = err.response?.data?.error?.message;
    if (serverMessage) {
      return serverMessage;
    }
    if (err.code === 'ECONNABORTED') {
      return 'The request timed out. Please try again.';
    }
    if (!err.response) {
      return 'Cannot reach the API server. Check that the backend is running.';
    }
  }
  return fallback;
}

function cleanParams(
  raw: Record<string, string | number | undefined>,
): Record<string, string | number> {
  const result: Record<string, string | number> = {};
  for (const [key, value] of Object.entries(raw)) {
    if (value !== undefined && value !== '') {
      result[key] = value;
    }
  }
  return result;
}

export async function loginRequest(email: string, password: string): Promise<TokenResponse> {
  const form = new URLSearchParams();
  form.set('username', email.trim());
  form.set('password', password);
  const { data } = await apiClient.post<TokenResponse>('/auth/token', form, {
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  });
  return data;
}

export async function fetchTrends(
  filters: ComplaintFilterParams = {},
  topIssues = 10,
): Promise<TrendsResponse> {
  const { data } = await apiClient.get<TrendsResponse>('/trends', {
    params: cleanParams({
      product: filters.product,
      issue: filters.issue,
      state: filters.state,
      theme: filters.theme,
      date_from: filters.date_from,
      date_to: filters.date_to,
      top_issues: topIssues,
    }),
  });
  return data;
}

export async function fetchComplaints(
  filters: ComplaintFilterParams = {},
  page = 1,
  pageSize = 25,
): Promise<ComplaintListResponse> {
  const { data } = await apiClient.get<ComplaintListResponse>('/complaints', {
    params: cleanParams({
      product: filters.product,
      issue: filters.issue,
      state: filters.state,
      theme: filters.theme,
      q: filters.q,
      date_from: filters.date_from,
      date_to: filters.date_to,
      page,
      page_size: pageSize,
    }),
  });
  return data;
}

export async function fetchComplaintDetail(complaintId: string): Promise<ComplaintDetail> {
  const { data } = await apiClient.get<ComplaintDetail>(
    `/complaints/${encodeURIComponent(complaintId)}`,
  );
  return data;
}
