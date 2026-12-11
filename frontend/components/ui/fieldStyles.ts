// Shared form-control styles so every page renders inputs and filters alike.
const base = 'rounded-md border border-border text-foreground focus-visible:border-primary focus-visible:outline-none aria-invalid:border-critical';

/** Filter selects and search boxes placed on a page background. */
export const filterField = `min-h-11 bg-surface px-3 text-sm ${base}`;
/** Form inputs inside a card. */
export const inputField = `min-h-11 w-full bg-background px-3 text-sm ${base}`;
/** Compact control inside a panel header (e.g. chart host picker). */
export const compactField = `min-h-9 bg-surface px-2 font-mono text-xs ${base}`;
