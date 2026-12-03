import React from 'react';
import { EmptyState } from '../EmptyState';
import { AuditLogEntry } from '../../types';

interface AuditHistoryTableProps {
  logs: AuditLogEntry[];
}

export const AuditHistoryTable: React.FC<AuditHistoryTableProps> = ({ logs }) => {
  if (logs.length === 0) {
    return (
      <EmptyState
        title="No audit events"
        description="Delivery edits, corrections, billing updates, and account changes are logged here."
      />
    );
  }

  return (
    <div className="space-y-3">
      {logs.map((entry) => (
        <div
          key={entry.id}
          className="rounded-2xl border border-slate-200 bg-white p-4 text-xs shadow-sm"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="rounded-lg bg-slate-100 px-2 py-0.5 font-mono font-semibold text-slate-800">
                {entry.action}
              </span>
              <span className="text-slate-500">
                by {entry.actor_role || 'system'} • {entry.entity_type}
              </span>
            </div>
            <span className="text-slate-500">
              {new Date(entry.created_at).toLocaleString()}
            </span>
          </div>

          {entry.reason && (
            <div className="mt-2 font-medium text-slate-800">Reason: {entry.reason}</div>
          )}

          {(entry.before_state || entry.after_state) && (
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {entry.before_state && (
                <div className="rounded-xl bg-slate-50 p-2.5">
                  <div className="font-semibold text-slate-500">Before</div>
                  <pre className="mt-1 overflow-x-auto text-[11px] text-slate-700">
                    {JSON.stringify(entry.before_state, null, 2)}
                  </pre>
                </div>
              )}
              {entry.after_state && (
                <div className="rounded-xl bg-emerald-50/60 p-2.5">
                  <div className="font-semibold text-emerald-800">After</div>
                  <pre className="mt-1 overflow-x-auto text-[11px] text-emerald-950">
                    {JSON.stringify(entry.after_state, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  );
};
