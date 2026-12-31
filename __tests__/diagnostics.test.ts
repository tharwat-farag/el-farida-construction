import { diagnosticsService, redactSensitive } from '../src/services/diagnostics/diagnosticsService';

describe('diagnosticsService', () => {
  beforeEach(async () => {
    await diagnosticsService.clearLocal();
  });

  it('redacts secrets and groups duplicate events', async () => {
    expect(redactSensitive('Bearer abc.def.ghi password=topsecret')).not.toContain('topsecret');

    const e1 = await diagnosticsService.record({
      severity: 'ERROR',
      source: 'api',
      module: 'finance',
      error_code: 'HTTP_500',
      message: 'Boom token=secret123',
      request_id: 'req-1',
    });
    const e2 = await diagnosticsService.record({
      severity: 'ERROR',
      source: 'api',
      module: 'finance',
      error_code: 'HTTP_500',
      message: 'Boom token=secret123',
      request_id: 'req-2',
    });

    expect(e1.message).not.toContain('secret123');
    expect(e2.occurrence_count).toBe(2);

    const list = await diagnosticsService.listLocal();
    expect(list).toHaveLength(1);
    expect(list[0].occurrence_count).toBe(2);
    expect(list[0].request_id).toBe('req-2');

    const txt = diagnosticsService.formatExportText(list);
    expect(txt).toContain('HTTP_500' in list[0] ? 'HTTP_500' : 'finance');
  });

  it('syncs pending events to uploader and marks them synced', async () => {
    await diagnosticsService.record({
      severity: 'WARNING',
      source: 'mobile',
      module: 'auth',
      message: 'Session expiring soon',
    });

    const uploader = jest.fn().mockResolvedValueOnce({ accepted: 1, grouped: 0 });
    const res = await diagnosticsService.syncPending(uploader);
    expect(res.uploaded).toBe(1);
    expect(uploader).toHaveBeenCalledTimes(1);

    const list = await diagnosticsService.listLocal();
    expect(list[0].synced).toBe(true);
  });
});
