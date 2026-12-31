import AsyncStorage from '@react-native-async-storage/async-storage';

const memoryFallback = new Map<string, string>();

const isStorageErrorFallbackNeeded = (error: unknown): boolean => {
  if (!(error instanceof Error)) {
    return false;
  }

  return (
    error.message.includes('AsyncStorage is null') ||
    error.message.includes('NativeModule')
  );
};

export const storageService = {
  async getItem(key: string): Promise<string | null> {
    try {
      return await AsyncStorage.getItem(key);
    } catch (error) {
      if (isStorageErrorFallbackNeeded(error)) {
        return memoryFallback.get(key) ?? null;
      }
      return null;
    }
  },

  async setItem(key: string, value: string): Promise<boolean> {
    try {
      await AsyncStorage.setItem(key, value);
      memoryFallback.set(key, value);
      return true;
    } catch (error) {
      if (isStorageErrorFallbackNeeded(error)) {
        memoryFallback.set(key, value);
        return true;
      }
      return false;
    }
  },

  async removeItem(key: string): Promise<boolean> {
    try {
      await AsyncStorage.removeItem(key);
      memoryFallback.delete(key);
      return true;
    } catch (error) {
      if (isStorageErrorFallbackNeeded(error)) {
        memoryFallback.delete(key);
        return true;
      }
      return false;
    }
  },

  async getJSON<T>(key: string): Promise<T | null> {
    const raw = await this.getItem(key);
    if (!raw) {
      return null;
    }

    try {
      return JSON.parse(raw) as T;
    } catch {
      return null;
    }
  },

  async setJSON<T>(key: string, value: T): Promise<boolean> {
    try {
      const serialized = JSON.stringify(value);
      return await this.setItem(key, serialized);
    } catch {
      return false;
    }
  },

  async clearAll(): Promise<boolean> {
    try {
      await AsyncStorage.clear();
      memoryFallback.clear();
      return true;
    } catch (error) {
      if (isStorageErrorFallbackNeeded(error)) {
        memoryFallback.clear();
        return true;
      }
      return false;
    }
  },
};
