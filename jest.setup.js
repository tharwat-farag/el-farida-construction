/* eslint-env jest */

jest.mock('@react-native-async-storage/async-storage', () => {
  const store = new Map();

  return {
    __esModule: true,
    default: {
      getItem: jest.fn(async key => (store.has(key) ? store.get(key) : null)),
      setItem: jest.fn(async (key, value) => {
        store.set(key, String(value));
      }),
      removeItem: jest.fn(async key => {
        store.delete(key);
      }),
      clear: jest.fn(async () => {
        store.clear();
      }),
      getAllKeys: jest.fn(async () => Array.from(store.keys())),
      multiGet: jest.fn(async keys =>
        keys.map(key => [key, store.has(key) ? store.get(key) : null]),
      ),
      multiSet: jest.fn(async entries => {
        entries.forEach(([key, value]) => store.set(key, String(value)));
      }),
      multiRemove: jest.fn(async keys => {
        keys.forEach(key => store.delete(key));
      }),
    },
  };
});

jest.mock('react-native-keychain', () => {
  const keychainStore = new Map();

  return {
    ACCESSIBLE: {
      WHEN_UNLOCKED_THIS_DEVICE_ONLY: 'AccessibleWhenUnlockedThisDeviceOnly',
    },
    setGenericPassword: jest.fn(async (username, password, options) => {
      const key = options?.service || 'default';
      keychainStore.set(key, { username, password });
      return { service: key, storage: 'mock' };
    }),
    getGenericPassword: jest.fn(async options => {
      const key = options?.service || 'default';
      return keychainStore.get(key) || false;
    }),
    resetGenericPassword: jest.fn(async options => {
      const key = options?.service || 'default';
      keychainStore.delete(key);
      return true;
    }),
  };
});

jest.mock('@react-native-vector-icons/ionicons/static', () => {
  const React = require('react');
  const { Text } = require('react-native');

  return {
    Ionicons: ({ name, ...props }) => React.createElement(Text, props, name),
  };
});

jest.mock('react-native-safe-area-context', () => {
  const React = require('react');
  const { View } = require('react-native');
  const inset = { top: 0, right: 0, bottom: 0, left: 0 };
  const frame = { x: 0, y: 0, width: 390, height: 844 };
  const SafeAreaInsetsContext = React.createContext(inset);
  const SafeAreaFrameContext = React.createContext(frame);

  return {
    SafeAreaInsetsContext,
    SafeAreaFrameContext,
    SafeAreaProvider: ({ children }) =>
      React.createElement(
        SafeAreaFrameContext.Provider,
        { value: frame },
        React.createElement(
          SafeAreaInsetsContext.Provider,
          { value: inset },
          children,
        ),
      ),
    SafeAreaConsumer: ({ children }) => children(inset),
    SafeAreaView: ({ children, ...props }) =>
      React.createElement(View, props, children),
    useSafeAreaInsets: () => inset,
    useSafeAreaFrame: () => frame,
    initialWindowMetrics: {
      frame,
      insets: inset,
    },
  };
});

jest.mock('react-native-blob-util', () => {
  const mockFetch = jest.fn();
  return {
    __esModule: true,
    default: {
      fs: {
        dirs: { CacheDir: '/mock/cache' },
        exists: jest.fn(async () => false),
        unlink: jest.fn(async () => undefined),
        stat: jest.fn(async () => ({ size: '2048' })),
      },
      android: {
        actionViewIntent: jest.fn(async () => undefined),
      },
      config: jest.fn(() => ({ fetch: mockFetch })),
      __mockFetch: mockFetch,
    },
  };
});

jest.mock('react-native-share', () => ({
  __esModule: true,
  default: {
    open: jest.fn(async () => ({ success: true })),
  },
}));
