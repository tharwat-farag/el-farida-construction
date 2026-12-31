import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Alert,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { useNavigation } from '@react-navigation/native';

import { AppHeader, ScreenContainer } from '../../../components';
import { useTranslation } from '../../../hooks';
import {
  financeService,
  type AccountDto,
  type CostCenterDto,
} from '../../../services/api';
import { theme } from '../../../theme';
import SearchablePicker from '../components/SearchablePicker';

export interface DraftLine {
  key: string;
  accountId: string | null;
  costCenterId: string | null;
  description: string;
  debit: string;
  credit: string;
}

const todayStr = () => new Date().toISOString().slice(0, 10);

const parseAmount = (raw: string): number => {
  const normalized = raw.trim().replace(/,/g, '');
  if (!normalized) {
    return 0;
  }
  const n = Number(normalized);
  return Number.isFinite(n) && n >= 0 ? n : 0;
};

/**
 * Pure helper: updates debit or credit on a single line.
 * Mutual exclusivity applies ONLY within the same line and only when
 * entering a positive amount, so clearing or entering 0 never wipes data.
 */
export const applyLineAmountChange = (
  line: DraftLine,
  field: 'debit' | 'credit',
  rawValue: string,
): DraftLine => {
  const opposite: 'debit' | 'credit' = field === 'debit' ? 'credit' : 'debit';
  const numeric = parseAmount(rawValue);
  if (numeric > 0) {
    return {
      ...line,
      [field]: rawValue,
      [opposite]: '0',
    };
  }
  return {
    ...line,
    [field]: rawValue,
  };
};

const createLine = (seq: number): DraftLine => ({
  key: `journal-line-${seq}`,
  accountId: null,
  costCenterId: null,
  description: '',
  debit: '0',
  credit: '0',
});

