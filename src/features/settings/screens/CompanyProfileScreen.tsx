import React, { useEffect, useState } from 'react';
import { StyleSheet } from 'react-native';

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
import { ApiError, companiesService } from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const CompanyProfileScreen = ({
  navigation,
}: MainStackScreenProps<'CompanyProfile'>) => {
  const { t } = useTranslation();
  const activeCompanyId = useAppStore(state => state.activeCompanyId);
  const hasPermission = useAppStore(state => state.hasPermission);
  const refreshProfile = useAppStore(state => state.refreshProfile);

  const canEdit = hasPermission('company.update');

  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [nameEn, setNameEn] = useState('');
  const [nameAr, setNameAr] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [address, setAddress] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      if (!activeCompanyId) {
        setIsLoading(false);
        return;
      }
      try {
        const company = await companiesService.getById(activeCompanyId);
        if (!mounted) {
          return;
        }
        setNameEn(company.name_en);
        setNameAr(company.name_ar ?? '');
        setEmail(company.email ?? '');
        setPhone(company.phone ?? '');
        setAddress(company.address ?? '');
      } catch (err) {
        if (mounted) {
          setError(err instanceof ApiError ? err.message : t('common.error'));
        }
      } finally {
        if (mounted) {
          setIsLoading(false);
        }
      }
    };
    load();
    return () => {
      mounted = false;
    };
  }, [activeCompanyId, t]);

  const handleSave = async () => {
    if (!activeCompanyId || !nameEn.trim()) {
      setError(t('auth.validationRequired'));
      return;
    }
    setError(null);
    setSuccess(null);
    setIsSaving(true);
    try {
      await companiesService.update(activeCompanyId, {
        name_en: nameEn.trim(),
        name_ar: nameAr.trim() || undefined,
        email: email.trim() || undefined,
        phone: phone.trim() || undefined,
        address: address.trim() || undefined,
      });
      await refreshProfile();
      setSuccess(t('common.success'));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading) {
    return <LoadingIndicator fullScreen />;
  }

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('company.profileTitle')}
        subtitle={t('company.profileSubtitle')}
        showBack
        onBackPress={navigation.goBack}
      />

      <AppCard style={styles.card}>
        <AppInput
          label={t('company.nameEnLabel')}
          value={nameEn}
          onChangeText={setNameEn}
          editable={canEdit}
        />
        <AppInput
          label={t('company.nameArLabel')}
          value={nameAr}
          onChangeText={setNameAr}
          editable={canEdit}
        />
        <AppInput
          label={t('company.emailLabel')}
          value={email}
          onChangeText={setEmail}
          editable={canEdit}
          keyboardType="email-address"
          autoCapitalize="none"
        />
        <AppInput
          label={t('company.phoneLabel')}
          value={phone}
          onChangeText={setPhone}
          editable={canEdit}
          keyboardType="phone-pad"
        />
        <AppInput
          label={t('company.addressLabel')}
          value={address}
          onChangeText={setAddress}
          editable={canEdit}
        />

        {error ? (
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        ) : null}

        {success ? (
          <AppText variant="caption" color="success" autoAlign>
            {success}
          </AppText>
        ) : null}

        {canEdit ? (
          <AppButton
            label={t('company.saveProfile')}
            onPress={handleSave}
            loading={isSaving}
            fullWidth
            size="lg"
          />
        ) : null}
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: {
    gap: theme.spacing.md,
  },
});

export default CompanyProfileScreen;
