import React from 'react';
import { createNativeStackNavigator } from '@react-navigation/native-stack';

import CompanySelectionScreen from '../features/settings/screens/CompanySelectionScreen';
import CreateCompanyScreen from '../features/settings/screens/CreateCompanyScreen';
import { theme } from '../theme';
import type { CompanyStackParamList } from './types';

const Stack = createNativeStackNavigator<CompanyStackParamList>();

const CompanySetupNavigator = () => {
  return (
    <Stack.Navigator
      screenOptions={{
        headerShown: false,
        contentStyle: { backgroundColor: theme.colors.background },
      }}
    >
      <Stack.Screen
        name="CompanySelection"
        component={CompanySelectionScreen}
      />
      <Stack.Screen name="CreateCompany" component={CreateCompanyScreen} />
    </Stack.Navigator>
  );
};

export default CompanySetupNavigator;
