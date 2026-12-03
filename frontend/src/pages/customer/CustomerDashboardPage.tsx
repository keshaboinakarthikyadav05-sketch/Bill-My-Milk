import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, IndianRupee, MapPin, Milk, Receipt } from 'lucide-react';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { StatusBadge } from '../../components/StatusBadge';
import { useToast } from '../../context/ToastContext';
import { api, downloadBlobFromApi, extractApiError } from '../../services/api';
import { Customer, MonthlyBill } from '../../types';
import { formatINR, formatLitres, formatMonthYear } from '../../utils/format';

interface CustomerDashboardData {
  profile: Customer;
  current_month: {
    year: number;
    month: number;
    total_litres: string;
    charges: string;
  };
  previous_outstanding_balance: string;
  payments_made: string;
  current_balance: string;
  latest_invoice: MonthlyBill | null;
  payment_status: string;
}

export const CustomerDashboardPage: React.FC = () => {
  const { showToast } = useToast();
  const [data, setData] = useState<CustomerDashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    api
      .get('/customer-portal/dashboard')
      .then((resp) => {
        if (active) setData(resp.data?.data ?? null);
      })
      .catch((err) => showToast(extractApiError(err), 'error'))
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [showToast]);

  if (loading) return <LoadingSpinner label="Loading your milk account..." />;
  if (!data) return null;

  const { profile } = data;

  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-brand-900 p-6 text-white shadow-sm">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-brand-200">
              {profile.customer_code} • {profile.milk_type?.name}
            </div>
            <h1 className="mt-1 text-2xl font-extrabold">{profile.full_name}</h1>
            <div className="mt-1 flex items-center gap-1.5 text-sm text-brand-100">
              <MapPin className="h-4 w-4 shrink-0" />
              <span>{profile.address}</span>
            </div>
          </div>
          <div className="rounded-xl bg-white/10 px-4 py-3 text-right">
            <div className="text-xs text-brand-200">Current Rate</div>
            <div className="text-xl font-bold">
              {formatINR(profile.current_price_per_litre)} / L
            </div>
          </div>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>{formatMonthYear(data.current_month.year, data.current_month.month)}</span>
            <Milk className="h-4 w-4 text-brand-700" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {formatLitres(data.current_month.total_litres)}
          </div>
          <div className="mt-1 text-xs text-slate-500">
            Charges: {formatINR(data.current_month.charges)}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Previous Balance</span>
            <Receipt className="h-4 w-4 text-brand-700" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {formatINR(data.previous_outstanding_balance)}
          </div>
          <div className="mt-1 text-xs text-slate-500">Carried prior dues</div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Payments Made</span>
            <IndianRupee className="h-4 w-4 text-brand-700" />
          </div>
          <div className="mt-2 text-2xl font-bold text-brand-700">
            {formatINR(data.payments_made)}
          </div>
          <div className="mt-1 text-xs text-slate-500">Total credited</div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Current Balance</span>
            <StatusBadge status={data.payment_status} />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {formatINR(data.current_balance)}
          </div>
          <div className="mt-1 text-xs text-slate-500">Billed outstanding</div>
        </div>
      </div>

      {/* Latest Invoice */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-base font-bold text-slate-900">Latest Monthly Invoice</h2>
            {data.latest_invoice ? (
              <p className="mt-1 text-sm text-slate-600">
                {data.latest_invoice.invoice_number} •{' '}
                {formatMonthYear(
                  data.latest_invoice.billing_year,
                  data.latest_invoice.billing_month
                )}{' '}
                • Amount Due: <strong>{formatINR(data.latest_invoice.balance_due)}</strong>
              </p>
            ) : (
              <p className="mt-1 text-sm text-slate-500">
                No monthly invoice has been generated yet.
              </p>
            )}
          </div>
          <div className="flex gap-2">
            <Link
              to="/customer/consumption"
              className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              View Daily Milk Log
            </Link>
            {data.latest_invoice && (
              <button
                type="button"
                onClick={() =>
                  downloadBlobFromApi(
                    `/invoices/${data.latest_invoice!.id}/download`,
                    `${data.latest_invoice!.invoice_number}.pdf`
                  ).catch((e) => showToast(extractApiError(e), 'error'))
                }
                className="inline-flex items-center gap-2 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800"
              >
                <Download className="h-4 w-4" /> Download PDF
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
