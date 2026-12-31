import * as Keychain from 'react-native-keychain';

const SERVICE_NAME = 'com.elfaridaconstruction.auth';

export interface StoredTokens {
  accessToken: string;
  refreshToken: string;
}

/**
 * Hardware-backed secure token storage via Android Keystore / iOS Keychain.
 * Never stores authentication credentials in plain AsyncStorage.
 */
export const secureTokenStorage = {
  async saveTokens(tokens: StoredTokens): Promise<boolean> {
    try {
      const result = await Keychain.setGenericPassword(
        'auth_tokens',
        JSON.stringify(tokens),
        {
          service: SERVICE_NAME,
          accessible: Keychain.ACCESSIBLE.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
        },
      );
      return Boolean(result);
    } catch {
      return false;
    }
  },

  async getTokens(): Promise<StoredTokens | null> {
    try {
      const credentials = await Keychain.getGenericPassword({
        service: SERVICE_NAME,
      });
      if (!credentials || !credentials.password) {
        return null;
      }
      const parsed = JSON.parse(credentials.password) as Partial<StoredTokens>;
      if (
        typeof parsed.accessToken === 'string' &&
        typeof parsed.refreshToken === 'string'
      ) {
        return {
          accessToken: parsed.accessToken,
          refreshToken: parsed.refreshToken,
        };
      }
      return null;
    } catch {
      return null;
    }
  },

  async clearTokens(): Promise<boolean> {
    try {
      return await Keychain.resetGenericPassword({ service: SERVICE_NAME });
    } catch {
      return false;
    }
  },
};
