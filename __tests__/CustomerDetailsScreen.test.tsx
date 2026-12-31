import React from 'react';
import { Alert, Text } from 'react-native';
import ReactTestRenderer from 'react-test-renderer';

import { AppButton } from '../src/components';
import CustomerDetailsScreen from '../src/features/customers/screens/CustomerDetailsScreen';
import { ApiError, customersService } from '../src/services/api';
import { useAppStore } from '../src/store';

jest.mock('@react-navigation/native', () => {
  const actual = jest.requireActual('@react-navigation/native');
  const ReactLib = require('react');
  return {
    ...actual,
    useFocusEffect: (cb: () => void | (() => void)) => {
      ReactLib.useEffect(() => cb(), []);
    },
  };
});

jest.mock('../src/services/api/customersService', () => ({
  customersService: {
    list: jest.fn(),
    getById: jest.fn(),
    create: jest.fn(),
    update: jest.fn(),
    archive: jest.fn(),
    restore: jest.fn(),
    getSummary: jest.fn(),
    getProjects: jest.fn(),
    getActivity: jest.fn(),
  },
}));

const mockCustomer = {
  id: 'cust-1',
  company_id: 'c1',
  code: 'CUST-0001',
  customer_type: 'individual' as const,
  name: 'Ahmed Hassan',
  status: 'active' as const,
  is_active: true,
  project_count: 0,
  created_at: '2026-12-25T10:00:00Z',
  updated_at: '2026-12-25T10:00:00Z',
};

const flush = async () => {
  await ReactTestRenderer.act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
};

