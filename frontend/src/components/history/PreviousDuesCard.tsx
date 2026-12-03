import React from 'react';
import { Wallet } from 'lucide-react';
import { StatusBadge } from '../StatusBadge';
import { CustomerBalanceBreakdown } from '../../types';
import { formatINR } from '../../utils/format';

interface PreviousDuesCardProps {
  balance: CustomerBalanceBreakdown;
  showFullLedger?: boolean;
}

export const PreviousDuesCard: React.FC<PreviousDuesCardProps> = ({
  balance,
  showFullLedger = true,
}) => {
  const prev = balance.previous_month;
  const hasPrevDue = Number(prev.due_amount) > 0;
  const hasPriorTotal = Number(balance.total_prior_dues) > 0;
  const hasAdvance = Number(balance.unallocated_advance) > 0;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-700">
            <Wallet className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Previous Month &amp; Dues Summary
            </h3>
            <p className="text-xs text-slate-500">
              Carry-forward ledger before {balance.period_label}
            </p>
          </div>
        </div>
        {hasAdvance && (
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
            Advance Credit: {formatINR(balance.unallocated_advance)}
          </span>
        )}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-medium text-slate-500">{prev.label} Due</span>
            {prev.payment_status && <StatusBadge status={prev.payment_status} />}
          </div>
          <div
            className={`mt-1 text-lg font-bold ${
              hasPrevDue ? 'text-red-700' : 'text-emerald-700'
            }`}
          >
            {formatINR(prev.due_amount)}
          </div>
          <div className="mt-0.5 text-[11px] text-slate-500">
            {prev.status === 'billed'
              ? `Invoice ${prev.invoice_number} • Billed ${formatINR(prev.billed_amount)}`
              : prev.status === 'unbilled'
                ? `Unbilled deliveries: ${formatINR(prev.unbilled_charges)}`
                : 'No invoice recorded'}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
          <div className="text-xs font-medium text-slate-500">Earlier Prior Dues</div>
          <div className="mt-1 text-lg font-bold text-slate-900">
            {formatINR(balance.earlier_prior_dues)}
          </div>
          <div className="mt-0.5 text-[11px] text-slate-500">
            Includes unpaid opening: {formatINR(balance.unpaid_opening_balance)}
          </div>
        </div>

        <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-3.5">
          <div className="text-xs font-medium text-amber-800">Total Prior Carry-Forward</div>
          <div
            className={`mt-1 text-lg font-bold ${
              hasPriorTotal ? 'text-red-700' : 'text-slate-900'
            }`}
          >
            {formatINR(balance.total_prior_dues)}
          </div>
          <div className="mt-0.5 text-[11px] text-amber-800">
            Unpaid invoices &amp; opening before this month
          </div>
        </div>

        <div className="rounded-xl border border-brand-200 bg-brand-50/60 p-3.5">
          <div className="text-xs font-medium text-brand-800">
            {showFullLedger ? `Net Payable (${balance.period_label})` : 'Current Total Due'}
          </div>
          <div className="mt-1 text-lg font-bold text-brand-900">
            {formatINR(
              showFullLedger ? balance.net_payable : balance.overall_outstanding_balance
            )}
          </div>
          <div className="mt-0.5 text-[11px] text-brand-800">
            Overall Account Balance: {formatINR(balance.overall_outstanding_balance)}
          </div>
        </div>
      </div>
    </div>
  );
};
