import { useCallback } from 'react';

import {
  getLayoutDirection,
  isRTLLanguage,
  translate,
} from '../localization';
import type { TranslationKey, TranslationParams } from '../localization';
import { useAppStore } from '../store';
import type { LanguageCode } from '../types';

export const useTranslation = () => {
  const language = useAppStore(state => state.language);
  const setLanguage = useAppStore(state => state.setLanguage);
  const isRTLRestartRequired = useAppStore(state => state.isRTLRestartRequired);

  const t = useCallback(
    (key: TranslationKey, params?: TranslationParams) =>
      translate(language, key, params),
    [language],
  );

  const toggleLanguage = useCallback(async () => {
    const nextLanguage: LanguageCode = language === 'en' ? 'ar' : 'en';
    await setLanguage(nextLanguage);
  }, [language, setLanguage]);

  return {
    t,
    language,
    isRTL: isRTLLanguage(language),
    direction: getLayoutDirection(language),
    isRTLRestartRequired,
    setLanguage,
    toggleLanguage,
  };
};
