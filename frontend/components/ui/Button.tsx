import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { LoaderCircle } from 'lucide-react';

type Variant = 'primary' | 'secondary' | 'danger' | 'ghost';

const variants: Record<Variant, string> = {
  primary: 'border-primary bg-primary text-background hover:bg-primary/90',
  secondary: 'border-border bg-surface text-foreground hover:border-primary',
  danger: 'border-critical text-critical hover:bg-critical/10',
  ghost: 'border-transparent text-muted hover:text-foreground hover:bg-background',
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  icon?: ReactNode;
  /** Disables the button and shows a spinner, preventing duplicate submissions. */
  loading?: boolean;
}

export default function Button({ variant = 'secondary', icon, loading = false, disabled, children, className = '', type = 'button', ...rest }: ButtonProps) {
  return (
    <button type={type} disabled={disabled || loading} aria-busy={loading || undefined}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-md border px-4 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${variants[variant]} ${className}`}
      {...rest}>
      {loading ? <LoaderCircle size={16} aria-hidden="true" className="animate-spin motion-reduce:animate-none" /> : icon}
      {children}
    </button>
  );
}
