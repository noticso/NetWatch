const IPV4 = /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)(\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)){3}$/;
// RFC 1123 hostname: dot-separated labels of letters, digits and hyphens.
const HOSTNAME = /^(?=.{1,253}$)(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))*\.?$/i;

export const isIPv4 = (value: string) => IPV4.test(value);

/** Ranges the backend refuses as targets: unspecified, link-local, multicast and reserved. */
function isBlockedIPv4(ip: string): boolean {
  const [first, second] = ip.split('.').map(Number);
  return ip === '0.0.0.0' || (first === 169 && second === 254) || first >= 224;
}

/**
 * Same rules as the backend's validate_target, plus the blocked IPv4 ranges.
 * Private, public and loopback addresses are allowed. Returns an error message or null.
 */
export function validateTarget(raw: string): string | null {
  const value = raw.trim();
  if (!value) return 'Enter an IPv4 address or hostname.';
  if (isIPv4(value)) return isBlockedIPv4(value) ? 'Multicast, link-local, reserved and unspecified addresses are not allowed.' : null;
  if (/^[\d.]+$/.test(value)) return 'Enter a valid IPv4 address.';
  if (/[:/]/.test(value)) return 'Enter only an IPv4 address or hostname: no URL, port or IPv6 address.';
  // A name ending in a numeric label (e.g. "host.1") is not a valid hostname.
  return HOSTNAME.test(value) && !/(^|\.)\d+\.?$/.test(value) ? null : 'Enter a valid hostname (letters, digits, hyphens and dots).';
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
