import React from 'react';
import ReactTestRenderer from 'react-test-renderer';

import MaterialRequestsScreen from '../src/features/procurement/screens/MaterialRequestsScreen';
import { procurementService } from '../src/services/api';

jest.mock('@react-navigation/native', () => ({
  useFocusEffect: (cb: () => void) => {
    const ReactLib = require('react');
    ReactLib.useEffect(() => {
      cb();
    }, [cb]);
  },
}));

jest.mock('../src/services/api', () => {
  const actual = jest.requireActual('../src/services/api');
  return {
    ...actual,
    procurementService: {
      listMaterialRequests: jest.fn(),
    },
  };
});

describe('MaterialRequestsScreen', () => {
  it('renders material requests returned by the API', async () => {
    (procurementService.listMaterialRequests as jest.Mock).mockResolvedValueOnce({
      items: [
        {
          id: 'mr-1',
          request_number: 'MR-000001',
          project_id: 'prj-1',
          requested_by_id: 'usr-1',
          priority: 'high',
          status: 'submitted',
          line_count: 2,
          created_at: '2026-12-29T00:00:00Z',
          updated_at: '2026-12-29T00:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      page_size: 50,
      total_pages: 1,
    });

    const navigation = {
      goBack: jest.fn(),
      navigate: jest.fn(),
    } as never;
    const route = { params: { projectId: 'prj-1' } } as never;

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(
        <MaterialRequestsScreen navigation={navigation} route={route} />,
      );
    });

    const json = JSON.stringify(renderer?.toJSON());
    expect(json).toContain('MR-000001');
    expect(json).toContain('high');

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
