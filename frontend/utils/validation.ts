const IPV4 = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
// RFC 1123 hostname: dot-separated labels of letters, digits and hyphens.
const HOSTNAME = /^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))*\.?$/i;

export const isIPv4 = (value: string) => IPV4.test(value);

/** Returns an error message, or null when the target is a valid IPv4 address or hostname. */
export function validateTarget(raw: string): string | null {
  const value = raw.trim();
  if (!value) return 'Enter an IPv4 address or hostname.';
  if (/^[\d.]+$/.test(value)) return isIPv4(value) ? null : 'Enter a valid IPv4 address.';
  return HOSTNAME.test(value) ? null : 'Enter a valid hostname (letters, digits, hyphens and dots).';
}

/** Backend accepts 10 s – 24 h. */
export function validateInterval(value: number): string | null {
  if (!Number.isInteger(value)) return 'Interval must be a whole number of seconds.';
  if (value < 10 || value > 86400) return 'Interval must be between 10 and 86400 seconds.';
  return null;
}

/** Optional host label: empty means "no hostname"; otherwise an RFC 1123 hostname. */
export function validateHostname(raw: string): string | null {
  const value = raw.trim();
  if (!value) return null;
  if (isIPv4(value)) return 'Leave the hostname empty instead of repeating the IP address.';
  return HOSTNAME.test(value) ? null : 'Enter a valid hostname (letters, digits, hyphens and dots), or leave it empty.';
}

export function validateIPv4(raw: string): string | null {
  const value = raw.trim();
  if (!value) return 'Enter an IPv4 address.';
  return isIPv4(value) ? null : 'Enter a valid IPv4 address, e.g. 192.168.1.10.';
}
