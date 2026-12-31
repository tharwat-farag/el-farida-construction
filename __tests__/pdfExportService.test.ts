import ReactNativeBlobUtil from 'react-native-blob-util';
import Share from 'react-native-share';

import {
  downloadAndSharePdf,
  sanitizePdfFilename,
} from '../src/services/pdf/pdfExportService';

const mockBlobUtil = ReactNativeBlobUtil as unknown as {
  fs: {
    exists: jest.Mock;
    unlink: jest.Mock;
    stat: jest.Mock;
  };
  config: jest.Mock;
  __mockFetch: jest.Mock;
};

describe('pdfExportService', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    mockBlobUtil.fs.exists.mockResolvedValue(false);
    mockBlobUtil.fs.stat.mockResolvedValue({ size: '16790' });
  });

  it('sanitizes filenames and guarantees .pdf extension', () => {
    expect(sanitizePdfFilename('trial-balance-ar')).toBe('trial-balance-ar.pdf');
    expect(sanitizePdfFilename('../bad name/file.pdf')).toBe('bad-name-file.pdf');
    expect(sanitizePdfFilename('   ')).toBe('report.pdf');
  });

  it('downloads authenticated PDF bytes to cache and shares actual file URI with application/pdf', async () => {
    mockBlobUtil.__mockFetch.mockResolvedValueOnce({
      info: () => ({
        status: 200,
        headers: { 'content-type': 'application/pdf' },
      }),
      path: () => '/mock/cache/trial-balance-ar.pdf',
    });

    const result = await downloadAndSharePdf({
      url: 'http://127.0.0.1:8001/api/v1/finance/reports/trial-balance/pdf?lang=ar',
      filename: 'trial-balance-ar.pdf',
      title: 'ميزان المراجعة (PDF)',
      accessToken: 'jwt-secret-token',
    });

    expect(mockBlobUtil.config).toHaveBeenCalledWith(
      expect.objectContaining({
        fileCache: true,
        path: '/mock/cache/trial-balance-ar.pdf',
        appendExt: 'pdf',
      }),
    );
    expect(mockBlobUtil.__mockFetch).toHaveBeenCalledWith(
      'GET',
      'http://127.0.0.1:8001/api/v1/finance/reports/trial-balance/pdf?lang=ar',
      {
        Accept: 'application/pdf',
        Authorization: 'Bearer jwt-secret-token',
      },
    );
    expect(Share.open).toHaveBeenCalledWith({
      title: 'ميزان المراجعة (PDF)',
      url: 'file:///mock/cache/trial-balance-ar.pdf',
      type: 'application/pdf',
      filename: 'trial-balance-ar.pdf',
      failOnCancel: false,
    });
    expect(result.fileUri).toBe('file:///mock/cache/trial-balance-ar.pdf');
    expect(result.sizeBytes).toBe(16790);
  });

  it('cleans up temp file and throws ApiError on HTTP 403 or non-PDF response', async () => {
    mockBlobUtil.__mockFetch.mockResolvedValueOnce({
      info: () => ({
        status: 403,
        headers: { 'content-type': 'application/json' },
      }),
      path: () => '/mock/cache/forbidden.pdf',
    });
    mockBlobUtil.fs.exists.mockResolvedValueOnce(false).mockResolvedValueOnce(true);

    await expect(
      downloadAndSharePdf({
        url: 'http://127.0.0.1:8001/api/v1/finance/reports/statements/pdf?lang=en',
        filename: 'forbidden.pdf',
        title: 'Statements',
        accessToken: 'bad-token',
      }),
    ).rejects.toMatchObject({ statusCode: 403, code: 'FORBIDDEN' });
    expect(mockBlobUtil.fs.unlink).toHaveBeenCalledWith('/mock/cache/forbidden.pdf');
    expect(Share.open).not.toHaveBeenCalled();
  });
});
