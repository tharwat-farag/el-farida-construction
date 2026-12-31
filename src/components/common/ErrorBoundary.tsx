import React from 'react';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';

import { diagnosticsService } from '../../services/diagnostics/diagnosticsService';
import { theme } from '../../theme';

interface Props {
  children: React.ReactNode;
}

interface State {
  hasError: boolean;
  errorId: string | null;
  message: string;
}

class ErrorBoundary extends React.Component<Props, State> {
  state: State = { hasError: false, errorId: null, message: '' };

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { hasError: true, message: error.message };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    diagnosticsService
      .record({
        severity: 'CRITICAL',
        source: 'boundary',
        module: 'ui',
        error_code: 'REACT_RENDER_ERROR',
        message: error.message,
        stack_trace: `${error.stack ?? ''}\n${info.componentStack ?? ''}`.trim(),
      })
      .then(ev => this.setState({ errorId: ev.error_id }))
      .catch(() => {});
  }

  private handleReset = (): void => {
    this.setState({ hasError: false, errorId: null, message: '' });
  };

  render(): React.ReactNode {
    if (!this.state.hasError) {
      return this.props.children;
    }
    return (
      <View style={styles.container}>
        <Text style={styles.title}>Something went wrong</Text>
        <Text style={styles.message}>{this.state.message}</Text>
        {this.state.errorId ? <Text style={styles.id}>Error ID: {this.state.errorId}</Text> : null}
        <TouchableOpacity style={styles.btn} onPress={this.handleReset}>
          <Text style={styles.btnText}>Reload Screen</Text>
        </TouchableOpacity>
      </View>
    );
  }
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: theme.colors.background,
    alignItems: 'center',
    justifyContent: 'center',
    padding: theme.spacing.xl,
    gap: theme.spacing.sm,
  },
  title: { color: theme.colors.textPrimary, fontSize: 18, fontWeight: '700' },
  message: { color: theme.colors.textSecondary, fontSize: 14, textAlign: 'center' },
  id: { color: theme.colors.primary, fontSize: 12 },
  btn: {
    backgroundColor: theme.colors.primary,
    borderRadius: theme.radius.md,
    paddingHorizontal: theme.spacing.lg,
    paddingVertical: theme.spacing.sm,
    marginTop: theme.spacing.md,
  },
  btnText: { color: theme.colors.background, fontWeight: '700' },
});

export default ErrorBoundary;
