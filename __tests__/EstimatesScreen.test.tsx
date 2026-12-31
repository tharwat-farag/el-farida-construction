import React from 'react';
import ReactTestRenderer from 'react-test-renderer';

import EstimatesScreen from '../src/features/estimations/screens/EstimatesScreen';
import { estimatesService } from '../src/services/api';
import { useAppStore } from '../src/store';

jest.mock('@react-navigation/native', () => {
  const actual = jest.requireActual('@react-navigation/native');
  return {
    ...actual,
    useNavigation: () => ({ navigate: jest.fn(), goBack: jest.fn() }),
    useRoute: () => ({ params: {} }),
    useFocusEffect: () => {},
  };
});

jest.mock('../src/services/api/estimatesService', () => ({
  estimatesService: {
    list: jest.fn(),
  },
}));

describe('EstimatesScreen', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    useAppStore.setState({
      activePermissions: ['estimates.read', 'estimates.create'],
    });
  });

  it('mounts cleanly and exposes list service contract', async () => {
    (estimatesService.list as jest.Mock).mockResolvedValueOnce({
      items: [],
      total: 0,
      page: 1,
      page_size: 50,
      total_pages: 0,
    });

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<EstimatesScreen />);
    });
    expect(renderer?.toJSON()).toBeTruthy();
    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
