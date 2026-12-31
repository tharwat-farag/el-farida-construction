import React from 'react';
import { Text } from 'react-native';
import ReactTestRenderer from 'react-test-renderer';

import ProjectsScreen from '../src/features/projects/screens/ProjectsScreen';
import { projectsService } from '../src/services/api';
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

jest.mock('../src/services/api/projectsService', () => ({
  projectsService: {
    list: jest.fn(),
    getById: jest.fn(),
    create: jest.fn(),
    update: jest.fn(),
    changeStatus: jest.fn(),
    archive: jest.fn(),
    restore: jest.fn(),
    getSummary: jest.fn(),
    getActivity: jest.fn(),
    listMembers: jest.fn(),
    addMember: jest.fn(),
    updateMemberRole: jest.fn(),
    removeMember: jest.fn(),
  },
}));

const mockedList = projectsService.list as jest.Mock;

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

describe('ProjectsScreen', () => {
  beforeEach(() => {
    jest.useFakeTimers();
    jest.clearAllMocks();
    ReactTestRenderer.act(() => {
      useAppStore.setState({
        language: 'en',
        authStatus: 'authenticated',
        activeCompanyId: 'c1',
        activePermissions: ['projects.read', 'projects.create'],
      });
    });
  });

  afterEach(() => {
    jest.clearAllTimers();
    jest.useRealTimers();
  });

  it('renders contracting and development project cards with stats', async () => {
    mockedList.mockResolvedValue({
      items: [
        {
          id: 'p1',
          company_id: 'c1',
          code: 'PRJ-000001',
          name: 'New Cairo Villa',
          activity: 'contracting',
          status: 'in_progress',
          priority: 'high',
          progress_percent: '45.0000',
          customer_name: 'Horizon Group',
          currency_code: 'EGP',
          budget_amount: '4000000.0000',
          created_at: '2026-12-25T10:00:00Z',
          updated_at: '2026-12-25T10:00:00Z',
        },
      ],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
      has_next_page: false,
      counts: {
        total: 1,
        planned: 0,
        in_progress: 1,
        on_hold: 0,
        completed: 0,
        cancelled: 0,
        archived: 0,
      },
    });

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<ProjectsScreen />);
    });
    await ReactTestRenderer.act(async () => {
      jest.advanceTimersByTime(300);
      await Promise.resolve();
    });

    const text = collectTexts(renderer!);
    expect(text).toContain('New Cairo Villa');
    expect(text).toContain('PRJ-000001');
    expect(text).toContain('45%');
    expect(text).toContain('Add Project');

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });

  it('hides Add Project button when user lacks projects.create and renders Arabic empty state', async () => {
    ReactTestRenderer.act(() => {
      useAppStore.setState({
        language: 'ar',
        activePermissions: ['projects.read'],
      });
    });
    mockedList.mockResolvedValue({
      items: [],
      total: 0,
      page: 1,
      page_size: 20,
      total_pages: 1,
      has_next_page: false,
      counts: {
        total: 0,
        planned: 0,
        in_progress: 0,
        on_hold: 0,
        completed: 0,
        cancelled: 0,
        archived: 0,
      },
    });

    let renderer: ReactTestRenderer.ReactTestRenderer | undefined;
    await ReactTestRenderer.act(async () => {
      renderer = ReactTestRenderer.create(<ProjectsScreen />);
    });
    await ReactTestRenderer.act(async () => {
      jest.advanceTimersByTime(300);
      await Promise.resolve();
    });

    const text = collectTexts(renderer!);
    expect(text).toContain('المشاريع');
    expect(text).toContain('لا توجد مشاريع بعد');
    expect(text).not.toContain('إضافة مشروع');

    await ReactTestRenderer.act(async () => {
      renderer?.unmount();
    });
  });
});
