import React, { useMemo, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Modal,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from 'react-native';
import { Ionicons } from '@react-native-vector-icons/ionicons/static';

import { theme } from '../../../theme';

export interface PickerOption {
  id: string;
  label: string;
  subtitle?: string;
}

interface SearchablePickerProps {
  label: string;
  placeholder: string;
  options: PickerOption[];
  selectedId?: string | null;
  onSelect: (option: PickerOption) => void;
  loading?: boolean;
  emptyText?: string;
}

const SearchablePicker = ({
  label,
  placeholder,
  options,
  selectedId,
  onSelect,
  loading = false,
  emptyText = 'No options found',
}: SearchablePickerProps) => {
  const [visible, setVisible] = useState(false);
  const [query, setQuery] = useState('');

  const selected = useMemo(
    () => options.find(o => o.id === selectedId),
    [options, selectedId],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) {
      return options;
    }
    return options.filter(
      o =>
        o.label.toLowerCase().includes(q) ||
        (o.subtitle && o.subtitle.toLowerCase().includes(q)),
    );
  }, [options, query]);

  return (
    <View style={styles.container}>
      <Text style={styles.label}>{label}</Text>
      <TouchableOpacity style={styles.trigger} onPress={() => setVisible(true)}>
        <Text style={selected ? styles.valueText : styles.placeholderText}>
          {selected ? selected.label : placeholder}
        </Text>
        <Ionicons name="chevron-down-outline" size={18} color={theme.colors.textMuted} />
      </TouchableOpacity>

      <Modal visible={visible} animationType="slide" transparent onRequestClose={() => setVisible(false)}>
        <View style={styles.backdrop}>
          <View style={styles.sheet}>
            <View style={styles.sheetHeader}>
              <Text style={styles.sheetTitle}>{label}</Text>
              <TouchableOpacity onPress={() => setVisible(false)}>
                <Ionicons name="close-outline" size={24} color={theme.colors.textPrimary} />
              </TouchableOpacity>
            </View>
            <TextInput
              style={styles.search}
              value={query}
              onChangeText={setQuery}
              placeholder={placeholder}
              placeholderTextColor={theme.colors.textMuted}
            />
            {loading ? (
              <ActivityIndicator color={theme.colors.primary} style={styles.loader} />
            ) : (
              <FlatList
                data={filtered}
                keyExtractor={item => item.id}
                ListEmptyComponent={<Text style={styles.empty}>{emptyText}</Text>}
                renderItem={({ item }) => (
                  <TouchableOpacity
                    style={[
                      styles.optionRow,
                      item.id === selectedId && styles.optionSelected,
                    ]}
                    onPress={() => {
                      onSelect(item);
                      setVisible(false);
                      setQuery('');
                    }}
                  >
                    <Text style={styles.optionLabel}>{item.label}</Text>
                    {item.subtitle ? <Text style={styles.optionSub}>{item.subtitle}</Text> : null}
                  </TouchableOpacity>
                )}
              />
            )}
          </View>
        </View>
      </Modal>
    </View>
  );
};

const styles = StyleSheet.create({
  container: { gap: 6 },
  label: { color: theme.colors.textSecondary, fontSize: 13, fontWeight: '600' },
  trigger: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: theme.colors.surface,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.radius.md,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm + 2,
  },
  valueText: { color: theme.colors.textPrimary, fontSize: 14 },
  placeholderText: { color: theme.colors.textMuted, fontSize: 14 },
  backdrop: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.65)',
    justifyContent: 'flex-end',
  },
  sheet: {
    backgroundColor: theme.colors.background,
    borderTopLeftRadius: theme.radius.lg,
    borderTopRightRadius: theme.radius.lg,
    padding: theme.spacing.md,
    maxHeight: '75%',
    gap: theme.spacing.sm,
  },
  sheetHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  sheetTitle: { color: theme.colors.textPrimary, fontSize: 16, fontWeight: '700' },
  search: {
    backgroundColor: theme.colors.surface,
    color: theme.colors.textPrimary,
    borderRadius: theme.radius.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
  },
  loader: { marginVertical: theme.spacing.lg },
  empty: { color: theme.colors.textMuted, textAlign: 'center', paddingVertical: theme.spacing.lg },
  optionRow: {
    paddingVertical: theme.spacing.sm + 2,
    paddingHorizontal: theme.spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  optionSelected: { backgroundColor: theme.colors.surface },
  optionLabel: { color: theme.colors.textPrimary, fontSize: 14, fontWeight: '600' },
  optionSub: { color: theme.colors.textMuted, fontSize: 12, marginTop: 2 },
});

export default SearchablePicker;
