import React, { useCallback, useMemo, useState } from 'react';
import { Alert, StyleSheet, TextInput, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';

import {
  AppButton,
  AppCard,
  AppHeader,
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
  type PurchaseOrderDto,
} from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker, {
  type PickerOption,
} from '../../finance/components/SearchablePicker';

const todayIso = () => new Date().toISOString().slice(0, 10);

const ReceivePOScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'ReceivePO'>) => {
  const { poId } = route.params;
  const { t, language } = useTranslation();

  const [po, setPo] = useState<PurchaseOrderDto | null>(null);
  const [warehouses, setWarehouses] = useState<PickerOption[]>([]);
  const [warehouseId, setWarehouseId] = useState<string | null>(null);
  const [receiptDate, setReceiptDate] = useState(todayIso());
  const [notes, setNotes] = useState('');
  const [qtyMap, setQtyMap] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [poRes, whRes] = await Promise.all([
        procurementService.getPurchaseOrder(poId),
        materialsService.listWarehouses(),
      ]);
      setPo(poRes);
      setWarehouses(
        whRes.map(w => ({
          id: w.id,
          label:
            language === 'ar' && w.name_ar
              ? `${w.code} — ${w.name_ar}`
              : `${w.code} — ${w.name_en}`,
          subtitle: w.location ?? undefined,
        })),
      );
      if (whRes.length > 0 && !warehouseId) {
        setWarehouseId(whRes[0].id);
      }
      const initial: Record<string, string> = {};
      for (const line of poRes.lines) {
        const remaining = Number(line.ordered_qty) - Number(line.received_qty);
        if (remaining > 0) {
          initial[line.id] = String(remaining);
        }
      }
      setQtyMap(initial);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('procurement.loadError'));
    } finally {
      setLoading(false);
    }
  }, [language, poId, t, warehouseId]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  const receivableLines = useMemo(
    () =>
      (po?.lines ?? []).filter(
        l => Number(l.ordered_qty) - Number(l.received_qty) > 0,
      ),
    [po],
  );

  const handleSubmit = async () => {
    if (!warehouseId || !/^\d{4}-\d{2}-\d{2}$/.test(receiptDate.trim())) {
      Alert.alert(t('procurement.receivePOTitle'), t('procurement.warehouseRequired'));
      return;
    }
    const payloadLines: { po_line_id: string; received_qty: string }[] = [];
    for (const line of receivableLines) {
      const raw = (qtyMap[line.id] ?? '').trim();
      if (!raw) {
        continue;
      }
      const val = Number(raw);
      const remaining = Number(line.ordered_qty) - Number(line.received_qty);
      if (!Number.isFinite(val) || val <= 0 || val > remaining) {
        Alert.alert(t('procurement.receivePOTitle'), t('procurement.invalidReceiveQty'));
        return;
      }
      payloadLines.push({ po_line_id: line.id, received_qty: raw });
    }
    if (payloadLines.length === 0) {
      Alert.alert(t('procurement.receivePOTitle'), t('procurement.invalidReceiveQty'));
      return;
    }

    setSubmitting(true);
    try {
      await procurementService.receivePurchaseOrder(poId, {
        warehouse_id: warehouseId,
        receipt_date: receiptDate.trim(),
        notes: notes.trim() || undefined,
        lines: payloadLines,
      });
      Alert.alert(t('procurement.receivePOTitle'), t('procurement.receiveSuccess'));
      navigation.goBack();
    } catch (err) {
      Alert.alert(
        t('procurement.receivePOTitle'),
        err instanceof ApiError ? err.message : t('common.error'),
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('procurement.receivePOTitle')}
        subtitle={po?.po_number}
        showBack
        onBackPress={() => navigation.goBack()}
      />
      {loading ? (
        <LoadingIndicator />
      ) : error || !po ? (
        <AppCard style={styles.card}>
          <AppText variant="body" color="error">
            {error ?? t('procurement.loadError')}
          </AppText>
          <AppButton
            label={t('common.retry')}
            size="sm"
            variant="secondary"
            onPress={load}
          />
        </AppCard>
      ) : receivableLines.length === 0 ? (
        <AppCard style={styles.card}>
          <AppText variant="body" color="textSecondary" autoAlign>
            {t('procurement.noReceivableLines')}
          </AppText>
        </AppCard>
      ) : (
        <View style={styles.container}>
          <SearchablePicker
            label={t('procurement.selectWarehouse')}
            placeholder={t('procurement.selectWarehousePlaceholder')}
            options={warehouses}
            selectedId={warehouseId}
            onSelect={o => setWarehouseId(o.id)}
          />

          <View style={styles.field}>
            <AppText variant="label" color="textSecondary" autoAlign>
              {t('procurement.receiptDateLabel')}
            </AppText>
            <TextInput
              style={styles.input}
              value={receiptDate}
              onChangeText={setReceiptDate}
              placeholder="YYYY-MM-DD"
              placeholderTextColor={theme.colors.textMuted}
            />
          </View>

          <AppText variant="label" color="textSecondary" autoAlign>
            {t('procurement.poLinesSection')}
          </AppText>

          {receivableLines.map(line => {
            const remaining = Number(line.ordered_qty) - Number(line.received_qty);
            return (
              <AppCard key={line.id} style={styles.card}>
                <AppText variant="body" color="textPrimary" autoAlign>
                  {line.description || line.material_id}
                </AppText>
                <AppText variant="caption" color="textSecondary" autoAlign>
                  {t('procurement.remainingToReceive')}: {remaining} (
                  {Number(line.received_qty)} / {Number(line.ordered_qty)})
                </AppText>
                <AppText variant="caption" color="textMuted" autoAlign>
                  {t('procurement.receiveQtyLabel')}
                </AppText>
                <TextInput
                  style={styles.input}
                  value={qtyMap[line.id] ?? ''}
                  onChangeText={val =>
                    setQtyMap(prev => ({ ...prev, [line.id]: val }))
                  }
                  keyboardType="decimal-pad"
                  placeholder="0"
                  placeholderTextColor={theme.colors.textMuted}
                />
              </AppCard>
            );
          })}

          <View style={styles.field}>
            <AppText variant="label" color="textSecondary" autoAlign>
              {t('procurement.notesLabel')}
            </AppText>
            <TextInput
              style={styles.input}
              value={notes}
              onChangeText={setNotes}
              placeholder={t('procurement.notesLabel')}
              placeholderTextColor={theme.colors.textMuted}
            />
          </View>

          <AppButton
            label={t('procurement.confirmReceipt')}
            loading={submitting}
            onPress={handleSubmit}
          />
        </View>
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  container: { gap: theme.spacing.sm, paddingBottom: theme.spacing.xl },
  card: { gap: theme.spacing.xs },
  field: { gap: 4 },
  input: {
    backgroundColor: theme.colors.surface,
    color: theme.colors.textPrimary,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.radius.md,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm + 2,
  },
});

export default ReceivePOScreen;