describe('CustomerDetailsScreen archive navigation', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    ReactTestRenderer.act(() => {
      useAppStore.setState({
        language: 'en',
        authStatus: 'authenticated',
        activeCompanyId: 'c1',
        activePermissions: [
          'customers.read',
          'customers.update',
          'customers.delete',
        ],
      });
    });
    (customersService.getById as jest.Mock).mockResolvedValue(mockCustomer);
    (customersService.getSummary as jest.Mock).mockResolvedValue({
      customer_id: 'cust-1',
      project_count: 0,
      quotation_count: 0,
      payment_count: 0,
      active_reservation_count: 0,
      active_sale_count: 0,
    });
    (customersService.getProjects as jest.Mock).mockResolvedValue([]);
    (customersService.getActivity as jest.Mock).mockResolvedValue([]);
  });

  const findArchiveButton = (renderer: ReactTestRenderer.ReactTestRenderer) => {
    return renderer.root
      .findAllByType(AppButton)
      .find(b => b.props.label === 'Archive');
  };

  it('navigates to Customers tab when archive succeeds and canGoBack is false', async () => {
    (customersService.archive as jest.Mock).mockResolvedValue({
      ...mockCustomer,
      status: 'archived',
    });

    const alertSpy = jest.spyOn(Alert, 'alert').mockImplementation();
    const navigation = {
      canGoBack: jest.fn(() => false),
      goBack: jest.fn(),
      navigate: jest.fn(),
    } as any;

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(
        <CustomerDetailsScreen
          navigation={navigation}
          route={{ key: 'r1', name: 'CustomerDetails', params: { customerId: 'cust-1' } }}
        />,
      );
    });
    await flush();

    const archiveBtn = findArchiveButton(renderer!);
    expect(archiveBtn).toBeDefined();

    await ReactTestRenderer.act(async () => {
      archiveBtn!.props.onPress();
    });

    // Confirm alert -> press Archive
    const confirmButtons = alertSpy.mock.calls[0]?.[2];
    const confirmAction = confirmButtons?.find(b => b.text === 'Archive');
    await ReactTestRenderer.act(async () => {
      await confirmAction?.onPress?.();
    });

    // Success alert -> press Confirm
    const successButtons = alertSpy.mock.calls[1]?.[2];
    const okAction = successButtons?.find(b => b.text === 'Confirm');
    await ReactTestRenderer.act(async () => {
      okAction?.onPress?.();
    });

    expect(customersService.archive).toHaveBeenCalledTimes(1);
    expect(navigation.goBack).not.toHaveBeenCalled();
    expect(navigation.navigate).toHaveBeenCalledWith('Tabs', {
      screen: 'Customers',
    });

    alertSpy.mockRestore();
    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });

  it('does not navigate away and shows error when archive API fails', async () => {
    (customersService.archive as jest.Mock).mockRejectedValue(
      new ApiError('Cannot archive customer with linked projects.', 409),
    );

    const alertSpy = jest.spyOn(Alert, 'alert').mockImplementation();
    const navigation = {
      canGoBack: jest.fn(() => true),
      goBack: jest.fn(),
      navigate: jest.fn(),
    } as any;

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(
        <CustomerDetailsScreen
          navigation={navigation}
          route={{ key: 'r1', name: 'CustomerDetails', params: { customerId: 'cust-1' } }}
        />,
      );
    });
    await flush();

    const archiveBtn = findArchiveButton(renderer!);
    await ReactTestRenderer.act(async () => {
      archiveBtn!.props.onPress();
    });

    const confirmButtons = alertSpy.mock.calls[0]?.[2];
    const confirmAction = confirmButtons?.find(b => b.text === 'Archive');
    await ReactTestRenderer.act(async () => {
      await confirmAction?.onPress?.();
    });

    expect(navigation.goBack).not.toHaveBeenCalled();
    expect(navigation.navigate).not.toHaveBeenCalled();

    const texts = renderer!.root
      .findAllByType(Text)
      .map(t => (typeof t.props.children === 'string' ? t.props.children : ''))
      .join(' ');
    expect(texts).toContain('Cannot archive customer with linked projects.');

    alertSpy.mockRestore();
    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });

  it('shows only Restore (not Edit or Archive) for archived customer and navigates safely', async () => {
    (customersService.getById as jest.Mock).mockResolvedValue({
      ...mockCustomer,
      status: 'archived',
      is_active: false,
      deleted_at: '2026-12-25T18:16:46Z',
    });
    (customersService.restore as jest.Mock).mockResolvedValue({
      ...mockCustomer,
      status: 'active',
      is_active: true,
      deleted_at: null,
    });

    const alertSpy = jest.spyOn(Alert, 'alert').mockImplementation();
    const navigation = {
      canGoBack: jest.fn(() => false),
      goBack: jest.fn(),
      navigate: jest.fn(),
    } as any;

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(
        <CustomerDetailsScreen
          navigation={navigation}
          route={{ key: 'r1', name: 'CustomerDetails', params: { customerId: 'cust-1' } }}
        />,
      );
    });
    await flush();

    const buttons = renderer!.root.findAllByType(AppButton);
    expect(buttons.find(b => b.props.label === 'Archive')).toBeUndefined();
    expect(buttons.find(b => b.props.label === 'Edit Customer')).toBeUndefined();
    const restoreBtn = buttons.find(b => b.props.label === 'Restore Customer');
    expect(restoreBtn).toBeDefined();

    await ReactTestRenderer.act(async () => {
      restoreBtn!.props.onPress();
    });

    const confirmAction = alertSpy.mock.calls[0]?.[2]?.find(
      b => b.text === 'Restore Customer',
    );
    await ReactTestRenderer.act(async () => {
      await confirmAction?.onPress?.();
    });

    const okAction = alertSpy.mock.calls[1]?.[2]?.find(
      b => b.text === 'Confirm',
    );
    await ReactTestRenderer.act(async () => {
      okAction?.onPress?.();
    });

    expect(customersService.restore).toHaveBeenCalledTimes(1);
    expect(navigation.goBack).not.toHaveBeenCalled();
    expect(navigation.navigate).toHaveBeenCalledWith('Tabs', {
      screen: 'Customers',
    });

    alertSpy.mockRestore();
    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
