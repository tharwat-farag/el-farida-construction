import React, { useState } from 'react';
import { StyleSheet, View } from 'react-native';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  ScreenContainer,
} from '../../../components';
import { SUPPORTED_CURRENCIES } from '../../../constants';
import { useTranslation } from '../../../hooks';
import { ApiError, companiesService } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

interface Props {
  navigation: {
    goBack: () => void;
  };
}

const CreateCompanyScreen = ({ navigation }: Props) => {
  const { t, language } = useTranslation();
  const refreshProfile = useAppStore(state => state.refreshProfile);
  const switchCompany = useAppStore(state => state.switchCompany);

  const [code, setCode] = useState('');
  const [nameEn, setNameEn] = useState('');
  const [nameAr, setNameAr] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [address, setAddress] = useState('');
  const [baseCurrency, setBaseCurrency] = useState('EGP');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCreate = async () => {
    if (!code.trim() || !nameEn.trim()) {
      setError(t('auth.validationRequired'));
      return;
    }
    setError(null);
    setIsLoading(true);
    try {
      const created = await companiesService.create({
        code: code.trim().toUpperCase(),
        name_en: nameEn.trim(),
        name_ar: nameAr.trim() || undefined,
        email: email.trim() || undefined,
        phone: phone.trim() || undefined,
        address: address.trim() || undefined,
        base_currency_code: baseCurrency,
        default_language: language,
      });
      await refreshProfile();
      await switchCompany(created.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('company.createTitle')}
        subtitle={t('company.createSubtitle')}
        showBack
        onBackPress={navigation.goBack}
      />

      <AppCard style={styles.card}>
        <AppInput
          label={t('company.codeLabel')}
          value={code}
          onChangeText={setCode}
          autoCapitalize="characters"
          placeholder="ELFARIDA"
        />
        <AppInput
          label={t('company.nameEnLabel')}
          value={nameEn}
          onChangeText={setNameEn}
        />
        <AppInput
          label={t('company.nameArLabel')}
          value={nameAr}
          onChangeText={setNameAr}
        />
        <AppInput
          label={t('company.emailLabel')}
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoCapitalize="none"
        />
        <AppInput
          label={t('company.phoneLabel')}
          value={phone}
          onChangeText={setPhone}
          keyboardType="phone-pad"
        />
        <AppInput
          label={t('company.addressLabel')}
          value={address}
          onChangeText={setAddress}
        />

        <AppText variant="label" color="textSecondary" autoAlign>
          {t('company.currencyLabel')}
        </AppText>
        <View style={styles.currencyRow}>
          {SUPPORTED_CURRENCIES.map(item => (
            <AppButton
              key={item.code}
              label={item.code}
              size="sm"
              variant={baseCurrency === item.code ? 'primary' : 'secondary'}
              onPress={() => setBaseCurrency(item.code)}
            />
          ))}
        </View>

        {error ? (
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        ) : null}

        <AppButton
          label={t('company.createBtn')}
          onPress={handleCreate}
          loading={isLoading}
          fullWidth
          size="lg"
        />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: {
    gap: theme.spacing.md,
  },
  currencyRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
  },
});

export default CreateCompanyScreen;
