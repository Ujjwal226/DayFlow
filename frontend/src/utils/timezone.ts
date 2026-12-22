const LEGACY_TIMEZONE_ALIASES: Record<string, string> = {
  'Asia/Calcutta': 'Asia/Kolkata',
};

/**
 * Detect the browser's IANA timezone and normalize legacy aliases (e.g. Asia/Calcutta -> Asia/Kolkata).
 */
export function getLocalTimezone(): string {
  const detected = Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  return LEGACY_TIMEZONE_ALIASES[detected] ?? detected;
}
