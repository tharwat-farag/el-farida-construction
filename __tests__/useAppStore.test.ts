import AsyncStorage from '@react-native-async-storage/async-storage';

import {
  DEFAULT_COMPANY_SETTINGS,
  DEFAULT_CURRENCY,
  DEFAULT_LANGUAGE,
  STORAGE_KEYS,
} from '../src/constants';
import { secureTokenStorage } from '../src/services/storage';
import { useAppStore } from '../src/store';

describe('useAppStore', () => {
  beforeEach(async () => {
    jest.clearAllMocks();
    await AsyncStorage.clear();
    await secureTokenStorage.clearTokens();
    useAppStore.setState({
      authStatus: 'unauthenticated',
      user: null,
      memberships: [],
      activeCompanyId: null,
      activePermissions: [],
      accessToken: null,
      authError: null,
      isAuthBusy: false,
      companySettings: DEFAULT_COMPANY_SETTINGS,
      language: DEFAULT_LANGUAGE,
      currency: DEFAULT_CURRENCY,
      isHydrated: false,
      isRTLRestartRequired: false,
    });
  });

  it('persists and hydrates language and currency preferences', async () => {
    await useAppStore.getState().setLanguage('ar');
    await useAppStore.getState().setCurrency('SAR');

    expect(AsyncStorage.setItem).toHaveBeenCalledWith(
      STORAGE_KEYS.language,
      'ar',
    );
    expect(AsyncStorage.setItem).toHaveBeenCalledWith(
      STORAGE_KEYS.currency,
      'SAR',
    );

    useAppStore.setState({
      language: DEFAULT_LANGUAGE,
      currency: DEFAULT_CURRENCY,
      isHydrated: false,
    });

    await useAppStore.getState().hydrate();

    const state = useAppStore.getState();
    expect(state.isHydrated).toBe(true);
    expect(state.language).toBe('ar');
    expect(state.currency).toBe('SAR');
  });

  it('stores auth tokens securely via Keychain abstraction, not AsyncStorage', async () => {
    const saved = await secureTokenStorage.saveTokens({
      accessToken: 'access-123',
      refreshToken: 'refresh-456',
    });
    expect(saved).toBe(true);

    const loaded = await secureTokenStorage.getTokens();
    expect(loaded).toEqual({
      accessToken: 'access-123',
      refreshToken: 'refresh-456',
    });

    // Ensure AsyncStorage was never touched for tokens
    expect(AsyncStorage.setItem).not.toHaveBeenCalled();
  });

  it('clears auth state and tokens on logout and handles session expiration', async () => {
    await secureTokenStorage.saveTokens({
      accessToken: 'tok-a',
      refreshToken: 'tok-r',
    });
    useAppStore.setState({
      authStatus: 'authenticated',
      accessToken: 'tok-a',
      activeCompanyId: 'c1',
      activePermissions: ['company.read'],
    });

    useAppStore.getState().markSessionExpired();
    expect(useAppStore.getState().authStatus).toBe('session_expired');
    expect(useAppStore.getState().accessToken).toBeNull();

    await useAppStore.getState().logout();
    expect(useAppStore.getState().authStatus).toBe('unauthenticated');
    expect(await secureTokenStorage.getTokens()).toBeNull();
  });

  it('persists company settings updates', async () => {
    await useAppStore.getState().updateCompanySettings({ phone: '+20100000000' });
    expect(useAppStore.getState().companySettings.phone).toBe('+20100000000');

    useAppStore.setState({
      companySettings: DEFAULT_COMPANY_SETTINGS,
      isHydrated: false,
    });

    await useAppStore.getState().hydrate();
    expect(useAppStore.getState().companySettings.phone).toBe('+20100000000');
  });
});
