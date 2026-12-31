import React from 'react';
import ReactTestRenderer from 'react-test-renderer';

import App from '../App';
import { useAppStore } from '../src/store';

beforeEach(() => {
  useAppStore.setState({
    authStatus: 'restoring',
    user: null,
    memberships: [],
    activeCompanyId: null,
    activePermissions: [],
    accessToken: null,
    authError: null,
    isHydrated: false,
  });
});

test('renders Login screen when unauthenticated after hydration', async () => {
  let renderer: ReactTestRenderer.ReactTestRenderer | undefined;

  await ReactTestRenderer.act(async () => {
    renderer = ReactTestRenderer.create(<App />);
  });

  const collectText = (node: unknown): string => {
    if (typeof node === 'string') {
      return node;
    }
    if (Array.isArray(node)) {
      return node.map(collectText).join(' ');
    }
    if (node && typeof node === 'object' && 'children' in node) {
      return collectText((node as { children?: unknown }).children);
    }
    return '';
  };
  const treeText = collectText(renderer?.toJSON());
  expect(treeText).toContain('Sign In');

  await ReactTestRenderer.act(async () => {
    renderer?.unmount();
  });
});

test('renders Company Selection when authenticated without active company', async () => {
  let renderer: ReactTestRenderer.ReactTestRenderer | undefined;

  await ReactTestRenderer.act(async () => {
    renderer = ReactTestRenderer.create(<App />);
  });

  await ReactTestRenderer.act(async () => {
    useAppStore.setState({
      isHydrated: true,
      authStatus: 'needs_company',
      memberships: [
        {
          membership_id: 'm1',
          company_id: 'c1',
          company_code: 'EFC',
          company_name_en: 'El Farida Contracting',
          role_code: 'owner',
          role_name_en: 'Owner',
          is_active: true,
          permissions: ['company.read'],
        },
      ],
    });
  });

  const collectText = (node: unknown): string => {
    if (typeof node === 'string') {
      return node;
    }
    if (Array.isArray(node)) {
      return node.map(collectText).join(' ');
    }
    if (node && typeof node === 'object' && 'children' in node) {
      return collectText((node as { children?: unknown }).children);
    }
    return '';
  };
  const treeText = collectText(renderer?.toJSON());
  expect(treeText).toContain('Select Company');
  expect(treeText).toContain('El Farida Contracting');

  await ReactTestRenderer.act(async () => {
    renderer?.unmount();
  });
});

test('renders Main tabs when authenticated with active company', async () => {
  let renderer: ReactTestRenderer.ReactTestRenderer | undefined;

  await ReactTestRenderer.act(async () => {
    renderer = ReactTestRenderer.create(<App />);
  });

  await ReactTestRenderer.act(async () => {
    useAppStore.setState({
      isHydrated: true,
      authStatus: 'authenticated',
      activeCompanyId: 'c1',
      activePermissions: ['company.read', 'members.read'],
      memberships: [
        {
          membership_id: 'm1',
          company_id: 'c1',
          company_code: 'EFC',
          company_name_en: 'El Farida Contracting',
          role_code: 'owner',
          role_name_en: 'Owner',
          is_active: true,
          permissions: ['company.read', 'members.read'],
        },
      ],
    });
  });

  const collectText = (node: unknown): string => {
    if (typeof node === 'string') {
      return node;
    }
    if (Array.isArray(node)) {
      return node.map(collectText).join(' ');
    }
    if (node && typeof node === 'object' && 'children' in node) {
      return collectText((node as { children?: unknown }).children);
    }
    return '';
  };
  const treeText = collectText(renderer?.toJSON());
  expect(treeText).toContain('Dashboard');
  expect(treeText).toContain('Projects');
  expect(treeText).toContain('Customers');
  expect(treeText).toContain('Finance');
  expect(treeText).toContain('Settings');

  await ReactTestRenderer.act(async () => {
    renderer?.unmount();
  });
});
