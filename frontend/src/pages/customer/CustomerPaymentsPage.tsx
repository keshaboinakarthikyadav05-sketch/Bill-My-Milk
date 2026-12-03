import React, { useEffect, useState } from 'react';
import { DataTable, Column } from '../../components/DataTable';
import { EmptyState } from '../../components/EmptyState';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { useToast } from '../../context/ToastContext';
import { api, extractApiError } from '../../services/api';
import { PaymentRecord } from '../../types';
import { formatINR } from '../../utils/format';

export const CustomerPaymentsPage: React.FC = () => {
  const { showToast } = useToast();
  const [payments, setPayments] = useState<PaymentRecord[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get('/customer-portal/payments')
      .then((resp) => setPayments(resp.data?.data ?? []))
      .catch((err) => showToast(extractApiError(err), 'error'))
      .finally(() => setLoading(false));
  }, [showToast]);

  const columns: Column<PaymentRecord>[] = [
    {
      key: 'num',
      header: 'Receipt No',
      render: (p) => <span className="font-semibold text-slate-900">{p.payment_number}</span>,
    },
    {
      key: 'date',
      header: 'Payment Date',
      render: (p) => p.payment_date,
    },
    {
      key: 'method',
      header: 'Method',
      render: (p) => (
        <div>
          <span className="font-medium uppercase">{p.payment_method.replace('_', ' ')}</span>
          {p.reference_id && (
            <div className="text-xs text-slate-500">Ref: {p.reference_id}</div>
          )}
        </div>
      ),
    },
    {
      key: 'alloc',
      header: 'Applied To',
      render: (p) =>
        p.allocations.length > 0
          ? p.allocations.map((a) => `${a.target} (${formatINR(a.allocated_amount)})`).join(', ')
          : 'Advance Credit',
    },
    {
      key: 'amount',
      header: 'Amount Paid',
      align: 'right',
      render: (p) => <span className="font-bold text-brand-700">{formatINR(p.amount)}</span>,
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Payment History</h1>
        <p className="text-sm text-slate-500">
          Verified receipts and invoice allocations recorded on your account.
        </p>
      </div>
      {loading ? (
        <LoadingSpinner />
      ) : payments.length === 0 ? (
        <EmptyState
          title="No payments recorded yet"
          description="Your payment receipts will appear here once recorded."
        />
      ) : (
        <DataTable columns={columns} rows={payments} rowKey={(p) => p.id} />
      )}
    </div>
  );
};
