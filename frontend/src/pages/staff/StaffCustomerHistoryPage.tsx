import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import {
  CustomerProfileHeader,
  DailyConsumptionTable,
  MonthlyConsumptionSummary,
  MonthYearSelector,
  PreviousDuesCard,
} from '../../components/history';
import { EmptyState } from '../../components/EmptyState';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { useToast } from '../../context/ToastContext';
import { api, extractApiError } from '../../services/api';
import { CustomerMonthlyHistoryResponse } from '../../types';
import { currentMonthYearIST } from '../../utils/format';

export const StaffCustomerHistoryPage: React.FC = () => {
  const { customerId } = useParams<{ customerId: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const { showToast } = useToast();

  const fallback = currentMonthYearIST();
  const year = Number(searchParams.get('year')) || fallback.year;
  const month = Number(searchParams.get('month')) || fallback.month;

  const [historyData, setHistoryData] = useState<CustomerMonthlyHistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadMonthlyHistory = useCallback(async () => {
    if (!customerId) return;
    setLoading(true);
    setErrorMsg(null);
    try {
      const resp = await api.get(
        `/customers/${customerId}/monthly-history?year=${year}&month=${month}`
      );
      setHistoryData(resp.data?.data ?? null);
    } catch (err) {
      const msg = extractApiError(err, 'Unable to load customer monthly history.');
      setErrorMsg(msg);
      showToast(msg, 'error');
    } finally {
      setLoading(false);
    }
  }, [customerId, year, month, showToast]);

  useEffect(() => {
    loadMonthlyHistory();
  }, [loadMonthlyHistory]);

  const handlePeriodChange = (newYear: number, newMonth: number) => {
    setSearchParams({ year: String(newYear), month: String(newMonth) });
  };

  if (loading && !historyData) {
    return <LoadingSpinner label="Loading customer monthly history..." />;
  }

  if (errorMsg || !historyData) {
    return (
      <div className="space-y-4">
        <Link
          to="/staff/history"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:text-brand-800"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Assigned Customers
        </Link>
        <EmptyState
          title="History Unavailable"
          description={errorMsg || 'This customer is not accessible from your route account.'}
        />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Breadcrumbs & Back */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs font-medium text-slate-500">
          <Link to="/staff" className="hover:text-brand-700">
            Staff Portal
          </Link>{' '}
          /{' '}
          <Link to="/staff/history" className="hover:text-brand-700">
            Delivery History
          </Link>{' '}
          / <span className="text-slate-700">{historyData.customer.full_name}</span> /{' '}
          <span className="font-semibold text-slate-900">{historyData.period.label}</span>
        </div>

        <Link
          to="/staff/history"
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> All Assigned Customers
        </Link>
      </div>

      <CustomerProfileHeader customer={historyData.customer} showPrice={false} />

      <MonthYearSelector
        year={year}
        month={month}
        onChange={handlePeriodChange}
        availableMonths={historyData.available_months}
      />

      <MonthlyConsumptionSummary summary={historyData.summary} showCharges={false} />

      <PreviousDuesCard balance={historyData.balance_summary} showFullLedger={false} />

      <div className="space-y-2">
        <h3 className="text-base font-bold text-slate-900">
          Daily Deliveries — {historyData.period.label}
        </h3>
        <DailyConsumptionTable
          days={historyData.days}
          showFinancials={false}
          canCorrect={false}
        />
      </div>
    </div>
  );
};