const JournalEntryFormScreen = () => {
  const { t, isRTL } = useTranslation();
  const navigation = useNavigation();
  const lineSeqRef = useRef(2);

  const [accounts, setAccounts] = useState<AccountDto[]>([]);
  const [costCenters, setCostCenters] = useState<CostCenterDto[]>([]);
  const [journalDate, setJournalDate] = useState(todayStr());
  const [description, setDescription] = useState('');
  const [currencyCode, setCurrencyCode] = useState('EGP');
  const [lines, setLines] = useState<DraftLine[]>(() => [
    createLine(1),
    createLine(2),
  ]);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    financeService
      .listAccounts()
      .then(res => setAccounts(res.filter(a => a.allow_journal_entries)))
      .catch(() => {});
    financeService.listCostCenters().then(setCostCenters).catch(() => {});
  }, []);

  const accountOptions = useMemo(
    () =>
      accounts.map(a => ({
        id: a.id,
        label: `${a.code} — ${(isRTL && a.name_ar) || a.name_en}`,
        subtitle: a.category,
      })),
    [accounts, isRTL],
  );

  const ccOptions = useMemo(
    () =>
      costCenters.map(c => ({
        id: c.id,
        label: `${c.code} — ${(isRTL && c.name_ar) || c.name_en}`,
        subtitle: c.cost_center_type,
      })),
    [costCenters, isRTL],
  );

  const totals = useMemo(() => {
    const dr = lines.reduce((sum, l) => sum + parseAmount(l.debit), 0);
    const cr = lines.reduce((sum, l) => sum + parseAmount(l.credit), 0);
    return { dr, cr, balanced: dr > 0 && Math.abs(dr - cr) < 0.0001 };
  }, [lines]);

  const updateLine = (key: string, patch: Partial<DraftLine>) => {
    setLines(prev => prev.map(l => (l.key === key ? { ...l, ...patch } : l)));
  };

  const updateLineAmount = (
    key: string,
    field: 'debit' | 'credit',
    rawValue: string,
  ) => {
    setLines(prev =>
      prev.map(l =>
        l.key === key ? applyLineAmountChange(l, field, rawValue) : l,
      ),
    );
  };

  const addLine = () => {
    lineSeqRef.current += 1;
    const nextSeq = lineSeqRef.current;
    setLines(prev => [...prev, createLine(nextSeq)]);
  };

  const handleSave = async () => {
    if (!description.trim()) {
      Alert.alert(t('financeModule.newJournal'), 'Description is required.');
      return;
    }
    if (lines.length < 2 || lines.some(l => !l.accountId)) {
      Alert.alert(
        t('financeModule.newJournal'),
        'Select an account for every line (minimum 2 lines).',
      );
      return;
    }
    if (!totals.balanced) {
      Alert.alert(
        t('financeModule.newJournal'),
        'Total debits must equal total credits and be greater than zero.',
      );
      return;
    }
    setSubmitting(true);
    try {
      await financeService.createJournal({
        journal_date: journalDate,
        description: description.trim(),
        currency_code: currencyCode.trim().toUpperCase(),
        lines: lines.map(l => ({
          account_id: l.accountId!,
          cost_center_id: l.costCenterId ?? undefined,
          description: l.description.trim() || undefined,
          debit: l.debit.trim().replace(/,/g, '') || '0',
          credit: l.credit.trim().replace(/,/g, '') || '0',
        })),
      });
      navigation.goBack();
    } catch (e: unknown) {
      Alert.alert(
        t('financeModule.newJournal'),
        e instanceof Error ? e.message : t('financeModule.loadError'),
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <ScreenContainer>
      <AppHeader title={t('financeModule.newJournal')} />
      <ScrollView contentContainerStyle={styles.content}>
        <Text style={styles.label}>Date (YYYY-MM-DD)</Text>
        <TextInput
          testID="journal-date-input"
          style={styles.input}
          value={journalDate}
          onChangeText={setJournalDate}
        />
        <Text style={styles.label}>Description</Text>
        <TextInput
          testID="journal-description-input"
          style={styles.input}
          value={description}
          onChangeText={setDescription}
          placeholder="Entry description"
          placeholderTextColor={theme.colors.textMuted}
        />
        <Text style={styles.label}>Currency</Text>
        <TextInput
          testID="journal-currency-input"
          style={styles.input}
          value={currencyCode}
          onChangeText={setCurrencyCode}
          autoCapitalize="characters"
          maxLength={3}
        />

        {lines.map((line, index) => (
          <View key={line.key} style={styles.lineCard}>
            <View style={styles.lineHeader}>
              <Text style={styles.lineTitle}>Line #{index + 1}</Text>
              {lines.length > 2 ? (
                <TouchableOpacity
                  testID={`journal-line-${index}-remove`}
                  onPress={() =>
                    setLines(prev => prev.filter(l => l.key !== line.key))
                  }
                >
                  <Text style={styles.removeTxt}>Remove</Text>
                </TouchableOpacity>
              ) : null}
            </View>
            <SearchablePicker
              label="Account"
              placeholder="Select account"
              options={accountOptions}
              selectedId={line.accountId}
              onSelect={o => updateLine(line.key, { accountId: o.id })}
            />
            <SearchablePicker
              label="Cost Center (optional)"
              placeholder="Select cost center"
              options={ccOptions}
              selectedId={line.costCenterId}
              onSelect={o => updateLine(line.key, { costCenterId: o.id })}
            />
            <View style={styles.amountRow}>
              <View style={styles.half}>
                <Text style={styles.label}>Debit</Text>
                <TextInput
                  testID={`journal-line-${index}-debit`}
                  style={styles.input}
                  value={line.debit}
                  onChangeText={v => updateLineAmount(line.key, 'debit', v)}
                  keyboardType="decimal-pad"
                />
              </View>
              <View style={styles.half}>
                <Text style={styles.label}>Credit</Text>
                <TextInput
                  testID={`journal-line-${index}-credit`}
                  style={styles.input}
                  value={line.credit}
                  onChangeText={v => updateLineAmount(line.key, 'credit', v)}
                  keyboardType="decimal-pad"
                />
              </View>
            </View>
            <TextInput
              style={styles.input}
              value={line.description}
              onChangeText={v => updateLine(line.key, { description: v })}
              placeholder="Line memo (optional)"
              placeholderTextColor={theme.colors.textMuted}
            />
          </View>
        ))}

        <TouchableOpacity
          testID="journal-add-line"
          style={styles.addLineBtn}
          onPress={addLine}
        >
          <Text style={styles.addLineTxt}>+ Add Line</Text>
        </TouchableOpacity>

        <View
          style={[
            styles.summary,
            totals.balanced ? styles.okBorder : styles.badBorder,
          ]}
        >
          <Text testID="journal-totals-summary" style={styles.summaryText}>
            DR: {totals.dr.toFixed(2)} · CR: {totals.cr.toFixed(2)} (
            {totals.balanced
              ? t('financeModule.balanced')
              : t('financeModule.unbalanced')}
            )
          </Text>
        </View>
        <TouchableOpacity
          testID="journal-save-btn"
          style={styles.saveBtn}
          onPress={handleSave}
          disabled={submitting}
        >
          <Text style={styles.saveBtnText}>{t('financeModule.saveDraft')}</Text>
        </TouchableOpacity>
      </ScrollView>
    </ScreenContainer>
  );
};

const styles = StyleSheet.create({
  content: {
    padding: theme.spacing.md,
    gap: theme.spacing.sm,
    paddingBottom: theme.spacing.xl,
  },
  label: { color: theme.colors.textSecondary, fontSize: 12, fontWeight: '600' },
  input: {
    backgroundColor: theme.colors.surface,
    color: theme.colors.textPrimary,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.radius.md,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
  },
  lineCard: {
    backgroundColor: theme.colors.surface,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.radius.md,
    padding: theme.spacing.sm,
    gap: 8,
  },
  lineHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  lineTitle: { color: theme.colors.primary, fontWeight: '700', fontSize: 13 },
  removeTxt: { color: '#EF4444', fontSize: 12, fontWeight: '600' },
  amountRow: { flexDirection: 'row', gap: theme.spacing.xs },
  half: { flex: 1, gap: 4 },
  addLineBtn: {
    borderWidth: 1,
    borderColor: theme.colors.primary,
    borderRadius: theme.radius.md,
    paddingVertical: theme.spacing.sm,
    alignItems: 'center',
  },
  addLineTxt: { color: theme.colors.primary, fontWeight: '700' },
  summary: {
    backgroundColor: theme.colors.surface,
    borderRadius: theme.radius.md,
    padding: theme.spacing.sm,
    borderWidth: 1,
  },
  okBorder: { borderColor: theme.colors.primary },
  badBorder: { borderColor: '#EF4444' },
  summaryText: {
    color: theme.colors.textPrimary,
    fontWeight: '700',
    textAlign: 'center',
  },
  saveBtn: {
    backgroundColor: theme.colors.primary,
    borderRadius: theme.radius.md,
    paddingVertical: theme.spacing.md,
    alignItems: 'center',
    marginTop: theme.spacing.xs,
  },
  saveBtnText: {
    color: theme.colors.background,
    fontWeight: '700',
    fontSize: 15,
  },
});

export default JournalEntryFormScreen;
