import React, { useEffect } from 'react';
import {
  DarkTheme,
  NavigationContainer,
  type Theme as NavigationTheme,
} from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';

import { LoadingIndicator } from '../components';
import { useAppStore } from '../store';
import { theme } from '../theme';
import AuthNavigator from './AuthNavigator';
import CompanySetupNavigator from './CompanySetupNavigator';
import MainNavigator from './MainNavigator';
import type { RootStackParamList } from './types';

const Stack = createNativeStackNavigator<RootStackParamList>();

const navigationTheme: NavigationTheme = {
  ...DarkTheme,
  colors: {
    ...DarkTheme.colors,
    primary: theme.colors.primary,
    background: theme.colors.background,
    card: theme.colors.surface,
    text: theme.colors.textPrimary,
    border: theme.colors.border,
    notification: theme.colors.primary,
  },
};

const renderExpiredAuth = () => (
  <AuthNavigator initialRouteName="SessionExpired" />
);

const RootNavigator = () => {
  const isHydrated = useAppStore(state => state.isHydrated);
  const authStatus = useAppStore(state => state.authStatus);
  const hydrate = useAppStore(state => state.hydrate);

  useEffect(() => {
    hydrate();
  }, [hydrate]);

  if (!isHydrated || authStatus === 'restoring') {
    return <LoadingIndicator fullScreen />;
  }

  return (
    <NavigationContainer theme={navigationTheme}>
      <Stack.Navigator
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: theme.colors.background },
        }}
      >
        {authStatus === 'authenticated' ? (
          <Stack.Screen name="Main" component={MainNavigator} />
        ) : authStatus === 'needs_company' ? (
          <Stack.Screen name="CompanySetup" component={CompanySetupNavigator} />
        ) : authStatus === 'session_expired' ? (
          <Stack.Screen name="Auth" component={renderExpiredAuth} />
        ) : (
          <Stack.Screen name="Auth" component={AuthNavigator} />
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
};

export default RootNavigator;
