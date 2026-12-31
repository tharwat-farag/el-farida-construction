import { I18nManager } from 'react-native';

import { DEFAULT_LANGUAGE } from '../constants';
import type { LanguageCode, LayoutDirection } from '../types';
import { ar } from './translations/ar';
import { en } from './translations/en';
import type {
  TranslationKey,
  TranslationParams,
  TranslationSchema,
} from './types';

const translations: Record<LanguageCode, TranslationSchema> = {
  en,
  ar,
};

export const isRTLLanguage = (language: LanguageCode): boolean => {
  return language === 'ar';
};

export const getLayoutDirection = (language: LanguageCode): LayoutDirection => {
  return isRTLLanguage(language) ? 'rtl' : 'ltr';
};

/**
 * Updates React Native's native layout direction preference.
 * Returns `true` when the requested direction differs from the current
 * native `I18nManager.isRTL` value, meaning a reload/restart is needed on
 * Android/iOS for full native layout mirroring.
 */
export const applyLayoutDirection = (language: LanguageCode): boolean => {
  const shouldBeRTL = isRTLLanguage(language);
  const needsRestart = I18nManager.isRTL !== shouldBeRTL;

  if (needsRestart) {
    I18nManager.allowRTL(shouldBeRTL);
    I18nManager.forceRTL(shouldBeRTL);
  }

  return needsRestart;
};

const resolvePath = (
  obj: TranslationSchema,
  path: string,
): string | undefined => {
  const segments = path.split('.');
  let current: unknown = obj;

  for (const segment of segments) {
    if (
      current &&
      typeof current === 'object' &&
      segment in (current as Record<string, unknown>)
    ) {
      current = (current as Record<string, unknown>)[segment];
    } else {
      return undefined;
    }
  }

  return typeof current === 'string' ? current : undefined;
};

export const translate = (
  language: LanguageCode,
  key: TranslationKey,
  params?: TranslationParams,
): string => {
  const dictionary = translations[language] ?? translations[DEFAULT_LANGUAGE];
  const fallbackDictionary = translations[DEFAULT_LANGUAGE];
  let template =
    resolvePath(dictionary, key) ?? resolvePath(fallbackDictionary, key) ?? key;

  if (params) {
    for (const [paramKey, value] of Object.entries(params)) {
      template = template.replace(
        new RegExp(`\\{\\{${paramKey}\\}\\}`, 'g'),
        String(value),
      );
    }
  }

  return template;
};
