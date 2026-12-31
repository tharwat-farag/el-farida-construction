import React from 'react';
import ReactTestRenderer from 'react-test-renderer';

import MaterialsScreen from '../src/features/materials/screens/MaterialsScreen';
import { materialsService } from '../src/services/api';
import { useAppStore } from '../src/store';

jest.mock('@react-navigation/native', () => {
  const actual = jest.requireActual('@react-navigation/native');
  return {
    ...actual,
    useNavigation: () => ({ navigate: jest.fn(), goBack: jest.fn() }),
    useFocusEffect: () => {},
  };
});

jest.mock('../src/services/api/materialsService', () => ({
  materialsService: {
    listMaterials: jest.fn(),
  },
}));

describe('MaterialsScreen', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    useAppStore.setState({
      activePermissions: ['materials.read', 'materials.create'],
    });
  });

  it('mounts cleanly', async () => {
    (materialsService.listMaterials as jest.Mock).mockResolvedValueOnce({
      items: [],
      total: 0,
      page: 1,
      page_size: 50,
      total_pages: 0,
    });

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<MaterialsScreen />);
    });
    expect(renderer?.toJSON()).toBeTruthy();
    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
