import { SUPPORTED_CURRENCIES } from '../constants';
import type { CurrencyCode, CurrencyOption, LanguageCode } from '../types';

export const getCurrencyOption = (code: CurrencyCode): CurrencyOption => {
  return (
    SUPPORTED_CURRENCIES.find(currency => currency.code === code) ??
    SUPPORTED_CURRENCIES[0]
  );
};

export const formatCurrency = (
  amount: number,
  currencyCode: CurrencyCode,
  language: LanguageCode = 'en',
): string => {
  const option = getCurrencyOption(currencyCode);
  const formattedNumber = amount.toFixed(option.decimals);

  if (language === 'ar') {
    return `${formattedNumber} ${option.code}`;
  }

  return `${option.symbol} ${formattedNumber}`;
};
