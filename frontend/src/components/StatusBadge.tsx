import React from 'react';

const STATUS_STYLES: Record<string, string> = {
  paid: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  delivered: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  active: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  approved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  sent: 'bg-sky-50 text-sky-700 border-sky-200',
  read: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  finalized: 'bg-brand-50 text-brand-700 border-brand-200',
  revised: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  adjusted: 'bg-amber-50 text-amber-800 border-amber-200',
  partially_paid: 'bg-amber-50 text-amber-800 border-amber-200',
  pending: 'bg-amber-50 text-amber-800 border-amber-200',
  draft: 'bg-slate-100 text-slate-700 border-slate-200',
  queued: 'bg-slate-100 text-slate-700 border-slate-200',
  not_taken: 'bg-slate-100 text-slate-700 border-slate-200',
  inactive: 'bg-slate-100 text-slate-600 border-slate-200',
  not_configured: 'bg-slate-100 text-slate-700 border-slate-200',
  overdue: 'bg-red-50 text-red-700 border-red-200',
  failed: 'bg-red-50 text-red-700 border-red-200',
  rejected: 'bg-red-50 text-red-700 border-red-200',
  voided: 'bg-red-50 text-red-700 border-red-200',
  deleted: 'bg-red-50 text-red-700 border-red-200',
  archived: 'bg-slate-200 text-slate-700 border-slate-300',
};

export const StatusBadge: React.FC<{ status: string; label?: string }> = ({
  status,
  label,
}) => {
  const key = status.toLowerCase();
  const style = STATUS_STYLES[key] || 'bg-slate-100 text-slate-700 border-slate-200';
  const text = label || status.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style}`}
    >
      {text}
    </span>
  );
};
