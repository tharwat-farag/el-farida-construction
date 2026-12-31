import { diagnosticsService } from '../diagnostics/diagnosticsService';
import { API_CONFIG, isBackendConfigured } from './apiConfig';

export class ApiError extends Error {
  public readonly statusCode: number;
  public readonly code: string;
  public readonly details?: unknown;

  constructor(
    message: string,
    statusCode = 0,
    code = 'API_ERROR',
    details?: unknown,
  ) {
    super(message);
    this.name = 'ApiError';
    this.statusCode = statusCode;
    this.code = code;
    this.details = details;
  }
}

export interface RequestOptions {
  headers?: Record<string, string>;
  timeoutMs?: number;
  signal?: AbortSignal;
  skipAuth?: boolean;
}

type TokenProvider = () => Promise<string | null> | string | null;
type UnauthorizedHandler = () => Promise<boolean>;

let authTokenProvider: TokenProvider | null = null;
let unauthorizedHandler: UnauthorizedHandler | null = null;

export const setAuthTokenProvider = (provider: TokenProvider | null): void => {
  authTokenProvider = provider;
};

export const setUnauthorizedHandler = (
  handler: UnauthorizedHandler | null,
): void => {
  unauthorizedHandler = handler;
};

const buildUrl = (path: string): string => {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return `${API_CONFIG.baseUrl}${normalizedPath}`;
};

const extractErrorMessage = (payload: unknown, statusCode: number): string => {
  if (payload && typeof payload === 'object') {
    const record = payload as {
      error?: { message?: string };
      detail?: string;
    };
    if (record.error?.message) {
      return record.error.message;
    }
    if (typeof record.detail === 'string') {
      return record.detail;
    }
  }
  return `Request failed with status ${statusCode}`;
};

const request = async <T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  body?: unknown,
  options?: RequestOptions,
  hasRetried = false,
): Promise<T> => {
  if (!isBackendConfigured()) {
    throw new ApiError(
      'Backend API URL is not configured.',
      0,
      'BACKEND_NOT_CONFIGURED',
    );
  }

  const controller = new AbortController();
  const timeoutMs = options?.timeoutMs ?? API_CONFIG.timeoutMs;
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  const token =
    !options?.skipAuth && authTokenProvider ? await authTokenProvider() : null;
  const requestId = diagnosticsService.generateRequestId();
  const headers: Record<string, string> = {
    ...API_CONFIG.defaultHeaders,
    'X-Request-ID': requestId,
    'X-Correlation-ID': requestId,
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options?.headers,
  };

  try {
    const response = await fetch(buildUrl(path), {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: options?.signal ?? controller.signal,
    });

    const contentType = response.headers.get('content-type') ?? '';
    const isJson = contentType.includes('application/json');
    const payload = isJson ? await response.json() : await response.text();

    if (
      response.status === 401 &&
      !options?.skipAuth &&
      !hasRetried &&
      unauthorizedHandler
    ) {
      const refreshed = await unauthorizedHandler();
      if (refreshed) {
        return request<T>(method, path, body, options, true);
      }
    }

    if (!response.ok) {
      const serverReqId = response.headers.get('x-request-id') ?? requestId;
      const msg = extractErrorMessage(payload, response.status);
      if (__DEV__) {
        console.warn('[API]', method, path, response.status, msg);
      }
      if (!path.startsWith('/diagnostics/')) {
        diagnosticsService
          .record({
            severity: response.status >= 500 ? 'CRITICAL' : response.status >= 400 ? 'WARNING' : 'ERROR',
            source: 'api',
            module: path.split('/')[1] || 'api',
            operation: `${method} ${path}`,
            error_code: `HTTP_${response.status}`,
            message: msg,
            request_id: serverReqId,
            correlation_id: requestId,
          })
          .catch(() => {});
      }
      const errorCode =
        response.status === 401
          ? 'UNAUTHORIZED'
          : response.status === 403
            ? 'FORBIDDEN'
            : response.status >= 500
              ? 'SERVER_ERROR'
              : 'HTTP_ERROR';
      throw new ApiError(msg, response.status, errorCode, payload);
    }

    return payload as T;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }

    if (error instanceof Error && error.name === 'AbortError') {
      if (__DEV__) {
        console.warn('[API]', method, buildUrl(path), 'TIMEOUT', `${timeoutMs}ms`);
      }
      throw new ApiError('Request timed out.', 408, 'TIMEOUT');
    }

    const rawMessage =
      error instanceof Error ? error.message : 'Network request failed.';
    const lowerMsg = rawMessage.toLowerCase();
    const isRefused =
      lowerMsg.includes('econnrefused') ||
      lowerMsg.includes('connection refused') ||
      lowerMsg.includes('failed to connect');
    const code = isRefused ? 'CONNECTION_REFUSED' : 'NETWORK_ERROR';

    if (__DEV__) {
      console.warn('[API]', method, buildUrl(path), code, rawMessage);
    }

    throw new ApiError(rawMessage, 0, code, error);
  } finally {
    clearTimeout(timer);
  }
};

export const apiClient = {
  get: <T>(path: string, options?: RequestOptions) =>
    request<T>('GET', path, undefined, options),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>('POST', path, body, options),
  put: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>('PUT', path, body, options),
  patch: <T>(path: string, body?: unknown, options?: RequestOptions) =>
    request<T>('PATCH', path, body, options),
  delete: <T>(path: string, options?: RequestOptions) =>
    request<T>('DELETE', path, undefined, options),
};
