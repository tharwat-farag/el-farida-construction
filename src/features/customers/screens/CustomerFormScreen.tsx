import React, { useEffect, useState } from 'react';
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
import { SUPPORTED_CURRENCIES } from '../../../constants';
import { useTranslation } from '../../../hooks';
import type { MainStackScreenProps } from '../../../navigation/types';
import {
  ApiError,
  customersService,
  type CustomerStatusDto,
  type CustomerTypeDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const CustomerFormScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'CustomerForm'>) => {
  const customerId = route.params?.customerId;
  const isEdit = Boolean(customerId);
  const { t } = useTranslation();

  const [isLoading, setIsLoading] = useState(isEdit);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Basic
  const [code, setCode] = useState('');
  const [customerType, setCustomerType] =
    useState<CustomerTypeDto>('individual');
  const [name, setName] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [taxNumber, setTaxNumber] = useState('');
  const [nationalId, setNationalId] = useState('');
  const [commercialReg, setCommercialReg] = useState('');

  // Contact
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [secondaryPhone, setSecondaryPhone] = useState('');

  // Address
  const [country, setCountry] = useState('Egypt');
  const [city, setCity] = useState('');
  const [address, setAddress] = useState('');
  const [postalCode, setPostalCode] = useState('');

  // Business
  const [category, setCategory] = useState('');
  const [industry, setIndustry] = useState('');
  const [source, setSource] = useState('');
  const [status, setStatus] = useState<CustomerStatusDto>('active');
  const [tagsText, setTagsText] = useState('');

  // Financial
  const [preferredCurrency, setPreferredCurrency] = useState('EGP');
  const [paymentTerms, setPaymentTerms] = useState('');
  const [creditLimit, setCreditLimit] = useState('');

  // Notes
  const [notes, setNotes] = useState('');

  useEffect(() => {
    if (!customerId) {
      return;
    }
    let mounted = true;
    const load = async () => {
      try {
        const c = await customersService.getById(customerId);
        if (!mounted) {
          return;
        }
        setCode(c.code);
        setCustomerType(c.customer_type);
        setName(c.name);
        setDisplayName(c.display_name ?? '');
        setTaxNumber(c.tax_number ?? '');
        setNationalId(c.national_id ?? '');
        setCommercialReg(c.commercial_registration ?? '');
        setEmail(c.email ?? '');
        setPhone(c.phone ?? '');
        setSecondaryPhone(c.secondary_phone ?? '');
        setCountry(c.country ?? 'Egypt');
        setCity(c.city ?? '');
        setAddress(c.address ?? '');
        setPostalCode(c.postal_code ?? '');
        setCategory(c.category ?? '');
        setIndustry(c.industry ?? '');
        setSource(c.source ?? '');
        setStatus(c.status);
        setTagsText(c.tags?.join(', ') ?? '');
        setPreferredCurrency(c.preferred_currency_code ?? 'EGP');
        setPaymentTerms(c.payment_terms ?? '');
        setCreditLimit(
          c.credit_limit !== null && c.credit_limit !== undefined
            ? String(c.credit_limit)
            : '',
        );
        setNotes(c.notes ?? '');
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
  }, [customerId, t]);

  const navigateBackSafe = () => {
    if (navigation.canGoBack()) {
      navigation.goBack();
    } else {
      navigation.navigate('Tabs', { screen: 'Customers' });
    }
  };

  const handleSave = async () => {
    if (isSaving) {
      return;
    }
    if (name.trim().length < 2) {
      setError(t('customers.nameRequired'));
      return;
    }
    if (email.trim() && !EMAIL_PATTERN.test(email.trim())) {
      setError(t('customers.invalidEmail'));
      return;
    }
    const parsedCredit =
      creditLimit.trim() === '' ? null : Number(creditLimit.trim());
    if (
      parsedCredit !== null &&
      (Number.isNaN(parsedCredit) || parsedCredit < 0)
    ) {
      setError(t('customers.invalidCreditLimit'));
      return;
    }

    setError(null);
    setIsSaving(true);
    try {
      const payload = {
        code: code.trim() || undefined,
        customer_type: customerType,
        name: name.trim(),
        display_name: displayName.trim() || undefined,
        tax_number: taxNumber.trim() || undefined,
        national_id: nationalId.trim() || undefined,
        commercial_registration: commercialReg.trim() || undefined,
        email: email.trim() || undefined,
        phone: phone.trim() || undefined,
        secondary_phone: secondaryPhone.trim() || undefined,
        country: country.trim() || undefined,
        city: city.trim() || undefined,
        address: address.trim() || undefined,
        postal_code: postalCode.trim() || undefined,
        category: category.trim() || undefined,
        industry: industry.trim() || undefined,
        source: source.trim() || undefined,
        status,
        tags: tagsText
          .split(',')
          .map(tag => tag.trim())
          .filter(Boolean),
        preferred_currency_code: preferredCurrency || undefined,
        payment_terms: paymentTerms.trim() || undefined,
        credit_limit: parsedCredit,
        notes: notes.trim() || undefined,
      };

      if (customerId) {
        await customersService.update(customerId, payload);
      } else {
        await customersService.create(payload);
      }
      navigateBackSafe();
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
        title={
          isEdit ? t('customers.editCustomer') : t('customers.createCustomer')
        }
        showBack
        onBackPress={navigateBackSafe}
      />

      {error ? (
        <AppCard variant="secondary" style={styles.section}>
          <AppText variant="caption" color="error" autoAlign>
            {error}
          </AppText>
        </AppCard>
      ) : null}

      {/* 1. Basic Information */}
      <AppCard style={styles.section}>
        <AppText variant="title" color="textPrimary" autoAlign>
          {t('customers.sectionBasic')}
        </AppText>
        <View style={styles.row}>
          {(['individual', 'corporate'] as const).map(typeOpt => (
            <AppButton
              key={typeOpt}
              label={
                typeOpt === 'individual'
                  ? t('customers.individual')
                  : t('customers.corporate')
              }
              size="sm"
              variant={customerType === typeOpt ? 'primary' : 'secondary'}
              onPress={() => setCustomerType(typeOpt)}
              style={styles.flex}
            />
          ))}
        </View>
        <AppInput
          label={`${t('customers.nameLabel')} *`}
          value={name}
          onChangeText={setName}
        />
        <AppInput
          label={t('customers.displayNameLabel')}
          value={displayName}
          onChangeText={setDisplayName}
        />
        <AppInput
          label={t('customers.codeLabel')}
          value={code}
          onChangeText={setCode}
          autoCapitalize="characters"
        />
        <AppInput
          label={t('customers.taxNumberLabel')}
          value={taxNumber}
          onChangeText={setTaxNumber}
        />
        <AppInput
          label={
            customerType === 'corporate'
              ? t('customers.commercialRegLabel')
              : t('customers.nationalIdLabel')
          }
          value={customerType === 'corporate' ? commercialReg : nationalId}
          onChangeText={
            customerType === 'corporate' ? setCommercialReg : setNationalId
          }
        />
      </AppCard>

      {/* 2. Contact Information */}
      <AppCard style={styles.section}>
        <AppText variant="title" color="textPrimary" autoAlign>
          {t('customers.sectionContact')}
        </AppText>
        <AppInput
          label={t('customers.emailLabel')}
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoCapitalize="none"
          autoCorrect={false}
        />
        <AppInput
          label={t('customers.phoneLabel')}
          value={phone}
          onChangeText={setPhone}
          keyboardType="phone-pad"
        />
        <AppInput
          label={t('customers.secondaryPhoneLabel')}
          value={secondaryPhone}
          onChangeText={setSecondaryPhone}
          keyboardType="phone-pad"
        />
      </AppCard>

      {/* 3. Address */}
      <AppCard style={styles.section}>
        <AppText variant="title" color="textPrimary" autoAlign>
          {t('customers.sectionAddress')}
        </AppText>
        <AppInput
          label={t('customers.countryLabel')}
          value={country}
          onChangeText={setCountry}
        />
        <AppInput
          label={t('customers.cityLabel')}
          value={city}
          onChangeText={setCity}
        />
        <AppInput
          label={t('customers.addressLabel')}
          value={address}
          onChangeText={setAddress}
        />
        <AppInput
          label={t('customers.postalCodeLabel')}
          value={postalCode}
          onChangeText={setPostalCode}
        />
      </AppCard>

      {/* 4. Business Information */}
      <AppCard style={styles.section}>
        <AppText variant="title" color="textPrimary" autoAlign>
          {t('customers.sectionBusiness')}
        </AppText>
        <View style={styles.row}>
          {(['lead', 'active', 'inactive'] as const).map(st => (
            <AppButton
              key={st}
              label={
                st === 'lead'
                  ? t('customers.statusLead')
                  : st === 'active'
                  ? t('customers.statusActive')
                  : t('customers.statusInactive')
              }
              size="sm"
              variant={status === st ? 'primary' : 'secondary'}
              onPress={() => setStatus(st)}
              style={styles.flex}
            />
          ))}
        </View>
        <AppInput
          label={t('customers.categoryLabel')}
          value={category}
          onChangeText={setCategory}
        />
        <AppInput
          label={t('customers.industryLabel')}
          value={industry}
          onChangeText={setIndustry}
        />
        <AppInput
          label={t('customers.sourceLabel')}
          value={source}
          onChangeText={setSource}
        />
        <AppInput
          label={t('customers.tagsLabel')}
          value={tagsText}
          onChangeText={setTagsText}
        />
      </AppCard>

      {/* 5. Financial Information */}
      <AppCard style={styles.section}>
        <AppText variant="title" color="textPrimary" autoAlign>
          {t('customers.sectionFinancial')}
        </AppText>
        <View style={styles.chipGrid}>
          {SUPPORTED_CURRENCIES.map(item => (
            <AppButton
              key={item.code}
              label={item.code}
              size="sm"
              variant={
                preferredCurrency === item.code ? 'primary' : 'secondary'
              }
              onPress={() => setPreferredCurrency(item.code)}
            />
          ))}
        </View>
        <AppInput
          label={t('customers.paymentTermsLabel')}
          value={paymentTerms}
          onChangeText={setPaymentTerms}
        />
        <AppInput
          label={t('customers.creditLimitLabel')}
          value={creditLimit}
          onChangeText={setCreditLimit}
          keyboardType="decimal-pad"
        />
      </AppCard>

      {/* 6. Notes */}
      <AppCard style={styles.section}>
        <AppText variant="title" color="textPrimary" autoAlign>
          {t('customers.sectionNotes')}
        </AppText>
        <AppInput
          label={t('customers.notesLabel')}
          value={notes}
          onChangeText={setNotes}
          multiline
          numberOfLines={3}
        />
      </AppCard>

      <AppButton
        label={t('common.save')}
        onPress={handleSave}
        loading={isSaving}
        disabled={isSaving}
        fullWidth
        size="lg"
        style={styles.saveBtn}
      />
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  section: {
    marginBottom: theme.spacing.md,
    gap: theme.spacing.sm,
  },
  row: {
    flexDirection: 'row',
    gap: theme.spacing.sm,
  },
  flex: {
    flex: 1,
  },
  chipGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.xs,
  },
  saveBtn: {
    marginTop: theme.spacing.sm,
    marginBottom: theme.spacing.xxxl,
  },
});

export default CustomerFormScreen;
