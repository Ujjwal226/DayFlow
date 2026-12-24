import React from 'react';

export interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  icon,
  title,
  description,
  action,
  className = '',
}) => (
  <div
    className={`flex flex-col items-center justify-center text-center p-8 rounded-lg border border-dashed border-border bg-card/50 ${className}`}
  >
    {icon && (
      <div className="w-11 h-11 rounded-full bg-accent text-accent-foreground flex items-center justify-center mb-3">
        {icon}
      </div>
    )}
    <h3 className="text-sm font-semibold text-foreground">{title}</h3>
    {description && <p className="mt-1 text-xs text-muted-foreground max-w-sm">{description}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);
