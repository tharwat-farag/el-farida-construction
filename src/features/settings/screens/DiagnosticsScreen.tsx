import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Alert,
  FlatList,
  Modal,
  RefreshControl,
  ScrollView,
  Share,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';

import { AppHeader, EmptyState, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import { apiClient } from '../../../services/api';
import {
  diagnosticsService,
  type DiagnosticSeverity,
  type LocalDiagnosticEvent,
} from '../../../services/diagnostics/diagnosticsService';
import { theme } from '../../../theme';

const SEVERITIES: (DiagnosticSeverity | 'ALL')[] = ['ALL', 'CRITICAL', 'ERROR', 'WARNING', 'INFO'];

const DiagnosticsScreen = () => {
  const { t } = useTranslation();
  const [events, setEvents] = useState<LocalDiagnosticEvent[]>([]);
  const [lastSync, setLastSync] = useState<string | null>(null);
  const [severity, setSeverity] = useState<DiagnosticSeverity | 'ALL'>('ALL');
  const [query, setQuery] = useState('');
  const [selected, setSelected] = useState<LocalDiagnosticEvent | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    setRefreshing(true);
    try {
      const [rows, syncAt] = await Promise.all([
        diagnosticsService.listLocal(),
        diagnosticsService.getLastSync(),
      ]);
      setEvents(rows);
      setLastSync(syncAt);
    } finally {
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return events.filter(e => {
      if (severity !== 'ALL' && e.severity !== severity) {
        return false;
      }
      if (!q) {
        return true;
      }
      return (
        e.error_id.toLowerCase().includes(q) ||
        (e.request_id ?? '').toLowerCase().includes(q) ||
        e.message.toLowerCase().includes(q) ||
        (e.module ?? '').toLowerCase().includes(q)
      );
    });
  }, [events, severity, query]);

  const counts = useMemo(
    () => ({
      total: events.length,
      critical: events.filter(e => e.severity === 'CRITICAL').length,
      errors: events.filter(e => e.severity === 'ERROR').length,
      warnings: events.filter(e => e.severity === 'WARNING').length,
    }),
    [events],
  );

  const handleSync = async () => {
    const res = await diagnosticsService.syncPending(batch =>
      apiClient.post('/diagnostics/events', batch),
    );
    Alert.alert(t('diagnostics.title'), `Synced: ${res.uploaded}, Failed: ${res.failed}`);
    load();
  };

  const handleExport = async (fmt: 'json' | 'txt') => {
    const content =
      fmt === 'json'
        ? diagnosticsService.formatExportJson(filtered)
        : diagnosticsService.formatExportText(filtered);
    await Share.share({ message: content, title: `elfarida-diagnostics.${fmt}` });
  };

  const handleClear = () => {
    Alert.alert(t('diagnostics.clear'), t('diagnostics.clearConfirm'), [
      { text: 'Cancel', style: 'cancel' },
      {
        text: t('diagnostics.clear'),
        style: 'destructive',
        onPress: async () => {
          await diagnosticsService.clearLocal();
          load();
        },
      },
    ]);
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('diagnostics.title')} subtitle={t('diagnostics.subtitle')} />
      <View style={styles.kpiRow}>
        <View style={styles.kpi}><Text style={styles.kpiVal}>{counts.total}</Text><Text style={styles.kpiLbl}>Total</Text></View>
        <View style={styles.kpi}><Text style={[styles.kpiVal, styles.crit]}>{counts.critical}</Text><Text style={styles.kpiLbl}>Critical</Text></View>
        <View style={styles.kpi}><Text style={styles.kpiVal}>{counts.errors}</Text><Text style={styles.kpiLbl}>Errors</Text></View>
        <View style={styles.kpi}><Text style={styles.kpiVal}>{counts.warnings}</Text><Text style={styles.kpiLbl}>Warnings</Text></View>
      </View>
      <Text style={styles.syncMeta}>Last sync: {lastSync ?? 'Never'}</Text>

      <View style={styles.actionRow}>
        <TouchableOpacity style={styles.btnPrimary} onPress={handleSync}><Text style={styles.btnPrimaryTxt}>{t('diagnostics.sync')}</Text></TouchableOpacity>
        <TouchableOpacity style={styles.btnSec} onPress={() => handleExport('json')}><Text style={styles.btnSecTxt}>JSON</Text></TouchableOpacity>
        <TouchableOpacity style={styles.btnSec} onPress={() => handleExport('txt')}><Text style={styles.btnSecTxt}>TXT</Text></TouchableOpacity>
        <TouchableOpacity style={styles.btnSec} onPress={handleClear}><Text style={styles.btnSecTxt}>{t('diagnostics.clear')}</Text></TouchableOpacity>
      </View>

      <TextInput
        style={styles.search}
        value={query}
        onChangeText={setQuery}
        placeholder="Search error ID, request ID, message..."
        placeholderTextColor={theme.colors.textMuted}
      />

      <View style={styles.chipRow}>
        {SEVERITIES.map(s => (
          <TouchableOpacity key={s} style={[styles.chip, severity === s && styles.chipActive]} onPress={() => setSeverity(s)}>
            <Text style={[styles.chipTxt, severity === s && styles.chipTxtActive]}>{s}</Text>
          </TouchableOpacity>
        ))}
      </View>

      <FlatList
        data={filtered}
        keyExtractor={item => item.error_id}
        contentContainerStyle={styles.list}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={load} tintColor={theme.colors.primary} />}
        ListEmptyComponent={<EmptyState icon="bug-outline" title={t('diagnostics.title')} message={t('diagnostics.empty')} />}
        renderItem={({ item }) => (
          <TouchableOpacity style={styles.card} onPress={() => setSelected(item)}>
            <View style={styles.cardTop}>
              <Text style={styles.badge}>{item.severity}</Text>
              <Text style={styles.meta}>x{item.occurrence_count} · {item.synced ? 'Synced' : 'Local'}</Text>
            </View>
            <Text style={styles.msg} numberOfLines={2}>{item.message}</Text>
            <Text style={styles.meta}>{item.error_id} · {item.request_id ?? '-'} · {item.source}/{item.module ?? '-'}</Text>
          </TouchableOpacity>
        )}
      />

      <Modal visible={Boolean(selected)} animationType="slide" transparent onRequestClose={() => setSelected(null)}>
        <View style={styles.backdrop}>
          <ScrollView contentContainerStyle={styles.sheet}>
            <Text style={styles.sheetTitle}>{selected?.error_id}</Text>
            <Text style={styles.meta}>Severity: {selected?.severity} · Request: {selected?.request_id ?? '-'}</Text>
            <Text style={styles.meta}>Module: {selected?.module ?? '-'} · Platform: {selected?.platform}</Text>
            <Text style={styles.meta}>First: {selected?.first_seen_at}</Text>
            <Text style={styles.meta}>Last: {selected?.last_seen_at}</Text>
            <Text style={styles.detailMsg}>{selected?.message}</Text>
            {selected?.stack_trace ? <Text style={styles.stack}>{selected.stack_trace}</Text> : null}
            <TouchableOpacity style={styles.btnPrimary} onPress={() => setSelected(null)}>
              <Text style={styles.btnPrimaryTxt}>Close</Text>
            </TouchableOpacity>
          </ScrollView>
        </View>
      </Modal>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  kpiRow: { flexDirection: 'row', gap: theme.spacing.xs, paddingHorizontal: theme.spacing.md, marginTop: theme.spacing.sm },
  kpi: { flex: 1, backgroundColor: theme.colors.surface, borderRadius: theme.radius.md, padding: theme.spacing.sm, alignItems: 'center', borderWidth: 1, borderColor: theme.colors.border },
  kpiVal: { color: theme.colors.primary, fontSize: 18, fontWeight: '700' },
  crit: { color: '#EF4444' },
  kpiLbl: { color: theme.colors.textMuted, fontSize: 11 },
  syncMeta: { color: theme.colors.textMuted, fontSize: 11, paddingHorizontal: theme.spacing.md, marginTop: 4 },
  actionRow: { flexDirection: 'row', gap: theme.spacing.xs, paddingHorizontal: theme.spacing.md, marginTop: theme.spacing.sm },
  btnPrimary: { backgroundColor: theme.colors.primary, borderRadius: theme.radius.sm, paddingHorizontal: theme.spacing.md, paddingVertical: 8, alignItems: 'center' },
  btnPrimaryTxt: { color: theme.colors.background, fontWeight: '700', fontSize: 12 },
  btnSec: { borderWidth: 1, borderColor: theme.colors.border, backgroundColor: theme.colors.surface, borderRadius: theme.radius.sm, paddingHorizontal: theme.spacing.sm, paddingVertical: 8 },
  btnSecTxt: { color: theme.colors.textSecondary, fontWeight: '600', fontSize: 12 },
  search: { marginHorizontal: theme.spacing.md, marginTop: theme.spacing.sm, backgroundColor: theme.colors.surface, color: theme.colors.textPrimary, borderRadius: theme.radius.md, borderWidth: 1, borderColor: theme.colors.border, paddingHorizontal: theme.spacing.md, paddingVertical: 8 },
  chipRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, paddingHorizontal: theme.spacing.md, marginVertical: theme.spacing.sm },
  chip: { borderWidth: 1, borderColor: theme.colors.border, borderRadius: theme.radius.sm, paddingHorizontal: 8, paddingVertical: 4 },
  chipActive: { backgroundColor: theme.colors.primary, borderColor: theme.colors.primary },
  chipTxt: { color: theme.colors.textMuted, fontSize: 11 },
  chipTxtActive: { color: theme.colors.background, fontWeight: '700' },
  list: { paddingHorizontal: theme.spacing.md, gap: theme.spacing.xs, paddingBottom: theme.spacing.xl, flexGrow: 1 },
  card: { backgroundColor: theme.colors.surface, borderRadius: theme.radius.md, padding: theme.spacing.md, borderWidth: 1, borderColor: theme.colors.border, gap: 4 },
  cardTop: { flexDirection: 'row', justifyContent: 'space-between' },
  badge: { color: theme.colors.primary, fontWeight: '700', fontSize: 12 },
  msg: { color: theme.colors.textPrimary, fontSize: 13 },
  meta: { color: theme.colors.textMuted, fontSize: 11 },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.7)', justifyContent: 'flex-end' },
  sheet: { backgroundColor: theme.colors.background, borderTopLeftRadius: theme.radius.lg, borderTopRightRadius: theme.radius.lg, padding: theme.spacing.md, gap: theme.spacing.sm },
  sheetTitle: { color: theme.colors.primary, fontSize: 16, fontWeight: '700' },
  detailMsg: { color: theme.colors.textPrimary, fontSize: 14 },
  stack: { color: theme.colors.textSecondary, fontSize: 11, fontFamily: 'monospace', backgroundColor: theme.colors.surface, padding: theme.spacing.sm, borderRadius: theme.radius.sm },
});

export default DiagnosticsScreen;
