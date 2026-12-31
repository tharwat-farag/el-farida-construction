import React, { useState } from 'react';
import { StyleSheet } from 'react-native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackScreenProps } from '../../../navigation/types';
import { ApiError, realEstateService } from '../../../services/api';
import { theme } from '../../../theme';

const ConvertReservationToSaleScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'ConvertReservationToSale'>) => {
  const {
    reservationId,
    unitId,
    customerId,
    currencyCode,
    reservationAmount,
  } = route.params;
  const { t } = useTranslation();

  const [contractNumber, setContractNumber] = useState('');
  const [amount, setAmount] = useState('');
  const [downPayment, setDownPayment] = useState(reservationAmount || '0');
  const [saleDate, setSaleDate] = useState(() =>
    new Date().toISOString().slice(0, 10),
  );
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async () => {
    if (!contractNumber.trim() || !amount.trim() || Number(amount) <= 0) {
      setError(t('auth.validationRequired'));
      return;
    }
    setIsSaving(true);
    setError(null);
    try {
      await realEstateService.convertReservationToSale(reservationId, {
        unit_id: unitId,
        customer_id: customerId,
        contract_number: contractNumber.trim(),
        currency_code: currencyCode,
        amount: amount.trim(),
        down_payment_amount: downPayment.trim() || '0',
        sale_date: saleDate.trim(),
      });
      navigation.replace('PropertySales');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <ScreenContainer scrollable contentContainerStyle={styles.container}>
      <AppHeader
        title={t('realEstate.convertToSaleTitle')}
        onBackPress={() => navigation.goBack()}
      />

      {error ? (
        <AppCard variant="secondary">
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      <AppCard style={styles.section}>
        <AppInput
          label={t('realEstate.contractNumber')}
          value={contractNumber}
          onChangeText={setContractNumber}
          placeholder="SALE-0001"
        />
        <AppInput
          label={`${t('realEstate.saleAmount')} (${currencyCode})`}
          value={amount}
          onChangeText={setAmount}
          keyboardType="decimal-pad"
          placeholder="2500000"
        />
        <AppInput
          label={`${t('realEstate.downPayment')} (${currencyCode})`}
          value={downPayment}
          onChangeText={setDownPayment}
          keyboardType="decimal-pad"
        />
        <AppInput
          label={t('realEstate.saleDate')}
          value={saleDate}
          onChangeText={setSaleDate}
          placeholder="YYYY-MM-DD"
        />
        <AppButton
          label={t('realEstate.convertToSale')}
          loading={isSaving}
          fullWidth
          onPress={handleSubmit}
        />
      </AppCard>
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
});

export default ConvertReservationToSaleScreen;
