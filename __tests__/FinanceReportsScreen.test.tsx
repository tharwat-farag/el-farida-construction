import React from 'react';
import { Text } from 'react-native';
import ReactTestRenderer from 'react-test-renderer';

import FinanceReportsScreen from '../src/features/finance/screens/FinanceReportsScreen';
import { financeService } from '../src/services/api';

const mockT = (k: string) => k;
jest.mock('../src/hooks', () => ({
  useTranslation: () => ({ t: mockT, isRTL: false, language: 'en' }),
}));

jest.mock('../src/services/api', () => {
  const actual = jest.requireActual('../src/services/api');
  return {
    ...actual,
    financeService: {
      getTrialBalance: jest.fn(),
      getStatementsSummary: jest.fn(),
      getReceivablesAging: jest.fn(),
      getPayablesAging: jest.fn(),
      getCashFlowStatement: jest.fn(),
      getProjectProfitability: jest.fn(),
      getBudgetVsActual: jest.fn(),
      getTaxSummary: jest.fn(),
      listAccounts: jest.fn(),
      getGeneralLedger: jest.fn(),
      downloadReportPdf: jest.fn(),
    },
  };
});

describe('FinanceReportsScreen RBAC error handling', () => {
  it('handles HTTP 403 on concurrent report requests without crashing', async () => {
    const err403 = new Error('Missing required permission: reports.financial');
    (financeService.getTrialBalance as jest.Mock).mockRejectedValueOnce(err403);
    (financeService.getStatementsSummary as jest.Mock).mockRejectedValueOnce(err403);
    (financeService.getReceivablesAging as jest.Mock).mockRejectedValueOnce(err403);
    (financeService.getPayablesAging as jest.Mock).mockRejectedValueOnce(err403);
    (financeService.getCashFlowStatement as jest.Mock).mockRejectedValueOnce(err403);
    (financeService.getProjectProfitability as jest.Mock).mockRejectedValueOnce(err403);
    (financeService.getBudgetVsActual as jest.Mock).mockRejectedValueOnce(err403);
    (financeService.getTaxSummary as jest.Mock).mockRejectedValueOnce(err403);
    (financeService.listAccounts as jest.Mock).mockResolvedValueOnce([]);

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<FinanceReportsScreen />);
    });

    const texts = renderer!.root
      .findAllByType(Text)
      .map(n => n.props.children)
      .flat()
      .join(' ');
    expect(texts).toContain('Missing required permission: reports.financial');

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
