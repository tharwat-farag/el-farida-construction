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
  type MaterialDto,
  type MaterialRequestPriorityDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const PRIORITIES: MaterialRequestPriorityDto[] = ['low', 'medium', 'high', 'urgent'];

const MaterialRequestFormScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'MaterialRequestForm'>) => {
  const { projectId } = route.params;
  const { t, language } = useTranslation();

  const [materials, setMaterials] = useState<MaterialDto[]>([]);
  const [selectedMaterialId, setSelectedMaterialId] = useState<string>('');
  const [quantity, setQuantity] = useState('1');
  const [priority, setPriority] = useState<MaterialRequestPriorityDto>('medium');
  const [justification, setJustification] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMaterials = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await materialsService.listMaterials({ page: 1, page_size: 50 });
      setMaterials(res.items);
      if (res.items.length > 0) {
        setSelectedMaterialId(res.items[0].id);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsLoading(false);
    }
  }, [t]);

  useEffect(() => {
    loadMaterials();
  }, [loadMaterials]);

  const handleSave = async () => {
    if (!selectedMaterialId || !quantity.trim() || Number(quantity) <= 0) {
      setError(t('auth.validationRequired'));
      return;
    }
    setIsSaving(true);
    setError(null);
    try {
      const created = await procurementService.createMaterialRequest({
        project_id: projectId,
        priority,
        justification: justification.trim() || undefined,
        lines: [
          {
            material_id: selectedMaterialId,
            requested_qty: quantity.trim(),
          },
        ],
      });
      navigation.replace('MaterialRequestDetails', { mrId: created.id });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t('common.error'));
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <ScreenContainer scrollable contentContainerStyle={styles.container}>
      <AppHeader
        title={t('procurement.createRequestTitle')}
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
      ) : (
        <AppCard style={styles.section}>
          <AppText variant="label" color="textPrimary" autoAlign>
            {t('procurement.selectMaterial')}
          </AppText>
          <View style={styles.chipRow}>
            {materials.map(m => (
              <AppButton
                key={m.id}
                size="sm"
                variant={selectedMaterialId === m.id ? 'primary' : 'outline'}
                label={
                  language === 'ar' && m.name_ar
                    ? `${m.code} — ${m.name_ar}`
                    : `${m.code} — ${m.name_en}`
                }
                onPress={() => setSelectedMaterialId(m.id)}
              />
            ))}
          </View>

          <AppInput
            label={t('procurement.quantityLabel')}
            value={quantity}
            onChangeText={setQuantity}
            keyboardType="decimal-pad"
            placeholder="10"
          />

          <AppText variant="label" color="textPrimary" autoAlign>
            {t('procurement.priorityLabel')}
          </AppText>
          <View style={styles.chipRow}>
            {PRIORITIES.map(p => (
              <AppButton
                key={p}
                size="sm"
                variant={priority === p ? 'primary' : 'outline'}
                label={p}
                onPress={() => setPriority(p)}
              />
            ))}
          </View>

          <AppInput
            label={t('procurement.justificationLabel')}
            value={justification}
            onChangeText={setJustification}
            placeholder={t('procurement.justificationLabel')}
          />

          <AppButton
            label={t('procurement.saveDraft')}
            loading={isSaving}
            fullWidth
            onPress={handleSave}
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
});

export default MaterialRequestFormScreen;
