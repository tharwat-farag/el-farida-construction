import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, TextInput, TouchableOpacity } from 'react-native';
import { useNavigation } from '@react-navigation/native';

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { customersService, realEstateService } from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker, { type PickerOption } from '../../finance/components/SearchablePicker';

const ReservationFormScreen = () => {
  const { t } = useTranslation();
  const navigation = useNavigation();
  const [units, setUnits] = useState<PickerOption[]>([]);
  const [customers, setCustomers] = useState<PickerOption[]>([]);
  const [unitId, setUnitId] = useState<string | null>(null);
  const [customerId, setCustomerId] = useState<string | null>(null);
  const [amount, setAmount] = useState('');
  const [currencyCode, setCurrencyCode] = useState('EGP');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    realEstateService
      .listUnits({ status: 'available' })
      .then(rows =>
        setUnits(
          rows.map(u => ({
            id: u.id,
            label: u.unit_code,
            subtitle: `${u.currency_code} ${u.list_price} • ${u.area_sqm} m²`,
          })),
        ),
      )
      .catch(() => {});
    customersService
      .list({ page: 1, page_size: 100 })
      .then(res => setCustomers(res.items.map(c => ({ id: c.id, label: c.name, subtitle: c.code }))))
      .catch(() => {});
  }, []);

  const handleSave = async () => {
    if (!unitId || !customerId || !amount.trim()) {
      Alert.alert(t('realEstate.reservationsTitle'), t('realEstate.reservationValidation'));
      return;
    }
    setSaving(true);
    try {
      await realEstateService.createReservation({
        unit_id: unitId,
        customer_id: customerId,
        currency_code: currencyCode.trim().toUpperCase(),
        reservation_amount: amount.trim(),
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert(
        t('realEstate.reservationsTitle'),
        e instanceof Error ? e.message : t('realEstate.reservationError'),
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('realEstate.reservationsTitle')} />
      <ScrollView contentContainerStyle={styles.content}>
        <SearchablePicker
          label={t('realEstate.availableUnit')}
          placeholder={t('realEstate.selectUnit')}
          options={units}
          selectedId={unitId}
          onSelect={o => setUnitId(o.id)}
        />
        <SearchablePicker
          label={t('realEstate.customerLabel')}
          placeholder={t('realEstate.selectCustomer')}
          options={customers}
          selectedId={customerId}
          onSelect={o => setCustomerId(o.id)}
        />
        <Text style={styles.label}>{t('realEstate.reservationAmount')}</Text>
        <TextInput style={styles.input} value={amount} onChangeText={setAmount} keyboardType="decimal-pad" placeholder="0.00" placeholderTextColor={theme.colors.textMuted} />
        <Text style={styles.label}>{t('realEstate.currencyLabel')}</Text>
        <TextInput style={styles.input} value={currencyCode} onChangeText={setCurrencyCode} autoCapitalize="characters" maxLength={3} />
        <TouchableOpacity style={styles.saveBtn} onPress={handleSave} disabled={saving}>
          <Text style={styles.saveBtnText}>{t('realEstate.confirmReservation')}</Text>
        </TouchableOpacity>
      </ScrollView>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  content: { padding: theme.spacing.md, gap: theme.spacing.sm },
  label: { color: theme.colors.textSecondary, fontSize: 13, fontWeight: '600' },
  input: {
    backgroundColor: theme.colors.surface,
    color: theme.colors.textPrimary,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.radius.md,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm + 2,
  },
  saveBtn: {
    backgroundColor: theme.colors.primary,
    borderRadius: theme.radius.md,
    paddingVertical: theme.spacing.md,
    alignItems: 'center',
    marginTop: theme.spacing.sm,
  },
  saveBtnText: { color: theme.colors.background, fontWeight: '700', fontSize: 15 },
});

export default ReservationFormScreen;
