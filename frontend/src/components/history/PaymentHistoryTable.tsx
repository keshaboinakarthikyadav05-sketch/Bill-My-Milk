import React from 'react';
import { EmptyState } from '../EmptyState';
import { StatusBadge } from '../StatusBadge';
import { PaymentRecord } from '../../types';
import { formatINR } from '../../utils/format';

interface PaymentHistoryTableProps {
  payments: PaymentRecord[];
}

export const PaymentHistoryTable: React.FC<PaymentHistoryTableProps> = ({ payments }) => {
  if (payments.length === 0) {
    return (
      <EmptyState
        title="No payment records"
        description="Payments recorded for this customer will appear here."
      />
    );
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3 text-left">Payment #</th>
              <th className="px-4 py-3 text-left">Date</th>
              <th className="px-4 py-3 text-left">Method / Ref</th>
              <th className="px-4 py-3 text-left">Allocations</th>
              <th className="px-4 py-3 text-right">Amount</th>
              <th className="px-4 py-3 text-left">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {payments.map((p) => (
              <tr key={p.id} className={p.is_voided ? 'bg-red-50/30 text-slate-400' : ''}>
                <td className="px-4 py-3 font-semibold text-slate-900">{p.payment_number}</td>
                <td className="px-4 py-3 text-slate-700">{p.payment_date}</td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  <div className="font-semibold uppercase">{p.payment_method}</div>
                  {p.reference_id && <div>Ref: {p.reference_id}</div>}
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  {p.allocations.length === 0
                    ? p.is_voided
                      ? 'Voided'
                      : `Unallocated Advance (${formatINR(p.unallocated_amount)})`
                    : p.allocations.map((a) => `${a.target}: ${formatINR(a.allocated_amount)}`).join(', ')}
                </td>
                <td className="px-4 py-3 text-right font-bold text-slate-900">
                  {formatINR(p.amount)}
                </td>
                <td className="px-4 py-3">
                  <StatusBadge status={p.is_voided ? 'voided' : 'paid'} label={p.is_voided ? 'Voided' : 'Recorded'} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
