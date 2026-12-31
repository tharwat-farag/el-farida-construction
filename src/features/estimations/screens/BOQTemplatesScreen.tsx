import React, { useCallback, useState } from 'react';
import { FlatList, Pressable, StyleSheet, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import type { NativeStackNavigationProp } from '@react-navigation/native-stack';

import {
  AppCard,
  AppHeader,
  AppText,
  EmptyState,
  LoadingIndicator,
  ScreenContainer,
} from '../../../components';
import { useTranslation } from '../../../hooks';
import type { MainStackParamList } from '../../../navigation/types';
import { estimatesService, type BOQTemplateDto } from '../../../services/api';
import { theme } from '../../../theme';

const BOQTemplatesScreen = () => {
  const navigation =
    useNavigation<NativeStackNavigationProp<MainStackParamList>>();
  const { t } = useTranslation();
  const [templates, setTemplates] = useState<BOQTemplateDto[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const data = await estimatesService.listTemplates();
      setTemplates(data);
    } catch {
      setTemplates([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load]),
  );

  return (
    <ScreenContainer scrollable={false}>
      <AppHeader title={t('estimation.templates')} />
      {loading ? (
        <LoadingIndicator />
      ) : (
        <FlatList
          data={templates}
          keyExtractor={item => item.id}
          contentContainerStyle={styles.list}
          ListEmptyComponent={
            <EmptyState
              title={t('estimation.templates')}
              message={t('estimation.noTemplates')}
            />
          }
          renderItem={({ item }) => (
            <Pressable
              onPress={() =>
                navigation.navigate('EstimateForm', { templateId: item.id })
              }
            >
              <AppCard style={styles.card}>
                <View style={styles.top}>
                  <AppText variant="caption" color="primary">
                    {item.code}
                  </AppText>
                  <AppText variant="caption" color="textMuted">
                    {item.sections.length} {t('estimation.sections')}
                  </AppText>
                </View>
                <AppText variant="title" color="textPrimary">
                  {item.name}
                </AppText>
                {item.description ? (
                  <AppText variant="caption" color="textSecondary">
                    {item.description}
                  </AppText>
                ) : null}
              </AppCard>
            </Pressable>
          )}
        />
      )}
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  list: {
    gap: theme.spacing.sm,
    paddingBottom: theme.spacing.xl,
  },
  card: {
    gap: theme.spacing.xs,
  },
  top: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
});

export default BOQTemplatesScreen;
