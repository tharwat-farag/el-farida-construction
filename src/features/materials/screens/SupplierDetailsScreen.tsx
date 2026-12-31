import React, { useCallback, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService, type SupplierDto } from '../../../services/api';
import { theme } from '../../../theme';

const SupplierDetailsScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'SupplierDetails'>>();
  const { supplierId } = route.params;
  const { t } = useTranslation();

  const [supplier, setSupplier] = useState<SupplierDto | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setSupplier(await materialsService.getSupplier(supplierId));
    } catch {
      setSupplier(null);
    } finally {
      setLoading(false);
    }
  }, [supplierId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  if (loading) return <ScreenContainer><LoadingIndicator /></ScreenContainer>;
  if (!supplier) return <ScreenContainer><EmptyState title={t('inventory.suppliersTitle')} message={t('inventory.empty')} /></ScreenContainer>;

  return (
    <ScreenContainer scrollable>
      <AppHeader title={supplier.name} subtitle={supplier.code} />
      <AppCard style={styles.card}>
        <AppText variant="caption" color="textMuted">Phone: {supplier.phone ?? '-'}</AppText>
        <AppText variant="caption" color="textMuted">Email: {supplier.email ?? '-'}</AppText>
        <AppText variant="caption" color="textMuted">Payment Terms: {supplier.payment_terms ?? '-'}</AppText>
        <AppText variant="caption" color="textMuted">Rating: {supplier.avg_rating ?? 'Not rated'}</AppText>
      </AppCard>
      <View style={styles.actions}>
        <AppButton
          label={t('inventory.supplierPricesTitle')}
          size="sm"
          variant="secondary"
          onPress={() => navigation.navigate('SupplierPrices', { supplierId: supplier.id })}
        />
      </View>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.xs, marginBottom: theme.spacing.md },
  actions: { gap: theme.spacing.sm },
});

export default SupplierDetailsScreen;
