import React, { useCallback, useState } from 'react';
import { Alert, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { AppButton, AppCard, AppHeader, AppText, EmptyState, LoadingIndicator, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { materialsService, type MaterialDto } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const MaterialDetailsScreen = () => {
  const navigation = useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'MaterialDetails'>>();
  const { materialId } = route.params;
  const { t } = useTranslation();
  const hasPermission = useAppStore(state => state.hasPermission);

  const [material, setMaterial] = useState<MaterialDto | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setMaterial(await materialsService.getMaterial(materialId));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load material.');
    } finally {
      setLoading(false);
    }
  }, [materialId]);

  useFocusEffect(useCallback(() => {
    load();
  }, [load]));

  const toggleArchive = async () => {
    if (!material) return;
    try {
      if (material.deleted_at) {
        await materialsService.restoreMaterial(material.id);
      } else {
        await materialsService.archiveMaterial(material.id);
      }
      load();
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Operation failed.');
    }
  };

  if (loading) return <ScreenContainer><LoadingIndicator /></ScreenContainer>;
  if (error || !material) {
    return (
      <ScreenContainer>
        <EmptyState title={t('inventory.materialsTitle')} message={error ?? t('inventory.empty')} actionLabel={t('inventory.retry')} onActionPress={() => load()} />
      </ScreenContainer>
    );
  }

  return (
    <ScreenContainer scrollable>
      <AppHeader title={material.name_en} subtitle={material.code} />
      <AppCard style={styles.card}>
        {material.name_ar ? <AppText variant="body" color="textSecondary">{material.name_ar}</AppText> : null}
        <AppText variant="caption" color="textMuted">Unit: {material.unit_code ?? '-'}</AppText>
        <AppText variant="caption" color="textMuted">Brand: {material.brand ?? '-'}</AppText>
        <AppText variant="caption" color="textMuted">Default Wastage: {material.default_wastage_percent}%</AppText>
        <AppText variant="caption" color="textMuted">Low Stock Threshold: {material.low_stock_threshold}</AppText>
        {material.description ? <AppText variant="body" color="textPrimary">{material.description}</AppText> : null}
      </AppCard>
      <View style={styles.actions}>
        <AppButton
          label={t('inventory.supplierPricesTitle')}
          size="sm"
          variant="secondary"
          onPress={() => navigation.navigate('SupplierPrices', { materialId: material.id })}
        />
        <AppButton
          label={t('inventory.movementsTitle')}
          size="sm"
          variant="secondary"
          onPress={() => navigation.navigate('StockMovements', { materialId: material.id })}
        />
        {hasPermission(material.deleted_at ? 'materials.restore' : 'materials.archive') ? (
          <AppButton
            label={material.deleted_at ? t('inventory.restore') : t('inventory.archive')}
            size="sm"
            variant="outline"
            onPress={() => toggleArchive()}
          />
        ) : null}
      </View>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: { gap: theme.spacing.xs, marginBottom: theme.spacing.md },
  actions: { gap: theme.spacing.sm },
});

export default MaterialDetailsScreen;
