import { ChevronDown } from 'lucide-react';
import * as React from 'react';
import { cn } from '@/lib/utils';

export function Card({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        'panel',
        className,
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn('panel-head', className)}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardContent({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn('panel-body', className)} {...props}>
      {children}
    </div>
  );
}

export function Metadata({ className, ...props }: React.HTMLAttributes<HTMLSpanElement>) {
  return <span className={cn('metadata', className)} {...props} />;
}

export function Button({
  className,
  variant = 'primary',
  size = 'md',
  type = 'button',
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'outline' | 'ghost';
  size?: 'sm' | 'md';
}) {
  const variants: Record<NonNullable<typeof variant>, string> = {
    primary:
      'bg-accent text-accent-foreground hover:bg-accent/90 border border-accent disabled:opacity-50',
    secondary:
      'bg-subtle text-ink hover:bg-border/60 border border-border disabled:opacity-50',
    outline:
      'bg-surface text-ink hover:bg-subtle border border-border disabled:opacity-50',
    ghost: 'bg-transparent text-muted hover:text-ink hover:bg-subtle',
  };
  const sizes: Record<NonNullable<typeof size>, string> = {
    sm: 'px-2.5 py-1.5 text-xs',
    md: 'px-3.5 py-2 text-sm',
  };

  return (
    <button
      type={type}
      className={cn(
        'inline-flex items-center justify-center gap-1.5 rounded-md font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-1 disabled:pointer-events-none',
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    />
  );
}

// Keep children mounted so filtering, review state and print output survive collapse.
export function Disclosure({ title, children, initial = false, className = '' }: {
  title: React.ReactNode;
  children: React.ReactNode;
  initial?: boolean;
  className?: string;
}) {
  const [expanded, setExpanded] = React.useState(initial);
  const id = React.useId();
  return (
    <div className={'fold ' + className}>
      {className === 'chapter' && <h2 className="hidden print:block">{title}</h2>}
      <button className="fold-toggle no-print" aria-expanded={expanded} aria-controls={id}
        onClick={() => setExpanded(!expanded)}>
        <span>{title}</span>
        <ChevronDown size={16} aria-hidden />
      </button>
      <div id={id} className="fold-content">{children}</div>
    </div>
  );
}
