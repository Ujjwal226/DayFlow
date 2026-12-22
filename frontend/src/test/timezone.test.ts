import { describe, it, expect, vi, afterEach } from 'vitest';
import { getLocalTimezone } from '../utils/timezone';

describe('getLocalTimezone', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('normalizes Asia/Calcutta to Asia/Kolkata', () => {
    vi.spyOn(Intl, 'DateTimeFormat').mockImplementation(
      () =>
        ({
          resolvedOptions: () => ({ timeZone: 'Asia/Calcutta' }),
        }) as unknown as Intl.DateTimeFormat
    );

    expect(getLocalTimezone()).toBe('Asia/Kolkata');
  });

  it('preserves canonical IANA timezones such as America/New_York', () => {
    vi.spyOn(Intl, 'DateTimeFormat').mockImplementation(
      () =>
        ({
          resolvedOptions: () => ({ timeZone: 'America/New_York' }),
        }) as unknown as Intl.DateTimeFormat
    );

    expect(getLocalTimezone()).toBe('America/New_York');
  });
});
