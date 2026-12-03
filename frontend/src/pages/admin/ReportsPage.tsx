import React, { useState } from 'react';
import { Download, FileSpreadsheet } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import { downloadBlobFromApi, extractApiError } from '../../services/api';
import { currentMonthYearIST, MONTH_NAMES, todayIST } from '../../utils/format';

const REPORTS = [
  {
    type: 'daily_delivery',
    title: 'Daily Milk Delivery',
    description: 'All morning and evening deliveries for the selected date.',
    mode: 'date',
  },
  {
    type: 'morning_delivery',
    title: 'Morning Delivery',
    description: 'Morning shift quantity, status, and revenue breakdown.',
    mode: 'date',
  },
  {
    type: 'evening_delivery',
    title: 'Evening Delivery',
    description: 'Evening shift quantity, status, and revenue breakdown.',
    mode: 'date',
  },
  {
    type: 'monthly_consumption',
    title: 'Monthly Customer Consumption',
    description: 'Per-customer morning, evening, total litres, and monthly charges.',
    mode: 'month',
  },
  {
    type: 'customer_billing',
    title: 'Customer-Wise Billing',
    description: 'Generated invoices, previous balances, adjustments, and dues.',
    mode: 'month',
  },
  {
    type: 'payment_collection',
    title: 'Payment Collection',
    description: 'Verified payments collected across Cash, UPI, and Bank Transfer.',
    mode: 'month',
  },
  {
    type: 'pending_balances',
    title: 'Pending Balances',
    description: 'All customer accounts with positive outstanding dues as of today.',
    mode: 'none',
  },
  {
    type: 'staff_performance',
    title: 'Staff Performance',
    description: 'Assigned counts, daily completion rates, and monthly litres delivered.',
    mode: 'both',
  },
  {
    type: 'milk_type_totals',
    title: 'Milk Type Totals',
    description: 'Total litres and revenue grouped by cow, buffalo, and custom milk types.',
    mode: 'month',
  },
] as const;

export const ReportsPage: React.FC = () => {
  const { showToast } = useToast();
  const cur = currentMonthYearIST();
  const [targetDate, setTargetDate] = useState(todayIST());
  const [year, setYear] = useState(cur.year);
  const [month, setMonth] = useState(cur.month);
  const [downloading, setDownloading] = useState<string | null>(null);

  const handleDownload = async (reportType: string) => {
    setDownloading(reportType);
    try {
      const params = new URLSearchParams({
        type: reportType,
        date: targetDate,
        year: String(year),
        month: String(month),
      });
      await downloadBlobFromApi(
        `/reports/excel?${params.toString()}`,
        `bill_my_milk_${reportType}.xlsx`
      );
      showToast('Excel report downloaded.');
    } catch (err) {
      showToast(extractApiError(err, 'Failed to download report.'), 'error');
    } finally {
      setDownloading(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Excel Reports</h1>
        <p className="text-sm text-slate-500">
          Export real PostgreSQL operational and accounting workbooks (.xlsx) via OpenPyXL.
        </p>
      </div>

      <div className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:grid-cols-3">
        <div>
          <label className="block text-xs font-semibold text-slate-600">Target Date</label>
          <input
            type="date"
            value={targetDate}
            onChange={(e) => setTargetDate(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600">Billing Month</label>
          <select
            value={month}
            onChange={(e) => setMonth(Number(e.target.value))}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          >
            {MONTH_NAMES.map((m, i) => (
              <option key={m} value={i + 1}>
                {m}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-600">Year</label>
          <input
            type="number"
            min={2020}
            max={2100}
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
            className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {REPORTS.map((r) => (
          <div
            key={r.type}
            className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <div>
              <div className="flex items-center gap-2.5">
                <div className="rounded-xl bg-brand-50 p-2 text-brand-700">
                  <FileSpreadsheet className="h-5 w-5" />
                </div>
                <h2 className="text-base font-bold text-slate-900">{r.title}</h2>
              </div>
              <p className="mt-2 text-sm text-slate-600">{r.description}</p>
            </div>
            <button
              type="button"
              disabled={downloading === r.type}
              onClick={() => handleDownload(r.type)}
              className="mt-4 inline-flex items-center justify-center gap-2 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
            >
              <Download className="h-4 w-4" />
              {downloading === r.type ? 'Generating...' : 'Export Excel (.xlsx)'}
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};
