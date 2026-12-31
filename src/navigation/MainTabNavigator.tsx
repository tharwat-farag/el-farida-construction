import React from 'react';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import CustomersScreen from '../features/customers/screens/CustomersScreen';
import DashboardScreen from '../features/dashboard/screens/DashboardScreen';
import FinanceScreen from '../features/finance/screens/FinanceScreen';
import ProjectsScreen from '../features/projects/screens/ProjectsScreen';
import SettingsScreen from '../features/settings/screens/SettingsScreen';
import { useTranslation } from '../hooks';
import { theme } from '../theme';
import type { MainTabParamList } from './types';

const Tab = createBottomTabNavigator<MainTabParamList>();

const TAB_ICONS = {
  Dashboard: { active: 'home', inactive: 'home-outline' },
  Projects: { active: 'business', inactive: 'business-outline' },
  Customers: { active: 'people', inactive: 'people-outline' },
  Finance: { active: 'wallet', inactive: 'wallet-outline' },
  Settings: { active: 'settings', inactive: 'settings-outline' },
} as const;

const renderTabIcon = (
  routeName: keyof MainTabParamList,
  focused: boolean,
  color: string,
  size: number,
) => {
  const iconSet = TAB_ICONS[routeName];
  return (
    <Ionicons
      name={focused ? iconSet.active : iconSet.inactive}
      size={size}
      color={color}
    />
  );
};

const MainTabNavigator = () => {
  const { t, direction } = useTranslation();

  return (
    <Tab.Navigator
      screenOptions={({ route }) => ({
        headerShown: false,
        tabBarActiveTintColor: theme.colors.primary,
        tabBarInactiveTintColor: theme.colors.textMuted,
        tabBarStyle: {
          backgroundColor: theme.colors.surface,
          borderTopColor: theme.colors.border,
          height: theme.layout.tabBarHeight,
          paddingBottom: theme.spacing.sm,
          paddingTop: theme.spacing.sm,
          direction,
        },
        tabBarLabelStyle: {
          fontSize: theme.fontSizes.xs,
          fontWeight: theme.fontWeights.semibold,
        },
        tabBarIcon: ({ focused, color, size }) =>
          renderTabIcon(route.name, focused, color, size),
      })}
    >
      <Tab.Screen
        name="Dashboard"
        component={DashboardScreen}
        options={{ tabBarLabel: t('nav.dashboard') }}
      />
      <Tab.Screen
        name="Projects"
        component={ProjectsScreen}
        options={{ tabBarLabel: t('nav.projects') }}
      />
      <Tab.Screen
        name="Customers"
        component={CustomersScreen}
        options={{ tabBarLabel: t('nav.customers') }}
      />
      <Tab.Screen
        name="Finance"
        component={FinanceScreen}
        options={{ tabBarLabel: t('nav.finance') }}
      />
      <Tab.Screen
        name="Settings"
        component={SettingsScreen}
        options={{ tabBarLabel: t('nav.settings') }}
      />
    </Tab.Navigator>
  );
};

export default MainTabNavigator;
