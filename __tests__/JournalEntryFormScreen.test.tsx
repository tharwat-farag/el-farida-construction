import React from 'react';
import ReactTestRenderer from 'react-test-renderer';

import JournalEntryFormScreen, {
  applyLineAmountChange,
  type DraftLine,
} from '../src/features/finance/screens/JournalEntryFormScreen';
import { financeService } from '../src/services/api';

const mockGoBack = jest.fn();

jest.mock('@react-navigation/native', () => ({
  useNavigation: () => ({ goBack: mockGoBack }),
}));

jest.mock('../src/features/finance/components/SearchablePicker', () => {
  const { TouchableOpacity, Text } = require('react-native');
  return function MockPicker(props: {
    label: string;
    options: { id: string; label: string }[];
    selectedId: string | null;
    onSelect: (opt: { id: string; label: string }) => void;
  }) {
    return (
      <TouchableOpacity
        testID={`picker-${props.label}`}
        onPress={() => {
          if (props.options[0]) {
            props.onSelect(props.options[0]);
          }
        }}
      >
        <Text>{props.selectedId ?? props.label}</Text>
      </TouchableOpacity>
    );
  };
});

jest.mock('../src/services/api', () => {
  const actual = jest.requireActual('../src/services/api');
  return {
    ...actual,
    financeService: {
      listAccounts: jest.fn(),
      listCostCenters: jest.fn(),
      createJournal: jest.fn(),
    },
  };
});

describe('JournalEntryFormScreen debit/credit persistence', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (financeService.listAccounts as jest.Mock).mockResolvedValue([
      {
        id: 'acc-1',
        code: '1010',
        name_en: 'Cash',
        name_ar: 'النقدية',
        category: 'asset',
        allow_journal_entries: true,
      },
      {
        id: 'acc-2',
        code: '4010',
        name_en: 'Revenue',
        name_ar: 'الإيرادات',
        category: 'revenue',
        allow_journal_entries: true,
      },
    ]);
    (financeService.listCostCenters as jest.Mock).mockResolvedValue([]);
    (financeService.createJournal as jest.Mock).mockResolvedValue({ id: 'j-1' });
  });

  it('applies debit/credit mutual exclusivity only within the same line', () => {
    const base: DraftLine = {
      key: 'l1',
      accountId: 'acc-1',
      costCenterId: null,
      description: '',
      debit: '0',
      credit: '0',
    };

    const withDebit = applyLineAmountChange(base, 'debit', '1000');
    expect(withDebit.debit).toBe('1000');
    expect(withDebit.credit).toBe('0');

    // Entering positive credit on the SAME line zeroes debit on that line.
    const switchedToCredit = applyLineAmountChange(withDebit, 'credit', '500');
    expect(switchedToCredit.credit).toBe('500');
    expect(switchedToCredit.debit).toBe('0');

    // Clearing or entering 0 does not clobber the opposite field.
    const cleared = applyLineAmountChange(withDebit, 'credit', '');
    expect(cleared.debit).toBe('1000');
    expect(cleared.credit).toBe('');
  });

  it('keeps debit and credit values across multiple lines, updates totals, and saves balanced entry', async () => {
    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<JournalEntryFormScreen />);
    });

    const root = renderer!.root;
    const descInput = root.findByProps({ testID: 'journal-description-input' });
    const l0Debit = root.findByProps({ testID: 'journal-line-0-debit' });
    const l1Credit = root.findByProps({ testID: 'journal-line-1-credit' });

    await ReactTestRenderer.act(async () => {
      descInput.props.onChangeText('Test balanced entry');
      l0Debit.props.onChangeText('1500.50');
    });
    await ReactTestRenderer.act(async () => {
      l1Credit.props.onChangeText('1500.50');
    });

    // Values persist independently across lines.
    expect(
      root.findByProps({ testID: 'journal-line-0-debit' }).props.value,
    ).toBe('1500.50');
    expect(
      root.findByProps({ testID: 'journal-line-0-credit' }).props.value,
    ).toBe('0');
    expect(
      root.findByProps({ testID: 'journal-line-1-debit' }).props.value,
    ).toBe('0');
    expect(
      root.findByProps({ testID: 'journal-line-1-credit' }).props.value,
    ).toBe('1500.50');

    // Add a 3rd line and verify remove/add never collides keys or wipes lines 1 & 2.
    await ReactTestRenderer.act(async () => {
      root.findByProps({ testID: 'journal-add-line' }).props.onPress();
    });
    await ReactTestRenderer.act(async () => {
      root.findByProps({ testID: 'journal-line-2-debit' }).props.onChangeText('250');
    });
    await ReactTestRenderer.act(async () => {
      root.findByProps({ testID: 'journal-line-2-remove' }).props.onPress();
    });
    await ReactTestRenderer.act(async () => {
      root.findByProps({ testID: 'journal-add-line' }).props.onPress();
    });
    await ReactTestRenderer.act(async () => {
      root.findByProps({ testID: 'journal-line-2-debit' }).props.onChangeText('100');
      root.findByProps({ testID: 'journal-line-1-credit' }).props.onChangeText('1600.50');
    });

    expect(
      root.findByProps({ testID: 'journal-line-0-debit' }).props.value,
    ).toBe('1500.50');
    expect(
      root.findByProps({ testID: 'journal-line-2-debit' }).props.value,
    ).toBe('100');
    expect(
      root.findByProps({ testID: 'journal-line-1-credit' }).props.value,
    ).toBe('1600.50');

    // Summary reflects combined DR and CR totals.
    const summaryText = root
      .findByProps({ testID: 'journal-totals-summary' })
      .props.children.join('');
    expect(summaryText).toContain('DR: 1600.50');
    expect(summaryText).toContain('CR: 1600.50');

    // Select an account for each line and save.
    const accountPickers = root
      .findAllByProps({ testID: 'picker-Account' })
      .filter(p => typeof p.props.onPress === 'function');
    await ReactTestRenderer.act(async () => {
      accountPickers.forEach(p => p.props.onPress());
    });
    await ReactTestRenderer.act(async () => {
      await root.findByProps({ testID: 'journal-save-btn' }).props.onPress();
    });

    expect(financeService.createJournal).toHaveBeenCalledTimes(1);
    expect(financeService.createJournal).toHaveBeenCalledWith(
      expect.objectContaining({
        description: 'Test balanced entry',
        currency_code: 'EGP',
        lines: [
          expect.objectContaining({ debit: '1500.50', credit: '0' }),
          expect.objectContaining({ debit: '0', credit: '1600.50' }),
          expect.objectContaining({ debit: '100', credit: '0' }),
        ],
      }),
    );
    expect(mockGoBack).toHaveBeenCalledTimes(1);

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
