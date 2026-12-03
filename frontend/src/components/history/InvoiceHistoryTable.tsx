import React from 'react';
import { Download, MessageSquare } from 'lucide-react';
import { EmptyState } from '../EmptyState';
import { StatusBadge } from '../StatusBadge';
import { MonthlyBill } from '../../types';
import { formatINR, formatLitres } from '../../utils/format';

interface InvoiceHistoryTableProps {
  bills: MonthlyBill[];
  onDownloadPdf?: (bill: MonthlyBill) => void;
  onShareWhatsApp?: (bill: MonthlyBill) => void;
}

export const InvoiceHistoryTable: React.FC<InvoiceHistoryTableProps> = ({
  bills,
  onDownloadPdf,
  onShareWhatsApp,
}) => {
  if (bills.length === 0) {
    return (
      <EmptyState
        title="No invoices generated yet"
        description="Monthly invoices generated for this customer will appear here."
      />
    );
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3 text-left">Invoice</th>
              <th className="px-4 py-3 text-left">Period</th>
              <th className="px-4 py-3 text-right">Milk</th>
              <th className="px-4 py-3 text-right">Charges</th>
              <th className="px-4 py-3 text-right">Prev Due</th>
              <th className="px-4 py-3 text-right">Paid</th>
              <th className="px-4 py-3 text-right">Balance</th>
              <th className="px-4 py-3 text-left">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {bills.map((b) => (
              <tr key={b.id} className={!b.is_current ? 'bg-slate-50/70 text-slate-400' : ''}>
                <td className="px-4 py-3">
                  <div className="font-semibold text-slate-900">{b.invoice_number}</div>
                  <div className="text-[11px] text-slate-500">
                    v{b.version} {!b.is_current ? '(Superseded)' : ''}
                  </div>
                </td>
                <td className="px-4 py-3 text-slate-700">
                  {b.billing_year}-{String(b.billing_month).padStart(2, '0')}
                </td>
                <td className="px-4 py-3 text-right">{formatLitres(b.total_litres)}</td>
                <td className="px-4 py-3 text-right font-medium">
                  {formatINR(b.milk_charges)}
                </td>
                <td className="px-4 py-3 text-right">{formatINR(b.previous_balance)}</td>
                <td className="px-4 py-3 text-right text-emerald-700 font-medium">
                  {formatINR(b.amount_paid)}
                </td>
                <td className="px-4 py-3 text-right font-bold text-slate-900">
                  {formatINR(b.balance_due)}
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1">
                    <StatusBadge status={b.status} />
                    {b.is_current && <StatusBadge status={b.payment_status} />}
                  </div>
                </td>
                <td className="px-4 py-3 text-right">
                  <div className="flex justify-end gap-1">
                    {onDownloadPdf && b.status !== 'draft' && (
                      <button
                        type="button"
                        onClick={() => onDownloadPdf(b)}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-brand-700"
                        title="Download PDF Invoice"
                      >
                        <Download className="h-4 w-4" />
                      </button>
                    )}
                    {onShareWhatsApp && b.is_current && b.status !== 'draft' && (
                      <button
                        type="button"
                        onClick={() => onShareWhatsApp(b)}
                        className="rounded-lg p-1.5 text-emerald-600 hover:bg-emerald-50 hover:text-emerald-700"
                        title="Share invoice via WhatsApp"
                      >
                        <MessageSquare className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
