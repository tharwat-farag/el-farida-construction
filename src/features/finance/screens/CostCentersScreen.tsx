import React, { useCallback, useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Alert,
  FlatList,
  RefreshControl,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';

import { AppHeader, EmptyState, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { financeService, type CostCenterDto } from '../../../services/api';
import { theme } from '../../../theme';

const CostCentersScreen = () => {
  const { t, isRTL } = useTranslation();
  const [items, setItems] = useState<CostCenterDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [code, setCode] = useState('');
  const [nameEn, setNameEn] = useState('');

  const load = useCallback(async (isRefresh = false) => {
    try {
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);
      setItems(await financeService.listCostCenters());
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : t('financeModule.loadError'));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  const handleAdd = async () => {
    if (!code.trim() || !nameEn.trim()) {
      Alert.alert(t('financeModule.costCenters'), 'Code and name are required.');
      return;
    }
    try {
      await financeService.createCostCenter({
        code: code.trim(),
        name_en: nameEn.trim(),
        cost_center_type: 'company',
      });
      setCode('');
      setNameEn('');
      load(true);
    } catch (e: unknown) {
      Alert.alert(t('financeModule.costCenters'), e instanceof Error ? e.message : t('financeModule.loadError'));
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.costCenters')} />
      <View style={styles.formRow}>
        <TextInput style={[styles.input, styles.codeInput]} value={code} onChangeText={setCode} placeholder="CC-01" placeholderTextColor={theme.colors.textMuted} />
        <TextInput style={[styles.input, styles.nameInput]} value={nameEn} onChangeText={setNameEn} placeholder="Cost center name" placeholderTextColor={theme.colors.textMuted} />
        <TouchableOpacity style={styles.addBtn} onPress={handleAdd}>
          <Text style={styles.addBtnText}>+</Text>
        </TouchableOpacity>
      </View>
      {loading ? (
        <ActivityIndicator color={theme.colors.primary} style={styles.loader} />
      ) : (
        <FlatList
          data={items}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => load(true)} tintColor={theme.colors.primary} />}
          ListEmptyComponent={<EmptyState icon="layers-outline" title={t('financeModule.costCenters')} message={error ?? t('financeModule.empty')} />}
          renderItem={({ item }) => (
            <View style={styles.card}>
              <Text style={styles.code}>{item.code}</Text>
              <View style={styles.info}>
                <Text style={styles.name}>{(isRTL && item.name_ar) || item.name_en}</Text>
                <Text style={styles.meta}>{item.cost_center_type}</Text>
              </View>
            </View>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  formRow: { flexDirection: 'row', padding: theme.spacing.md, gap: theme.spacing.xs },
  input: {
    backgroundColor: theme.colors.surface,
    color: theme.colors.textPrimary,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.radius.md,
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.sm,
  },
  codeInput: { width: 88 },
  nameInput: { flex: 1 },
  addBtn: {
    backgroundColor: theme.colors.primary,
    borderRadius: theme.radius.md,
    width: 44,
    alignItems: 'center',
    justifyContent: 'center',
  },
  addBtnText: { color: theme.colors.background, fontWeight: '700', fontSize: 20 },
  loader: { marginTop: theme.spacing.xl },
  list: { paddingHorizontal: theme.spacing.md, gap: theme.spacing.sm, flexGrow: 1 },
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.md,
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  code: { color: theme.colors.primary, fontWeight: '700', minWidth: 56 },
  info: { flex: 1 },
  name: { color: theme.colors.textPrimary, fontSize: 15, fontWeight: '600' },
  meta: { color: theme.colors.textMuted, fontSize: 12 },
});

export default CostCentersScreen;
