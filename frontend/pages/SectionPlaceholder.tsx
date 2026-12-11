import { Construction } from 'lucide-react';
import { Link } from 'react-router';

interface SectionPlaceholderProps {
  title: string;
  notFound?: boolean;
}

export default function SectionPlaceholder({ title, notFound = false }: SectionPlaceholderProps) {
  return (
    <>
      <p className="mb-2 text-xs font-medium tracking-widest text-muted uppercase">NetWatch workspace</p>
      <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
      <section aria-labelledby="section-status" className="mt-8 rounded-lg border border-border bg-surface p-6 sm:p-8">
        <Construction size={24} className="mb-4 text-muted" aria-hidden="true" />
        <h2 id="section-status" className="text-lg font-medium">{notFound ? 'This page does not exist' : 'This section is not available yet'}</h2>
        <p className="mt-2 max-w-xl text-sm leading-6 text-muted">
          {notFound ? 'Check the address or return to the overview.' : 'The dashboard is being built. No network data is displayed in this section yet.'}
        </p>
        {notFound && <Link to="/" className="mt-5 inline-block rounded text-sm font-medium text-primary underline underline-offset-4">Back to Overview</Link>}
      </section>
    </>
  );
}
