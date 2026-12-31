import React from 'react';
import ReactTestRenderer from 'react-test-renderer';

import SitesScreen from '../src/features/execution/screens/SitesScreen';
import { siteExecutionService } from '../src/services/api';

jest.mock('@react-navigation/native', () => {
  const actual = jest.requireActual('@react-navigation/native');
  return {
    ...actual,
    useNavigation: () => ({ navigate: jest.fn(), goBack: jest.fn() }),
    useFocusEffect: () => {},
  };
});

jest.mock('../src/services/api/siteExecutionService', () => ({
  siteExecutionService: {
    listSites: jest.fn(),
  },
}));

describe('SitesScreen', () => {
  it('mounts cleanly', async () => {
    (siteExecutionService.listSites as jest.Mock).mockResolvedValueOnce([]);
    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<SitesScreen />);
    });
    expect(renderer?.toJSON()).toBeTruthy();
    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
