import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';

export type DiagnosticSeverity = 'DEBUG' | 'INFO' | 'WARNING' | 'ERROR' | 'CRITICAL';

export interface LocalDiagnosticEvent {
  error_id: string;
  request_id?: string;
  correlation_id?: string;
  fingerprint: string;
  severity: DiagnosticSeverity;
  source: 'mobile' | 'api' | 'navigation' | 'boundary' | 'global';
  module?: string;
  screen?: string;
  operation?: string;
  error_code?: string;
  message: string;
  stack_trace?: string;
  app_version: string;
  platform: string;
  occurrence_count: number;
  first_seen_at: string;
  last_seen_at: string;
  synced: boolean;
  retry_count: number;
}

const STORAGE_KEY = '@elfarida/diagnostics_events_v1';
const LAST_SYNC_KEY = '@elfarida/diagnostics_last_sync_v1';
const MAX_LOCAL_EVENTS = 250;
const MAX_RETRIES = 3;
const APP_VERSION = '0.12.1';

const SECRET_PATTERN =
  /(bearer\s+[A-Za-z0-9\-._~+/]+=*|"?(password|access_token|refresh_token|secret_key|token|authorization)"?\s*[:=]\s*"?[^"\s,}]+"?)/gi;

export const redactSensitive = (text?: string): string => {
  if (!text) {
    return '';
  }
  return text.replace(SECRET_PATTERN, '[REDACTED]');
};

