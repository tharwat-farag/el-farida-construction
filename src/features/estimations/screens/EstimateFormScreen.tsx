import React, { useEffect, useState } from 'react';
import { Alert, Pressable, StyleSheet, View } from 'react-native';
import { useNavigation, useRoute } from '@react-navigation/native';
import type { RouteProp } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import {
  AppButton,
  AppCard,
  AppHeader,
  AppInput,
  AppText,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import {
  estimatesService,
  projectsService,
  type FinishLevelDto,
  type ProfitMethodDto,
  type ProjectDto,
} from '../../../services/api';
import { useAppStore } from '../../../store';
import { theme } from '../../../theme';

const FINISH_LEVELS: FinishLevelDto[] = [
  'economy',
  'standard',
  'premium',
  'luxury',
  'custom',
];

const EstimateFormScreen = () => {
  const navigation =
    useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const route = useRoute<RouteProp<MainStackParamList, 'EstimateForm'>>();
  const { t } = useTranslation();
  const defaultCurrency = useAppStore(state => state.currency);

  const [projects, setProjects] = useState<ProjectDto[]>([]);
  const [selectedProjectId, setSelectedProjectId] = useState(
    route.params?.projectId ?? '',
  );
  const [title, setTitle] = useState('');
  const [finishLevel, setFinishLevel] = useState<FinishLevelDto>('standard');
  const [overheadPct, setOverheadPct] = useState('10');
  const [contingencyPct, setContingencyPct] = useState('5');
  const [profitMethod, setProfitMethod] = useState<ProfitMethodDto>('markup');
  const [profitPct, setProfitPct] = useState('15');
  const [taxApplicable, setTaxApplicable] = useState(false);
  const [taxPct, setTaxPct] = useState('0');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    projectsService
      .list({ page: 1, page_size: 50 })
      .then(res => {
        setProjects(res.items);
        if (!selectedProjectId && res.items.length > 0) {
          setSelectedProjectId(res.items[0].id);
        }
      })
      .catch(() => {});
  }, [selectedProjectId]);

  const handleSave = async () => {
    if (!title.trim() || !selectedProjectId) {
      Alert.alert('Validation', t('estimation.validationRequired'));
      return;
    }
    setSaving(true);
    try {
      const created = await estimatesService.create({
        project_id: selectedProjectId,
        title: title.trim(),
        estimate_type: 'detailed_boq',
        finish_level: finishLevel,
        currency_code: defaultCurrency,
        overhead_percent: overheadPct || '0',
        contingency_percent: contingencyPct || '0',
        profit_method: profitMethod,
        profit_percent: profitPct || '0',
        tax_applicable: taxApplicable,
        tax_percent: taxApplicable ? taxPct || '0' : '0',
        template_id: route.params?.templateId ?? null,
      });
      navigation.replace('EstimateDetails', { estimateId: created.id });
    } catch (err) {
      Alert.alert('Error', err instanceof Error ? err.message : 'Save failed.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScreenContainer scrollable>
      <AppHeader title={t('estimation.createTitle')} />

      <AppCard style={styles.card}>
        <AppInput
          label={t('estimation.estimateTitle')}
          value={title}
          onChangeText={setTitle}
          placeholder="e.g. Villa A Structural BOQ"
        />

        <AppText variant="label" color="textSecondary">
          {t('estimation.selectProject')}
        </AppText>
        <View style={styles.chipRow}>
          {projects.map(p => {
            const active = selectedProjectId === p.id;
            return (
              <Pressable
                key={p.id}
                onPress={() => setSelectedProjectId(p.id)}
                style={[styles.chip, active && styles.chipActive]}
              >
                <AppText
                  variant="caption"
                  color={active ? 'background' : 'textPrimary'}
                >
                  {p.name}
                </AppText>
              </Pressable>
            );
          })}
        </View>

        <AppText variant="label" color="textSecondary">
          {t('estimation.finishLevel')}
        </AppText>
        <View style={styles.chipRow}>
          {FINISH_LEVELS.map(lvl => {
            const active = finishLevel === lvl;
            return (
              <Pressable
                key={lvl}
                onPress={() => setFinishLevel(lvl)}
                style={[styles.chip, active && styles.chipActive]}
              >
                <AppText
                  variant="caption"
                  color={active ? 'background' : 'textPrimary'}
                >
                  {lvl}
                </AppText>
              </Pressable>
            );
          })}
        </View>

        <View style={styles.twoCol}>
          <View style={styles.col}>
            <AppInput
              label={t('estimation.overheadPct')}
              value={overheadPct}
              onChangeText={setOverheadPct}
              keyboardType="decimal-pad"
            />
          </View>
          <View style={styles.col}>
            <AppInput
              label={t('estimation.contingencyPct')}
              value={contingencyPct}
              onChangeText={setContingencyPct}
              keyboardType="decimal-pad"
            />
          </View>
        </View>

        <AppText variant="label" color="textSecondary">
          {t('estimation.profitMethod')}
        </AppText>
        <View style={styles.chipRow}>
          {(['markup', 'margin'] as ProfitMethodDto[]).map(m => {
            const active = profitMethod === m;
            return (
              <Pressable
                key={m}
                onPress={() => setProfitMethod(m)}
                style={[styles.chip, active && styles.chipActive]}
              >
                <AppText
                  variant="caption"
                  color={active ? 'background' : 'textPrimary'}
                >
                  {m === 'markup' ? t('estimation.markup') : t('estimation.margin')}
                </AppText>
              </Pressable>
            );
          })}
        </View>

        <AppInput
          label={t('estimation.profitPct')}
          value={profitPct}
          onChangeText={setProfitPct}
          keyboardType="decimal-pad"
        />

        <Pressable
          onPress={() => setTaxApplicable(prev => !prev)}
          style={[styles.chip, taxApplicable && styles.chipActive]}
        >
          <AppText
            variant="caption"
            color={taxApplicable ? 'background' : 'textPrimary'}
          >
            {t('estimation.taxApplicable')}: {taxApplicable ? 'ON' : 'OFF'}
          </AppText>
        </Pressable>

        {taxApplicable ? (
          <AppInput
            label={t('estimation.taxPct')}
            value={taxPct}
            onChangeText={setTaxPct}
            keyboardType="decimal-pad"
          />
        ) : null}

        <AppButton
          label={t('estimation.saveDraft')}
          loading={saving}
          fullWidth
          onPress={() => handleSave()}
        />
      </AppCard>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  card: {
    gap: theme.spacing.sm,
  },
  chipRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.xs,
  },
  chip: {
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.xs,
    borderRadius: theme.radius.full,
    backgroundColor: theme.colors.secondarySurface,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  chipActive: {
    backgroundColor: theme.colors.primary,
    borderColor: theme.colors.primary,
  },
  twoCol: {
    flexDirection: 'row',
    gap: theme.spacing.sm,
  },
  col: {
    flex: 1,
  },
});

export default EstimateFormScreen;
