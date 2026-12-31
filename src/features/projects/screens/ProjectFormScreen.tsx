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
  projectsService,
  type CustomerDto,
  type ProjectActivityDto,
  type ProjectPriorityDto,
} from '../../../services/api';
import { theme } from '../../../theme';

const toOptionalNumber = (value: string): number | undefined => {
  const trimmed = value.trim();
  if (!trimmed) {
    return undefined;
  }
  const num = Number(trimmed);
  return Number.isNaN(num) ? undefined : num;
};

const ProjectFormScreen = ({
  navigation,
  route,
}: MainStackScreenProps<'ProjectForm'>) => {
  const projectId = route.params?.projectId;
  const presetCustomerId = route.params?.customerId;
  const isEdit = Boolean(projectId);
  const { t } = useTranslation();

  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [customers, setCustomers] = useState<CustomerDto[]>([]);

  // Common fields
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [activity, setActivity] = useState<ProjectActivityDto>('contracting');
  const [category, setCategory] = useState('');
  const [description, setDescription] = useState('');
  const [customerId, setCustomerId] = useState<string | undefined>(
    presetCustomerId,
  );
  const [location, setLocation] = useState('');
  const [city, setCity] = useState('');
  const [country, setCountry] = useState('Egypt');
  const [startDate, setStartDate] = useState('');
  const [expectedEnd, setExpectedEnd] = useState('');
  const [priority, setPriority] = useState<ProjectPriorityDto>('medium');
  const [currency, setCurrency] = useState('EGP');
  const [budget, setBudget] = useState('0');
  const [notes, setNotes] = useState('');

  // Contracting fields
  const [constructionType, setConstructionType] = useState('');
  const [buildingType, setBuildingType] = useState('');
  const [floorsCount, setFloorsCount] = useState('');
  const [buildingsCount, setBuildingsCount] = useState('');
  const [builtUpArea, setBuiltUpArea] = useState('');
  const [landArea, setLandArea] = useState('');
  const [contractType, setContractType] = useState('');
  const [contractRef, setContractRef] = useState('');
  const [contractValue, setContractValue] = useState('');

  // Real Estate Development fields
  const [devType, setDevType] = useState('');
  const [totalDevArea, setTotalDevArea] = useState('');
  const [totalUnits, setTotalUnits] = useState('');
  const [residentialUnits, setResidentialUnits] = useState('');
  const [commercialUnits, setCommercialUnits] = useState('');
  const [adminUnits, setAdminUnits] = useState('');
  const [devModel, setDevModel] = useState('');
  const [ownershipModel, setOwnershipModel] = useState('');
  const [launchDate, setLaunchDate] = useState('');

  const navigateBackSafe = () => {
    if (navigation.canGoBack()) {
      navigation.goBack();
    } else {
      navigation.navigate('Tabs', { screen: 'Projects' });
    }
  };

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      try {
        const custRes = await customersService.list({ page: 1, page_size: 50 });
        if (mounted) {
          setCustomers(custRes.items);
        }
        if (projectId) {
          const p = await projectsService.getById(projectId);
          if (!mounted) {
            return;
          }
          setCode(p.code);
          setName(p.name);
          setActivity(p.activity);
          setCategory(p.category ?? '');
          setDescription(p.description ?? '');
          setCustomerId(p.customer_id ?? undefined);
          setLocation(p.location ?? '');
          setCity(p.city ?? '');
          setCountry(p.country ?? 'Egypt');
          setStartDate(p.start_date ?? '');
          setExpectedEnd(p.expected_completion_date ?? '');
          setPriority(p.priority);
          setCurrency(p.currency_code);
          setBudget(String(p.budget_amount ?? '0'));
          setNotes(p.notes ?? '');

          if (p.contracting_details) {
            const cd = p.contracting_details;
            setConstructionType(cd.construction_type ?? '');
            setBuildingType(cd.building_type ?? '');
            setFloorsCount(
              cd.floors_count !== null && cd.floors_count !== undefined
                ? String(cd.floors_count)
                : '',
            );
            setBuildingsCount(
              cd.buildings_count !== null && cd.buildings_count !== undefined
                ? String(cd.buildings_count)
                : '',
            );
            setBuiltUpArea(
              cd.built_up_area_sqm !== null &&
                cd.built_up_area_sqm !== undefined
                ? String(cd.built_up_area_sqm)
                : '',
            );
            setLandArea(
              cd.land_area_sqm !== null && cd.land_area_sqm !== undefined
                ? String(cd.land_area_sqm)
                : '',
            );
            setContractType(cd.contract_type ?? '');
            setContractRef(cd.contract_reference ?? '');
            setContractValue(
              cd.contract_value !== null && cd.contract_value !== undefined
                ? String(cd.contract_value)
                : '',
            );
          }

          if (p.development_details) {
            const dd = p.development_details;
            setDevType(dd.development_type ?? '');
            setLandArea(
              dd.land_area_sqm !== null && dd.land_area_sqm !== undefined
                ? String(dd.land_area_sqm)
                : '',
            );
            setTotalDevArea(
              dd.total_development_area_sqm !== null &&
                dd.total_development_area_sqm !== undefined
                ? String(dd.total_development_area_sqm)
                : '',
            );
            setBuildingsCount(
              dd.buildings_count !== null && dd.buildings_count !== undefined
                ? String(dd.buildings_count)
                : '',
            );
            setTotalUnits(
              dd.total_units_count !== null && dd.total_units_count !== undefined
                ? String(dd.total_units_count)
                : '',
            );
            setResidentialUnits(
              dd.residential_units_count !== null &&
                dd.residential_units_count !== undefined
                ? String(dd.residential_units_count)
                : '',
            );
            setCommercialUnits(
              dd.commercial_units_count !== null &&
                dd.commercial_units_count !== undefined
                ? String(dd.commercial_units_count)
                : '',
            );
            setAdminUnits(
              dd.administrative_units_count !== null &&
                dd.administrative_units_count !== undefined
                ? String(dd.administrative_units_count)
                : '',
            );
            setDevModel(dd.development_model ?? '');
            setOwnershipModel(dd.ownership_model ?? '');
            setLaunchDate(dd.planned_launch_date ?? '');
          }
        }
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
  }, [projectId, t]);

  const handleSave = async () => {
    if (isSaving) {
      return;
    }
    if (name.trim().length < 2) {
      setError(t('projects.nameRequired'));
      return;
    }
    const parsedBudget = Number(budget.trim() || '0');
    if (Number.isNaN(parsedBudget) || parsedBudget < 0) {
      setError(t('projects.invalidBudget'));
      return;
    }
    if (
      startDate.trim() &&
      expectedEnd.trim() &&
      expectedEnd.trim() < startDate.trim()
    ) {
      setError(t('projects.invalidDates'));
      return;
    }

    setError(null);
    setIsSaving(true);
    try {
      const common = {
        name: name.trim(),
        category: category.trim() || undefined,
        description: description.trim() || undefined,
        customer_id: customerId ?? null,
        location: location.trim() || undefined,
        city: city.trim() || undefined,
        country: country.trim() || undefined,
        start_date: startDate.trim() || undefined,
        expected_completion_date: expectedEnd.trim() || undefined,
        priority,
        currency_code: currency,
        budget_amount: parsedBudget,
        notes: notes.trim() || undefined,
      };

      const activityPayload =
        activity === 'contracting'
          ? {
              contracting_details: {
                construction_type: constructionType.trim() || undefined,
                building_type: buildingType.trim() || undefined,
                floors_count: toOptionalNumber(floorsCount),
                buildings_count: toOptionalNumber(buildingsCount),
                built_up_area_sqm: toOptionalNumber(builtUpArea),
                land_area_sqm: toOptionalNumber(landArea),
                contract_type: contractType.trim() || undefined,
                contract_reference: contractRef.trim() || undefined,
                contract_value: toOptionalNumber(contractValue),
              },
            }
          : {
              development_details: {
                development_type: devType.trim() || undefined,
                land_area_sqm: toOptionalNumber(landArea),
                total_development_area_sqm: toOptionalNumber(totalDevArea),
                buildings_count: toOptionalNumber(buildingsCount),
                total_units_count: toOptionalNumber(totalUnits),
                residential_units_count: toOptionalNumber(residentialUnits),
                commercial_units_count: toOptionalNumber(commercialUnits),
                administrative_units_count: toOptionalNumber(adminUnits),
                development_model: devModel.trim() || undefined,
                ownership_model: ownershipModel.trim() || undefined,
                planned_launch_date: launchDate.trim() || undefined,
              },
            };

      if (projectId) {
        await projectsService.update(projectId, {
          ...common,
          ...activityPayload,
        });
      } else {
        await projectsService.create({
          code: code.trim() || undefined,
          activity,
          ...common,
          ...activityPayload,
        });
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
        title={isEdit ? t('projects.editProject') : t('projects.createProject')}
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

      <AppCard style={styles.section}>
        <AppText variant="title" color="textPrimary" autoAlign>
          {t('projects.sectionInfo')}
        </AppText>

        {!isEdit ? (
          <View style={styles.row}>
            {(['contracting', 'development'] as const).map(act => (
              <AppButton
                key={act}
                label={
                  act === 'contracting'
                    ? t('projects.contracting')
                    : t('projects.development')
                }
                size="sm"
                variant={activity === act ? 'primary' : 'secondary'}
                onPress={() => setActivity(act)}
                style={styles.flex}
              />
            ))}
          </View>
        ) : null}

        <AppInput
          label={`${t('projects.nameLabel')} *`}
          value={name}
          onChangeText={setName}
        />
        {!isEdit ? (
          <AppInput
            label={t('projects.codeLabel')}
            value={code}
            onChangeText={setCode}
            autoCapitalize="characters"
          />
        ) : null}
        <AppInput
          label={t('projects.categoryLabel')}
          value={category}
          onChangeText={setCategory}
        />
        <AppInput
          label={t('projects.descriptionLabel')}
          value={description}
          onChangeText={setDescription}
          multiline
        />
        <AppInput
          label={t('projects.locationLabel')}
          value={location}
          onChangeText={setLocation}
        />
        <AppInput
          label={t('projects.cityLabel')}
          value={city}
          onChangeText={setCity}
        />
        <AppInput
          label={t('projects.startDateLabel')}
          value={startDate}
          onChangeText={setStartDate}
          placeholder="2026-01-01"
        />
        <AppInput
          label={t('projects.expectedEndLabel')}
          value={expectedEnd}
          onChangeText={setExpectedEnd}
          placeholder="2026-12-31"
        />
        <AppInput
          label={t('projects.budgetLabel')}
          value={budget}
          onChangeText={setBudget}
          keyboardType="decimal-pad"
        />
        <View style={styles.chipRow}>
          {SUPPORTED_CURRENCIES.map(item => (
            <AppButton
              key={item.code}
              label={item.code}
              size="sm"
              variant={currency === item.code ? 'primary' : 'secondary'}
              onPress={() => setCurrency(item.code)}
            />
          ))}
        </View>
        <View style={styles.chipRow}>
          {(['low', 'medium', 'high', 'critical'] as const).map(pr => (
            <AppButton
              key={pr}
              label={
                pr === 'low'
                  ? t('projects.priorityLow')
                  : pr === 'medium'
                  ? t('projects.priorityMedium')
                  : pr === 'high'
                  ? t('projects.priorityHigh')
                  : t('projects.priorityCritical')
              }
              size="sm"
              variant={priority === pr ? 'primary' : 'secondary'}
              onPress={() => setPriority(pr)}
            />
          ))}
        </View>
      </AppCard>

      {customers.length > 0 ? (
        <AppCard style={styles.section}>
          <AppText variant="title" color="textPrimary" autoAlign>
            {t('projects.selectCustomerLabel')}
          </AppText>
          <View style={styles.chipRow}>
            <AppButton
              label={t('projects.noCustomerOption')}
              size="sm"
              variant={!customerId ? 'primary' : 'secondary'}
              onPress={() => setCustomerId(undefined)}
            />
            {customers.map(c => (
              <AppButton
                key={c.id}
                label={c.display_name || c.name}
                size="sm"
                variant={customerId === c.id ? 'primary' : 'secondary'}
                onPress={() => setCustomerId(c.id)}
              />
            ))}
          </View>
        </AppCard>
      ) : null}

      {activity === 'contracting' ? (
        <AppCard style={styles.section}>
          <AppText variant="title" color="textPrimary" autoAlign>
            {t('projects.sectionContracting')}
          </AppText>
          <AppInput
            label={t('projects.constructionTypeLabel')}
            value={constructionType}
            onChangeText={setConstructionType}
          />
          <AppInput
            label={t('projects.buildingTypeLabel')}
            value={buildingType}
            onChangeText={setBuildingType}
          />
          <AppInput
            label={t('projects.floorsCountLabel')}
            value={floorsCount}
            onChangeText={setFloorsCount}
            keyboardType="number-pad"
          />
          <AppInput
            label={t('projects.buildingsCountLabel')}
            value={buildingsCount}
            onChangeText={setBuildingsCount}
            keyboardType="number-pad"
          />
          <AppInput
            label={t('projects.builtUpAreaLabel')}
            value={builtUpArea}
            onChangeText={setBuiltUpArea}
            keyboardType="decimal-pad"
          />
          <AppInput
            label={t('projects.landAreaLabel')}
            value={landArea}
            onChangeText={setLandArea}
            keyboardType="decimal-pad"
          />
          <AppInput
            label={t('projects.contractTypeLabel')}
            value={contractType}
            onChangeText={setContractType}
          />
          <AppInput
            label={t('projects.contractRefLabel')}
            value={contractRef}
            onChangeText={setContractRef}
          />
          <AppInput
            label={t('projects.contractValueLabel')}
            value={contractValue}
            onChangeText={setContractValue}
            keyboardType="decimal-pad"
          />
        </AppCard>
      ) : (
        <AppCard style={styles.section}>
          <AppText variant="title" color="textPrimary" autoAlign>
            {t('projects.sectionDevelopment')}
          </AppText>
          <AppInput
            label={t('projects.devTypeLabel')}
            value={devType}
            onChangeText={setDevType}
          />
          <AppInput
            label={t('projects.landAreaLabel')}
            value={landArea}
            onChangeText={setLandArea}
            keyboardType="decimal-pad"
          />
          <AppInput
            label={t('projects.totalDevAreaLabel')}
            value={totalDevArea}
            onChangeText={setTotalDevArea}
            keyboardType="decimal-pad"
          />
          <AppInput
            label={t('projects.buildingsCountLabel')}
            value={buildingsCount}
            onChangeText={setBuildingsCount}
            keyboardType="number-pad"
          />
          <AppInput
            label={t('projects.totalUnitsLabel')}
            value={totalUnits}
            onChangeText={setTotalUnits}
            keyboardType="number-pad"
          />
          <AppInput
            label={t('projects.residentialUnitsLabel')}
            value={residentialUnits}
            onChangeText={setResidentialUnits}
            keyboardType="number-pad"
          />
          <AppInput
            label={t('projects.commercialUnitsLabel')}
            value={commercialUnits}
            onChangeText={setCommercialUnits}
            keyboardType="number-pad"
          />
          <AppInput
            label={t('projects.adminUnitsLabel')}
            value={adminUnits}
            onChangeText={setAdminUnits}
            keyboardType="number-pad"
          />
          <AppInput
            label={t('projects.devModelLabel')}
            value={devModel}
            onChangeText={setDevModel}
          />
          <AppInput
            label={t('projects.ownershipModelLabel')}
            value={ownershipModel}
            onChangeText={setOwnershipModel}
          />
          <AppInput
            label={t('projects.launchDateLabel')}
            value={launchDate}
            onChangeText={setLaunchDate}
            placeholder="2026-06-01"
          />
        </AppCard>
      )}

      <AppCard style={styles.section}>
        <AppInput
          label={t('projects.notesLabel')}
          value={notes}
          onChangeText={setNotes}
          multiline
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
  chipRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.xs,
  },
  saveBtn: {
    marginTop: theme.spacing.sm,
    marginBottom: theme.spacing.xxxl,
  },
});

export default ProjectFormScreen;
