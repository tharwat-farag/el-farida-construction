import React from 'react';
import { Text } from 'react-native';
import ReactTestRenderer from 'react-test-renderer';

import PaymentAllocationScreen from '../src/features/finance/screens/PaymentAllocationScreen';
import { financeService } from '../src/services/api';

const mockGoBack = jest.fn();

jest.mock('@react-navigation/native', () => ({
  useNavigation: () => ({ goBack: mockGoBack }),
}));

jest.mock('../src/features/finance/components/SearchablePicker', () => {
  const { TouchableOpacity, Text: RNText } = require('react-native');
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
        <RNText>{`${props.label}|${props.selectedId ?? 'NONE'}|${props.options.map(o => o.id).join(',')}`}</RNText>
      </TouchableOpacity>
    );
  };
});

jest.mock('../src/services/api', () => {
  const actual = jest.requireActual('../src/services/api');
  return {
    ...actual,
    financeService: {
      listPayments: jest.fn(),
      listInvoices: jest.fn(),
      listSupplierBills: jest.fn(),
      allocatePayment: jest.fn(),
    },
  };
});

describe('PaymentAllocationScreen direction filtering', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    (financeService.listPayments as jest.Mock).mockResolvedValue([
      {
        id: 'pay-in-open',
        direction: 'incoming',
        amount: '250000.0000',
        unallocated_amount: '250000.0000',
        currency_code: 'EGP',
      },
      {
        id: 'pay-in-closed',
        direction: 'incoming',
        amount: '100000.0000',
        unallocated_amount: '0.0000',
        currency_code: 'EGP',
      },
      {
        id: 'pay-out-open',
        direction: 'outgoing',
        amount: '15000.0000',
        unallocated_amount: '14900.0000',
        currency_code: 'EGP',
      },
    ]);
    (financeService.listInvoices as jest.Mock).mockResolvedValue([
      {
        id: 'inv-1',
        invoice_number: 'INV-000003',
        outstanding_amount: '1368000.0000',
        currency_code: 'EGP',
        status: 'approved',
      },
    ]);
    (financeService.listSupplierBills as jest.Mock).mockResolvedValue([
      {
        id: 'bill-1',
        bill_number: 'BILL-000003',
        outstanding_amount: '143640.0000',
        currency_code: 'EGP',
        status: 'approved',
      },
    ]);
    (financeService.allocatePayment as jest.Mock).mockResolvedValue({ id: 'alloc-1' });
  });

  it('filters payments to INCOMING for Customer Invoices and OUTGOING for Supplier Bills, resetting selection on toggle', async () => {
    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<PaymentAllocationScreen />);
    });

    const getAllText = () =>
      renderer!.root
        .findAllByType(Text)
        .map(n => n.props.children)
        .flat()
        .join(' ');

    // Default tab: Customer Invoices -> ONLY unallocated INCOMING payment
    expect(getAllText()).toContain('pay-in-open');
    expect(getAllText()).not.toContain('pay-in-closed');
    expect(getAllText()).not.toContain('pay-out-open');

    // Select incoming payment
    const inPicker = renderer!.root
      .findAllByProps({ testID: 'picker-Incoming Payment (with unallocated balance)' })
      .find(n => typeof n.props.onPress === 'function');
    await ReactTestRenderer.act(async () => {
      inPicker!.props.onPress();
    });
    expect(getAllText()).toContain('|pay-in-open|');

    // Switch to Supplier Bills -> resets selected payment & shows ONLY unallocated OUTGOING payment
    const billsToggle = renderer!.root
      .findAllByProps({ testID: 'alloc-toggle-bills' })
      .find(n => typeof n.props.onPress === 'function');
    await ReactTestRenderer.act(async () => {
      billsToggle!.props.onPress();
    });
    expect(getAllText()).toContain('pay-out-open');
    expect(getAllText()).not.toContain('pay-in-open');
    expect(getAllText()).toContain('|NONE|pay-out-open');

    // Select outgoing payment, bill, enter amount, and save
    const outPicker = renderer!.root
      .findAllByProps({ testID: 'picker-Outgoing Payment (with unallocated balance)' })
      .find(n => typeof n.props.onPress === 'function');
    const billPicker = renderer!.root
      .findAllByProps({ testID: 'picker-Supplier Bill' })
      .find(n => typeof n.props.onPress === 'function');
    await ReactTestRenderer.act(async () => {
      outPicker!.props.onPress();
      billPicker!.props.onPress();
      renderer!.root
        .findByProps({ testID: 'alloc-amount-input' })
        .props.onChangeText('5000');
    });
    await ReactTestRenderer.act(async () => {
      await renderer!.root.findByProps({ testID: 'alloc-save-btn' }).props.onPress();
    });

    expect(financeService.allocatePayment).toHaveBeenCalledWith('pay-out-open', {
      target_type: 'supplier_bill',
      target_id: 'bill-1',
      allocated_amount: '5000',
    });
    expect(mockGoBack).toHaveBeenCalledTimes(1);

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
