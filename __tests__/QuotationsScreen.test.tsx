import React from 'react';
import ReactTestRenderer from 'react-test-renderer';

import QuotationsScreen from '../src/features/quotations/screens/QuotationsScreen';
import { quotationsService } from '../src/services/api';
import { useAppStore } from '../src/store';

jest.mock('@react-navigation/native', () => {
  const actual = jest.requireActual('@react-navigation/native');
  return {
    ...actual,
    useNavigation: () => ({ navigate: jest.fn(), goBack: jest.fn() }),
    useFocusEffect: () => {},
  };
});

jest.mock('../src/services/api/quotationsService', () => ({
  quotationsService: {
    list: jest.fn(),
  },
}));

describe('QuotationsScreen', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    useAppStore.setState({ activePermissions: ['quotations.read', 'quotations.create'] });
  });

  it('mounts cleanly', async () => {
    (quotationsService.list as jest.Mock).mockResolvedValueOnce({
      items: [],
      total: 0,
      page: 1,
      page_size: 50,
      total_pages: 0,
    });
    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<QuotationsScreen />);
    });
    expect(renderer?.toJSON()).toBeTruthy();
    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
