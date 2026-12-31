import React from 'react';
import { Text } from 'react-native';
import ReactTestRenderer from 'react-test-renderer';

import CustomersScreen from '../src/features/customers/screens/CustomersScreen';
import { customersService } from '../src/services/api';
import { useAppStore } from '../src/store';

jest.mock('@react-navigation/native', () => {
  const actual = jest.requireActual('@react-navigation/native');
  return {
    ...actual,
    useNavigation: () => ({
      navigate: jest.fn(),
      goBack: jest.fn(),
    }),
    useFocusEffect: () => {},
  };
});

jest.mock('../src/services/api/customersService', () => ({
  customersService: {
    list: jest.fn(),
    getById: jest.fn(),
    create: jest.fn(),
    update: jest.fn(),
    archive: jest.fn(),
    getSummary: jest.fn(),
    getProjects: jest.fn(),
    getActivity: jest.fn(),
  },
}));

const mockedList = customersService.list as jest.Mock;

const collectTexts = (renderer: ReactTestRenderer.ReactTestRenderer): string => {
  return renderer.root
    .findAllByType(Text)
    .map(node => {
      const children = node.props.children;
      if (typeof children === 'string') {
        return children;
      }
      if (Array.isArray(children)) {
        return children.join('');
      }
      return '';
    })
    .join(' | ');
};

describe('CustomersScreen', () => {
  beforeEach(() => {
    jest.useFakeTimers();
    jest.clearAllMocks();
    ReactTestRenderer.act(() => {
      useAppStore.setState({
        language: 'en',
        authStatus: 'authenticated',
        activeCompanyId: 'c1',
        activePermissions: [
          'customers.read',
          'customers.create',
          'customers.update',
          'customers.delete',
        ],
      });
    });
  });

  afterEach(() => {
    jest.clearAllTimers();
    jest.useRealTimers();
  });

  it('renders customer list items from API in English', async () => {
    mockedList.mockResolvedValue({
      items: [
        {
          id: 'cust-1',
          company_id: 'c1',
          code: 'CUST-0001',
          customer_type: 'corporate',
          name: 'Nile Construction Group',
          email: 'info@nilegroup.com',
          phone: '+201001234567',
          status: 'active',
          is_active: true,
          project_count: 2,
          created_at: '2026-12-25T10:00:00Z',
          updated_at: '2026-12-25T10:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
      has_next_page: false,
    });

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<CustomersScreen />);
    });
    await ReactTestRenderer.act(async () => {
      jest.advanceTimersByTime(300);
      await Promise.resolve();
    });

    const text = collectTexts(renderer!);
    expect(text).toContain('Nile Construction Group');
    expect(text).toContain('CUST-0001');
    expect(text).toContain('Add Customer');

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });

  it('renders Arabic labels when language is ar', async () => {
    ReactTestRenderer.act(() => {
      useAppStore.setState({ language: 'ar' });
    });
    mockedList.mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      total_pages: 1,
      has_next_page: false,
    });

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<CustomersScreen />);
    });
    await ReactTestRenderer.act(async () => {
      jest.advanceTimersByTime(300);
      await Promise.resolve();
    });

    const text = collectTexts(renderer!);
    expect(text).toContain('العملاء');
    expect(text).toContain('لا يوجد عملاء بعد');

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
