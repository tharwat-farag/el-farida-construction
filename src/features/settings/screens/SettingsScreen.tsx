import React from 'react';
import { StyleSheet, View } from 'react-native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';
import { useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppText,
  ScreenContainer,
} from '../../../components';
import { SUPPORTED_CURRENCIES, SUPPORTED_LANGUAGES } from '../../../constants';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const SettingsScreen = () => {
  const navigation =
    useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t, language, setLanguage, isRTLRestartRequired } = useTranslation();
  const currency = useAppStore(state => state.currency);
  const setCurrency = useAppStore(state => state.setCurrency);
  const logout = useAppStore(state => state.logout);
  const memberships = useAppStore(state => state.memberships);
  const activeCompanyId = useAppStore(state => state.activeCompanyId);
  const hasPermission = useAppStore(state => state.hasPermission);

  const activeMembership = memberships.find(
    m => m.company_id === activeCompanyId,
  );
  const canViewMembers = hasPermission('members.read');

  return (
    <ScreenContainer scrollable>
      <AppHeader
        title={t('settings.title')}
        subtitle={t('settings.subtitle')}
        showBack={false}
      />

      {/* Workspace & Account */}
      <AppCard style={styles.sectionCard}>
        <View style={styles.sectionHeader}>
          <Ionicons
            name="business-outline"
            size={20}
            color={theme.colors.primary}
          />
          <AppText variant="title" color="textPrimary">
            {t('settings.workspaceSection')}
          </AppText>
        </View>

        {activeMembership ? (
          <AppText variant="label" color="textSecondary" autoAlign>
            {language === 'ar' && activeMembership.company_name_ar
              ? activeMembership.company_name_ar
              : activeMembership.company_name_en}
          </AppText>
        ) : null}

        <View style={styles.workspaceActions}>
          <AppButton
            label={t('company.profileTitle')}
            variant="secondary"
            size="sm"
            fullWidth
            onPress={() => navigation.navigate('CompanyProfile')}
          />
          {canViewMembers ? (
            <AppButton
              label={t('company.membersTitle')}
              variant="secondary"
              size="sm"
              fullWidth
              onPress={() => navigation.navigate('CompanyMembers')}
            />
          ) : null}
          {hasPermission('estimates.read') ? (
            <AppButton
              label={t('estimation.openEstimates')}
              variant="secondary"
              size="sm"
              fullWidth
              onPress={() => navigation.navigate('Estimates')}
            />
          ) : null}
          {hasPermission('materials.read') ? (
            <AppButton
              label={t('inventory.openMaterials')}
              variant="secondary"
              size="sm"
              fullWidth
              onPress={() => navigation.navigate('Materials')}
            />
          ) : null}
          {hasPermission('inventory.read') ? (
            <AppButton
              label={t('inventory.openInventory')}
              variant="secondary"
              size="sm"
              fullWidth
              onPress={() => navigation.navigate('InventoryOverview')}
            />
          ) : null}
          {hasPermission('quotations.read') ? (
            <AppButton
              label={t('quotations.openQuotations')}
              variant="secondary"
              size="sm"
              fullWidth
              onPress={() => navigation.navigate('Quotations')}
            />
          ) : null}
          {hasPermission('sites.read') ? (
            <AppButton
              label={t('execution.openExecution')}
              variant="secondary"
              size="sm"
              fullWidth
              onPress={() => navigation.navigate('Sites')}
            />
          ) : null}
          {hasPermission('units.read') ? (
            <AppButton
              label={t('realEstate.openRealEstate')}
              variant="secondary"
              size="sm"
              fullWidth
              onPress={() => navigation.navigate('Units')}
            />
          ) : null}
          <AppButton
            label={t('company.switchBtn')}
            variant="secondary"
            size="sm"
            fullWidth
            onPress={() => navigation.navigate('CompanySelection')}
          />
          <AppButton
            label={t('company.accountTitle')}
            variant="secondary"
            size="sm"
            fullWidth
            onPress={() => navigation.navigate('AccountProfile')}
          />
          <AppButton
            label={t('diagnostics.title')}
            variant="secondary"
            size="sm"
            fullWidth
            onPress={() => navigation.navigate('Diagnostics')}
          />
        </View>
      </AppCard>

      {/* Language & Direction */}
      <AppCard style={styles.sectionCard}>
        <View style={styles.sectionHeader}>
          <Ionicons
            name="language-outline"
            size={20}
            color={theme.colors.primary}
          />
          <AppText variant="title" color="textPrimary">
            {t('settings.languageSection')}
          </AppText>
        </View>
        <AppText variant="caption" color="textMuted" autoAlign>
          {t('settings.languageHint')}
        </AppText>

        <View style={styles.optionRow}>
          {SUPPORTED_LANGUAGES.map(option => {
            const selected = language === option.code;
            return (
              <AppButton
                key={option.code}
                label={option.nativeLabel}
                onPress={() => setLanguage(option.code)}
                variant={selected ? 'primary' : 'secondary'}
                size="sm"
                style={styles.flexOption}
              />
            );
          })}
        </View>

        {isRTLRestartRequired ? (
          <View style={styles.restartBanner}>
            <Ionicons
              name="alert-circle-outline"
              size={18}
              color={theme.colors.warning}
            />
            <AppText
              variant="caption"
              color="warning"
              autoAlign
              style={styles.restartText}
            >
              {t('settings.rtlRestartNotice')}
            </AppText>
          </View>
        ) : null}
      </AppCard>

      {/* Currency */}
      <AppCard style={styles.sectionCard}>
        <View style={styles.sectionHeader}>
          <Ionicons
            name="cash-outline"
            size={20}
            color={theme.colors.primary}
          />
          <AppText variant="title" color="textPrimary">
            {t('settings.currencySection')}
          </AppText>
        </View>
        <AppText variant="caption" color="textMuted" autoAlign>
          {t('settings.currencyHint')}
        </AppText>

        <View style={styles.chipGrid}>
          {SUPPORTED_CURRENCIES.map(item => {
            const selected = currency === item.code;
            return (
              <AppButton
                key={item.code}
                label={item.code}
                onPress={() => setCurrency(item.code)}
                variant={selected ? 'primary' : 'secondary'}
                size="sm"
              />
            );
          })}
        </View>
      </AppCard>

      {/* Session Sign Out */}
      <AppCard style={styles.sectionCard}>
        <View style={styles.sectionHeader}>
          <Ionicons
            name="log-out-outline"
            size={20}
            color={theme.colors.error}
          />
          <AppText variant="title" color="textPrimary">
            {t('settings.sessionSection')}
          </AppText>
        </View>
        <AppText variant="caption" color="textMuted" autoAlign>
          {t('settings.sessionHint')}
        </AppText>

        <AppButton
          label={t('auth.signOut')}
          onPress={logout}
          variant="outline"
          size="md"
          icon="log-out-outline"
          fullWidth
          style={styles.signOutButton}
        />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  sectionCard: {
    marginBottom: theme.spacing.lg,
    gap: theme.spacing.sm,
  },
  sectionHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
  },
  workspaceActions: {
    gap: theme.spacing.xs,
    marginTop: theme.spacing.xs,
  },
  optionRow: {
    flexDirection: 'row',
    gap: theme.spacing.sm,
    marginTop: theme.spacing.xs,
  },
  flexOption: {
    flex: 1,
  },
  chipGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
    marginTop: theme.spacing.xs,
  },
  restartBanner: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: theme.spacing.sm,
    backgroundColor: theme.colors.warningSurface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.sm,
    marginTop: theme.spacing.xs,
  },
  restartText: {
    flex: 1,
  },
  signOutButton: {
    marginTop: theme.spacing.xs,
  },
});

export default SettingsScreen;
