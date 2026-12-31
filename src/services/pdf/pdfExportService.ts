import { Platform } from 'react-native';
import ReactNativeBlobUtil from 'react-native-blob-util';
import Share from 'react-native-share';

import { ApiError } from '../api/apiClient';

export interface DownloadAndSharePdfOptions {
  url: string;
  filename: string;
  title: string;
  accessToken: string | null;
}

export interface PdfExportResult {
  filePath: string;
  fileUri: string;
  filename: string;
  sizeBytes: number;
}

export const sanitizePdfFilename = (raw: string): string => {
  const cleaned = raw
    .trim()
    .replace(/\.\.+/g, '')
    .replace(/[^a-zA-Z0-9._-]+/g, '-')
    .replace(/^[.-]+|[.-]+$/g, '');
  const base = cleaned || 'report';
  return base.toLowerCase().endsWith('.pdf') ? base : `${base}.pdf`;
};

const safeUnlink = async (path: string): Promise<void> => {
  try {
    const exists = await ReactNativeBlobUtil.fs.exists(path);
    if (exists) {
      await ReactNativeBlobUtil.fs.unlink(path);
    }
  } catch {
    // Ignore cleanup errors for partial temp files.
  }
};

/**
 * Downloads an authenticated PDF into the app cache directory and opens the
 * native share sheet with the real file URI and MIME type `application/pdf`.
 */
export const downloadPdfToCache = async (
  options: Omit<DownloadAndSharePdfOptions, 'title'>,
): Promise<PdfExportResult> => {
  const safeName = sanitizePdfFilename(options.filename);
  const cacheDir = ReactNativeBlobUtil.fs.dirs.CacheDir;
  const targetPath = `${cacheDir}/${safeName}`;

  await safeUnlink(targetPath);

  const headers: Record<string, string> = {
    Accept: 'application/pdf',
  };
  if (options.accessToken) {
    headers.Authorization = `Bearer ${options.accessToken}`;
  }

  let res;
  try {
    res = await ReactNativeBlobUtil.config({
      fileCache: true,
      path: targetPath,
      appendExt: 'pdf',
    }).fetch('GET', options.url, headers);
  } catch (err) {
    await safeUnlink(targetPath);
    throw new ApiError(
      err instanceof Error ? err.message : 'PDF download failed.',
      0,
      'NETWORK_ERROR',
      err,
    );
  }

  const info = res.info();
  const statusCode = info.status;
  const filePath = res.path() || targetPath;

  if (statusCode < 200 || statusCode >= 300) {
    await safeUnlink(filePath);
    throw new ApiError(
      `PDF export failed with status ${statusCode}`,
      statusCode,
      statusCode === 401
        ? 'UNAUTHORIZED'
        : statusCode === 403
          ? 'FORBIDDEN'
          : statusCode >= 500
            ? 'SERVER_ERROR'
            : 'HTTP_ERROR',
    );
  }

  const contentType =
    info.headers?.['content-type'] ?? info.headers?.['Content-Type'] ?? '';
  if (contentType && !contentType.toLowerCase().includes('pdf')) {
    await safeUnlink(filePath);
    throw new ApiError(
      `Unexpected response type: ${contentType}`,
      statusCode,
      'INVALID_CONTENT_TYPE',
    );
  }

  const stat = await ReactNativeBlobUtil.fs.stat(filePath);
  const sizeBytes = Number(stat.size || 0);
  if (sizeBytes <= 0) {
    await safeUnlink(filePath);
    throw new ApiError('Downloaded PDF file is empty.', 0, 'EMPTY_FILE');
  }

  const fileUri = filePath.startsWith('file://') ? filePath : `file://${filePath}`;
  return {
    filePath,
    fileUri,
    filename: safeName,
    sizeBytes,
  };
};

export const sharePdfFile = async (
  file: PdfExportResult,
  title: string,
): Promise<void> => {
  await Share.open({
    title,
    url: file.fileUri,
    type: 'application/pdf',
    filename: file.filename,
    failOnCancel: false,
  });
};

export const openPdfFile = async (file: PdfExportResult): Promise<void> => {
  if (Platform.OS === 'android') {
    await ReactNativeBlobUtil.android.actionViewIntent(
      file.filePath,
      'application/pdf',
    );
  } else {
    await sharePdfFile(file, file.filename);
  }
};

export const downloadAndSharePdf = async (
  options: DownloadAndSharePdfOptions,
): Promise<PdfExportResult> => {
  const file = await downloadPdfToCache(options);
  await sharePdfFile(file, options.title);
  return file;
};
