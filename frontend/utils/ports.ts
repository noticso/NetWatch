/**
 * Parses "22, 80, 8000-8010" into a sorted list of unique ports.
 * Returns an error message instead when the input is invalid or exceeds `max`.
 */
export function parsePorts(input: string, max: number): { ports: number[] } | { error: string } {
  const ports = new Set<number>();
  const parts = input.split(/[\s,]+/).filter(Boolean);
  if (parts.length === 0) return { error: 'Enter at least one port.' };
  for (const part of parts) {
    const match = /^(\d{1,5})(?:-(\d{1,5}))?$/.exec(part);
    if (!match) return { error: `"${part}" is not a port or range.` };
    const start = Number(match[1]);
    const end = match[2] === undefined ? start : Number(match[2]);
    if (start < 1 || end > 65535 || start > 65535 || end < 1) return { error: 'Ports must be between 1 and 65535.' };
    if (end < start) return { error: `Range "${part}" is reversed.` };
    if (end - start + 1 > max) return { error: `At most ${max} ports per scan.` };
    for (let port = start; port <= end; port++) ports.add(port);
    if (ports.size > max) return { error: `At most ${max} ports per scan.` };
  }
  return { ports: [...ports].sort((a, b) => a - b) };
}