const makeId = (prefix: string): string =>
  `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;

const makeFingerprint = (
  source: string,
  moduleName: string | undefined,
  code: string | undefined,
  message: string,
): string => `${source}|${moduleName ?? ''}|${code ?? ''}|${message.slice(0, 120)}`;

let initialized = false;
let memoryCache: LocalDiagnosticEvent[] | null = null;
let syncInFlight = false;

const loadEvents = async (): Promise<LocalDiagnosticEvent[]> => {
  if (memoryCache) {
    return memoryCache;
  }
  try {
    const raw = await AsyncStorage.getItem(STORAGE_KEY);
    memoryCache = raw ? (JSON.parse(raw) as LocalDiagnosticEvent[]) : [];
  } catch {
    memoryCache = [];
  }
  return memoryCache;
};

const persistEvents = async (events: LocalDiagnosticEvent[]): Promise<void> => {
  const trimmed = events.slice(0, MAX_LOCAL_EVENTS);
  memoryCache = trimmed;
  try {
    await AsyncStorage.setItem(STORAGE_KEY, JSON.stringify(trimmed));
  } catch {
    // Storage full or unavailable — keep in memory for this session.
  }
};

export const diagnosticsService = {
  generateRequestId(): string {
    return makeId('req');
  },

  installGlobalHandlers(): void {
    if (initialized) {
      return;
    }
    initialized = true;
    const errorUtils = (
      globalThis as unknown as {
        ErrorUtils?: {
          getGlobalHandler: () => (err: unknown, isFatal?: boolean) => void;
          setGlobalHandler: (h: (err: unknown, isFatal?: boolean) => void) => void;
        };
      }
    ).ErrorUtils;

    if (errorUtils?.setGlobalHandler) {
      const prev = errorUtils.getGlobalHandler();
      errorUtils.setGlobalHandler((error: unknown, isFatal?: boolean) => {
        const errObj = error instanceof Error ? error : new Error(String(error));
        this.record({
          severity: isFatal ? 'CRITICAL' : 'ERROR',
          source: 'global',
          module: 'runtime',
          error_code: isFatal ? 'FATAL_JS_ERROR' : 'UNHANDLED_JS_ERROR',
          message: errObj.message,
          stack_trace: errObj.stack,
        });
        if (prev) {
          prev(error, isFatal);
        }
      });
    }
  },

  async record(input: {
    severity: DiagnosticSeverity;
    source: LocalDiagnosticEvent['source'];
    module?: string;
    screen?: string;
    operation?: string;
    error_code?: string;
    message: string;
    stack_trace?: string;
    request_id?: string;
    correlation_id?: string;
  }): Promise<LocalDiagnosticEvent> {
    const now = new Date().toISOString();
    const safeMsg = redactSensitive(input.message);
    const safeStack = input.stack_trace ? redactSensitive(input.stack_trace) : undefined;
    const fp = makeFingerprint(input.source, input.module, input.error_code, safeMsg);
    const events = await loadEvents();
    const idx = events.findIndex(e => e.fingerprint === fp);

    let saved: LocalDiagnosticEvent;
    if (idx >= 0) {
      const prev = events[idx];
      saved = {
        ...prev,
        occurrence_count: prev.occurrence_count + 1,
        last_seen_at: now,
        request_id: input.request_id ?? prev.request_id,
        correlation_id: input.correlation_id ?? prev.correlation_id,
        synced: false,
      };
      events.splice(idx, 1);
      events.unshift(saved);
    } else {
      saved = {
        error_id: makeId('ERR'),
        request_id: input.request_id,
        correlation_id: input.correlation_id ?? input.request_id,
        fingerprint: fp,
        severity: input.severity,
        source: input.source,
        module: input.module,
        screen: input.screen,
        operation: input.operation,
        error_code: input.error_code,
        message: safeMsg,
        stack_trace: safeStack,
        app_version: APP_VERSION,
        platform: `${Platform.OS} ${String(Platform.Version)}`,
        occurrence_count: 1,
        first_seen_at: now,
        last_seen_at: now,
        synced: false,
        retry_count: 0,
      };
      events.unshift(saved);
    }

    await persistEvents(events);
    return saved;
  },

  async listLocal(): Promise<LocalDiagnosticEvent[]> {
    return [...(await loadEvents())];
  },

  async getLastSync(): Promise<string | null> {
    try {
      return await AsyncStorage.getItem(LAST_SYNC_KEY);
    } catch {
      return null;
    }
  },

  async clearLocal(): Promise<void> {
    memoryCache = [];
    try {
      await AsyncStorage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore storage error
    }
  },

  async syncPending(
    uploader: (batch: { events: Record<string, unknown>[] }) => Promise<unknown>,
  ): Promise<{ uploaded: number; failed: number }> {
    if (syncInFlight) {
      return { uploaded: 0, failed: 0 };
    }
    syncInFlight = true;
    try {
      const events = await loadEvents();
      const pending = events.filter(e => !e.synced && e.retry_count < MAX_RETRIES).slice(0, 50);
      if (pending.length === 0) {
        return { uploaded: 0, failed: 0 };
      }
      try {
        await uploader({
          events: pending.map(e => ({
            error_id: e.error_id,
            request_id: e.request_id,
            correlation_id: e.correlation_id,
            fingerprint: e.fingerprint,
            severity: e.severity,
            source: e.source,
            module: e.module,
            screen: e.screen,
            operation: e.operation,
            error_code: e.error_code,
            message: e.message,
            stack_trace: e.stack_trace,
            app_version: e.app_version,
            platform: e.platform,
            timestamp: e.last_seen_at,
          })),
        });
        const pendingIds = new Set(pending.map(p => p.error_id));
        const updated = events.map(e => (pendingIds.has(e.error_id) ? { ...e, synced: true } : e));
        await persistEvents(updated);
        await AsyncStorage.setItem(LAST_SYNC_KEY, new Date().toISOString());
        return { uploaded: pending.length, failed: 0 };
      } catch {
        const pendingIds = new Set(pending.map(p => p.error_id));
        const updated = events.map(e =>
          pendingIds.has(e.error_id) ? { ...e, retry_count: e.retry_count + 1 } : e,
        );
        await persistEvents(updated);
        return { uploaded: 0, failed: pending.length };
      }
    } finally {
      syncInFlight = false;
    }
  },

  formatExportJson(events: LocalDiagnosticEvent[]): string {
    return JSON.stringify(
      { exported_at: new Date().toISOString(), app_version: APP_VERSION, count: events.length, events },
      null,
      2,
    );
  },

  formatExportText(events: LocalDiagnosticEvent[]): string {
    return events
      .map(
        e =>
          `[${e.last_seen_at}] [${e.severity}] ${e.error_id} (x${e.occurrence_count}) req=${e.request_id ?? '-'} ${e.source}/${e.module ?? '-'}: ${e.message}`,
      )
      .join('\n');
  },
};
