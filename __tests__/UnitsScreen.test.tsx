import React from 'react';
import ReactTestRenderer from 'react-test-renderer';

import UnitsScreen from '../src/features/development/screens/UnitsScreen';
import { realEstateService } from '../src/services/api';

jest.mock('@react-navigation/native', () => {
  const actual = jest.requireActual('@react-navigation/native');
  return {
    ...actual,
    useNavigation: () => ({ navigate: jest.fn(), goBack: jest.fn() }),
    useFocusEffect: () => {},
  };
});

jest.mock('../src/services/api/realEstateService', () => ({
  realEstateService: {
    listUnits: jest.fn(),
  },
}));

describe('UnitsScreen', () => {
  it('mounts cleanly', async () => {
    (realEstateService.listUnits as jest.Mock).mockResolvedValueOnce([]);
    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<UnitsScreen />);
    });
    expect(renderer?.toJSON()).toBeTruthy();
    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
