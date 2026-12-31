import React from 'react';
import { Text } from 'react-native';
import ReactTestRenderer from 'react-test-renderer';

import FinanceScreen from '../src/features/finance/screens/FinanceScreen';
import { financeService } from '../src/services/api';
import { downloadAndSharePdf } from '../src/services/pdf/pdfExportService';
import { useAppStore } from '../src/store';

const mockT = (k: string) => k;
const mockNavigation = { navigate: jest.fn(), goBack: jest.fn(), canGoBack: () => true };

jest.mock('@react-navigation/native', () => ({
  useNavigation: () => mockNavigation,
}));

jest.mock('../src/hooks', () => ({
  useTranslation: () => ({ t: mockT, isRTL: false, language: 'en' }),
}));

jest.mock('../src/services/pdf/pdfExportService', () => ({
  downloadAndSharePdf: jest.fn(),
}));

jest.mock('../src/services/api', () => {
  const actual = jest.requireActual('../src/services/api');
  return {
    ...actual,
    financeService: {
      getDashboard: jest.fn(),
      getTrialBalancePdfUrl: jest.fn(
        (lang: string) =>
          `http://127.0.0.1:8001/api/v1/finance/reports/trial-balance/pdf?lang=${lang}`,
      ),
      getStatementsSummaryPdfUrl: jest.fn(
        (lang: string) =>
          `http://127.0.0.1:8001/api/v1/finance/reports/statements/pdf?lang=${lang}`,
      ),
    },
  };
});

const MOCK_DASHBOARD = {
  base_currency_code: 'EGP',
  total_cash_position: '1200.0000',
  total_bank_balance: '5000.0000',
  total_receivables: '800.0000',
  total_payables: '300.0000',
  total_invoiced_revenue: '2500.0000',
  total_expenses: '900.0000',
  net_profit: '1600.0000',
  overdue_invoices_count: 1,
  pending_journals_count: 0,
  posted_journals_count: 2,
};

describe('FinanceScreen', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    useAppStore.setState({ activePermissions: ['payments.allocate'] });
  });

  it('renders live finance dashboard KPIs from API', async () => {
    (financeService.getDashboard as jest.Mock).mockResolvedValueOnce(MOCK_DASHBOARD);

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<FinanceScreen />);
    });

    const texts = renderer!.root
      .findAllByType(Text)
      .map(node => node.props.children)
      .flat()
      .join(' ');
    expect(texts).toContain('1200.0000 EGP');
    expect(texts).toContain('1600.0000 EGP');

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });

  it('shows PaymentAllocation entry with proper label and navigates when permitted', async () => {
    (financeService.getDashboard as jest.Mock).mockResolvedValueOnce(MOCK_DASHBOARD);

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<FinanceScreen />);
    });

    const allocNodes = renderer!.root.findAllByProps({
      testID: 'finance-menu-PaymentAllocation',
    });
    expect(allocNodes.length).toBeGreaterThan(0);

    const texts = renderer!.root
      .findAllByType(Text)
      .map(node => node.props.children)
      .flat()
      .join(' ');
    expect(texts).toContain('financeModule.paymentAllocation');

    const touchable = allocNodes.find(n => typeof n.props.onPress === 'function');
    touchable!.props.onPress();
    expect(mockNavigation.navigate).toHaveBeenCalledWith('PaymentAllocation');

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });

  it('hides PaymentAllocation entry when user lacks payments.allocate permission', async () => {
    useAppStore.setState({ activePermissions: [] });
    (financeService.getDashboard as jest.Mock).mockResolvedValueOnce(MOCK_DASHBOARD);

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<FinanceScreen />);
    });

    const allocNodes = renderer!.root.findAllByProps({
      testID: 'finance-menu-PaymentAllocation',
    });
    expect(allocNodes).toHaveLength(0);

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });

  it('shows Reports section with PDF exports when user has reports.financial and shares PDF file', async () => {
    useAppStore.setState({
      activePermissions: ['reports.financial'],
      accessToken: 'tok-test',
    });
    (financeService.getDashboard as jest.Mock).mockResolvedValueOnce(MOCK_DASHBOARD);
    (downloadAndSharePdf as jest.Mock).mockResolvedValueOnce({
      filePath: '/mock/cache/trial-balance-en.pdf',
      fileUri: 'file:///mock/cache/trial-balance-en.pdf',
      filename: 'trial-balance-en.pdf',
      sizeBytes: 2502,
    });

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<FinanceScreen />);
    });

    expect(
      renderer!.root.findAllByProps({ testID: 'finance-reports-section' }).length,
    ).toBeGreaterThan(0);
    expect(
      renderer!.root.findAllByProps({ testID: 'finance-pdf-trial-balance' }).length,
    ).toBeGreaterThan(0);
    expect(
      renderer!.root.findAllByProps({ testID: 'finance-pdf-statements' }).length,
    ).toBeGreaterThan(0);

    const tbBtn = renderer!.root
      .findAllByProps({ testID: 'finance-pdf-trial-balance' })
      .find(n => typeof n.props.onPress === 'function');
    await ReactTestRenderer.act(async () => {
      await tbBtn!.props.onPress();
    });

    expect(downloadAndSharePdf).toHaveBeenCalledWith({
      url: 'http://127.0.0.1:8001/api/v1/finance/reports/trial-balance/pdf?lang=en',
      filename: 'trial-balance-en.pdf',
      title: 'financeModule.trialBalancePdf',
      accessToken: 'tok-test',
    });

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });

  it('hides Reports section when user lacks reports.financial permission', async () => {
    useAppStore.setState({ activePermissions: [] });
    (financeService.getDashboard as jest.Mock).mockResolvedValueOnce(MOCK_DASHBOARD);

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<FinanceScreen />);
    });

    expect(
      renderer!.root.findAllByProps({ testID: 'finance-reports-section' }),
    ).toHaveLength(0);

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
