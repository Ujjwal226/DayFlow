import React from 'react';

export const Skeleton: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({ className = '', ...props }) => (
  <div
    aria-hidden="true"
    className={`animate-pulse rounded-md bg-muted ${className}`}
    {...props}
  />
);
