import { formatCurrency } from '../src/utils';

describe('formatCurrency', () => {
  it('formats English currency values with symbol prefix', () => {
    expect(formatCurrency(1250, 'USD', 'en')).toBe('$ 1250.00');
    expect(formatCurrency(500.5, 'EGP', 'en')).toBe('EGP 500.50');
  });

  it('formats Arabic currency values with code suffix', () => {
    expect(formatCurrency(1250, 'SAR', 'ar')).toBe('1250.00 SAR');
    expect(formatCurrency(100, 'AED', 'ar')).toBe('100.00 AED');
  });
});
