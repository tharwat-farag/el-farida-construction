import React, { useCallback, useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackScreenProps } from '../../../navigation/types';
import {
  ApiError,
  materialsService,
  procurementService,
  type MaterialRequestDetailDto,
  type SupplierDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const ConvertMRToPOScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'ConvertMRToPO'>) => {
  const { mrId } = route.params;
  const { t } = useTranslation();
  const defaultCurrency = useAppStore(state => state.currency);

  const [mr, setMr] = useState<MaterialRequestDetailDto | null>(null);
  const [suppliers, setSuppliers] = useState<SupplierDto[]>([]);
  const [supplierId, setSupplierId] = useState('');
  const [orderDate, setOrderDate] = useState(
    () => new Date().toISOString().slice(0, 10),
  );
  const [currencyCode, setCurrencyCode] = useState<string>(defaultCurrency || 'EGP');
  const [lineQty, setLineQty] = useState<Record<string, string>>({});
  const [linePrice, setLinePrice] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [detail, supRes] = await Promise.all([
        procurementService.getMaterialRequest(mrId),
        materialsService.listSuppliers({ page: 1, page_size: 50 }),
      ]);
      setMr(detail);
      setSuppliers(supRes.items);
      if (supRes.items.length > 0) {
        setSupplierId(supRes.items[0].id);
      }
      const qInit: Record<string, string> = {};
      const pInit: Record<string, string> = {};
      for (const ln of detail.lines) {
        const remaining = Number(ln.approved_qty) - Number(ln.ordered_qty);
        if (remaining > 0) {
          qInit[ln.id] = String(remaining);
          pInit[ln.id] = '0';
        }
      }
      setLineQty(qInit);
      setLinePrice(pInit);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  }, [mrId, t]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const convertibleLines = (mr?.lines ?? []).filter(
    ln => Number(ln.approved_qty) - Number(ln.ordered_qty) > 0,
  );

  const handleConvert = async () => {
    if (!supplierId || convertibleLines.length === 0) {
      setError(t('procurement.noConvertibleLines'));
      return;
    }
    const payloadLines = convertibleLines
      .map(ln => ({
        mr_line_id: ln.id,
        ordered_qty: (lineQty[ln.id] ?? '').trim(),
        unit_price: (linePrice[ln.id] ?? '0').trim(),
      }))
      .filter(ln => Number(ln.ordered_qty) > 0);

    if (payloadLines.length === 0) {
      setError(t('procurement.noConvertibleLines'));
      return;
    }

    setIsSaving(true);
    setError(null);
    try {
      await procurementService.convertMaterialRequestToPO(mrId, {
        supplier_id: supplierId,
        order_date: orderDate.trim(),
        currency_code: currencyCode.trim().toUpperCase(),
        lines: payloadLines,
      });
      navigation.goBack();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <ScreenContainer scrollable contentContainerStyle={styles.container}>
      <AppHeader
        title={t('procurement.convertToPOTitle')}
        onBackPress={() => navigation.goBack()}
      />

      {error ? (
        <AppCard variant="secondary">
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {isLoading ? (
        <LoadingIndicator />
      ) : convertibleLines.length === 0 ? (
        <AppCard>
          <AppText variant="label" color="textMuted" align="center">
            {t('procurement.noConvertibleLines')}
          </AppText>
        </AppCard>
      ) : (
        <AppCard style={styles.section}>
          <AppText variant="label" color="textPrimary" autoAlign>
            {t('procurement.selectSupplier')}
          </AppText>
          <View style={styles.chipRow}>
            {suppliers.map(sup => (
              <AppButton
                key={sup.id}
                size="sm"
                variant={supplierId === sup.id ? 'primary' : 'outline'}
                label={`${sup.code} — ${sup.name}`}
                onPress={() => setSupplierId(sup.id)}
              />
            ))}
          </View>

          <AppInput
            label={t('procurement.orderDateLabel')}
            value={orderDate}
            onChangeText={setOrderDate}
            placeholder="YYYY-MM-DD"
          />

          <AppInput
            label={t('procurement.currencyLabel')}
            value={currencyCode}
            onChangeText={setCurrencyCode}
            autoCapitalize="characters"
            placeholder="EGP"
          />

          {convertibleLines.map(ln => {
            const remaining = Number(ln.approved_qty) - Number(ln.ordered_qty);
            return (
              <View key={ln.id} style={styles.lineBox}>
                <AppText variant="caption" color="primary" autoAlign>
                  {t('procurement.remainingApprovedLabel')}: {remaining}
                </AppText>
                <AppInput
                  label={t('procurement.orderQtyLabel')}
                  value={lineQty[ln.id] ?? ''}
                  onChangeText={v => setLineQty(prev => ({ ...prev, [ln.id]: v }))}
                  keyboardType="decimal-pad"
                />
                <AppInput
                  label={t('procurement.unitPriceLabel')}
                  value={linePrice[ln.id] ?? ''}
                  onChangeText={v => setLinePrice(prev => ({ ...prev, [ln.id]: v }))}
                  keyboardType="decimal-pad"
                />
              </View>
            );
          })}

          <AppButton
            label={t('procurement.createPOAction')}
            loading={isSaving}
            fullWidth
            onPress={handleConvert}
          />
        </AppCard>
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  container: {
    gap: theme.spacing.md,
    paddingBottom: theme.spacing.xl,
  },
  section: {
    gap: theme.spacing.sm,
  },
  chipRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.xs,
  },
  lineBox: {
    gap: theme.spacing.xs,
    paddingVertical: theme.spacing.xs,
    borderTopWidth: StyleSheet.hairlineWidth,
    borderTopColor: theme.colors.border,
  },
});

export default ConvertMRToPOScreen;
