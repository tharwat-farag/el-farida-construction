import { I18nManager } from 'react-native';

import {
  applyLayoutDirection,
  ar,
  en,
  getLayoutDirection,
  isRTLLanguage,
  translate,
} from '../src/localization';

const collectKeys = (obj: Record<string, unknown>, prefix = ''): string[] => {
  return Object.entries(obj).flatMap(([key, value]) => {
    const fullKey = prefix ? `${prefix}.${key}` : key;
    if (value && typeof value === 'object') {
      return collectKeys(value as Record<string, unknown>, fullKey);
    }
    return [fullKey];
  });
};

describe('localization', () => {
  it('keeps English and Arabic translation keys in parity', () => {
    const enKeys = collectKeys(en).sort();
    const arKeys = collectKeys(ar).sort();
    expect(arKeys).toEqual(enKeys);
  });

  it('translates navigation labels for English and Arabic', () => {
    expect(translate('en', 'nav.dashboard')).toBe('Dashboard');
    expect(translate('ar', 'nav.dashboard')).toBe('الرئيسية');
    expect(translate('en', 'nav.settings')).toBe('Settings');
    expect(translate('ar', 'nav.settings')).toBe('الإعدادات');
  });

  it('detects RTL direction accurately', () => {
    expect(isRTLLanguage('en')).toBe(false);
    expect(getLayoutDirection('en')).toBe('ltr');
    expect(isRTLLanguage('ar')).toBe(true);
    expect(getLayoutDirection('ar')).toBe('rtl');
  });

  it('calls I18nManager when switching away from current direction', () => {
    const allowSpy = jest.spyOn(I18nManager, 'allowRTL').mockImplementation();
    const forceSpy = jest.spyOn(I18nManager, 'forceRTL').mockImplementation();

    const targetLang = I18nManager.isRTL ? 'en' : 'ar';
    const needsRestart = applyLayoutDirection(targetLang);

    expect(needsRestart).toBe(true);
    expect(allowSpy).toHaveBeenCalledWith(targetLang === 'ar');
    expect(forceSpy).toHaveBeenCalledWith(targetLang === 'ar');

    allowSpy.mockRestore();
    forceSpy.mockRestore();
  });
});
