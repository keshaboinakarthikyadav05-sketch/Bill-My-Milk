import React, { useCallback, useEffect, useState } from 'react';
import { AlertCircle } from 'lucide-react';
import { EmptyState } from '../../components/EmptyState';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { Modal } from '../../components/Modal';
import { StatusBadge } from '../../components/StatusBadge';
import { useToast } from '../../context/ToastContext';
import { api, extractApiError } from '../../services/api';
import { CorrectionRequest } from '../../types';
import {
  currentMonthYearIST,
  formatINR,
  formatLitres,
  formatMonthYear,
  MONTH_NAMES,
} from '../../utils/format';

interface DayConsumption {
  date: string;
  morning_id: string | null;
  evening_id: string | null;
  morning_ml: number;
  morning_status: string | null;
  evening_ml: number;
  evening_status: string | null;
  total_ml: number;
  morning_litres: string;
  evening_litres: string;
  total_litres: string;
  applicable_price_per_litre: string;
  daily_charge: string;
  is_corrected: boolean;
}

export const CustomerConsumptionPage: React.FC = () => {
  const { showToast } = useToast();
  const cur = currentMonthYearIST();
  const [year, setYear] = useState(cur.year);
  const [month, setMonth] = useState(cur.month);
  const [days, setDays] = useState<DayConsumption[]>([]);
  const [summary, setSummary] = useState<{
    morning_litres: string;
    evening_litres: string;
    total_litres: string;
    total_charge: string;
  } | null>(null);
  const [requests, setRequests] = useState<CorrectionRequest[]>([]);
  const [loading, setLoading] = useState(true);

  const [reqOpen, setReqOpen] = useState(false);
  const [reqForm, setReqForm] = useState({
    consumption_id: '' as string | null,
    requested_date: '',
    session: 'morning' as 'morning' | 'evening',
    requested_status: 'delivered' as 'delivered' | 'not_taken',
    requested_quantity_ml: 1000,
    reason: '',
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [consResp, reqResp] = await Promise.all([
        api.get(`/customer-portal/consumption?year=${year}&month=${month}`),
        api.get('/correction-requests?per_page=20'),
      ]);
      setDays(consResp.data?.data?.days ?? []);
      setSummary(consResp.data?.data?.summary ?? null);
      setRequests(reqResp.data?.data ?? []);
    } catch (err) {
      showToast(extractApiError(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [year, month, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openCorrectionModal = (day: DayConsumption) => {
    setReqForm({
      consumption_id: day.morning_id || day.evening_id || null,
      requested_date: day.date,
      session: day.morning_id ? 'morning' : 'evening',
      requested_status: 'delivered',
      requested_quantity_ml: day.morning_ml || day.evening_ml || 1000,
      reason: '',
    });
    setReqOpen(true);
  };

  const submitRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/correction-requests', {
        consumption_id: reqForm.consumption_id || null,
        requested_date: reqForm.requested_date,
        session: reqForm.session,
        requested_status: reqForm.requested_status,
        requested_quantity_ml:
          reqForm.requested_status === 'not_taken' ? 0 : Number(reqForm.requested_quantity_ml),
        reason: reqForm.reason,
      });
      showToast('Correction request submitted for administrator review.');
      setReqOpen(false);
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Daily Milk Consumption</h1>
          <p className="text-sm text-slate-500">
            Morning &amp; evening deliveries for {formatMonthYear(year, month)}.
          </p>
        </div>
        <div className="flex gap-2">
          <select
            value={month}
            onChange={(e) => setMonth(Number(e.target.value))}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {MONTH_NAMES.map((m, idx) => (
              <option key={m} value={idx + 1}>
                {m}
              </option>
            ))}
          </select>
          <input
            type="number"
            min={2020}
            max={2100}
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
            className="w-24 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
          />
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-2 gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:grid-cols-4">
          <div>
            <div className="text-xs text-slate-500">Morning Total</div>
            <div className="text-lg font-bold">{formatLitres(summary.morning_litres)}</div>
          </div>
          <div>
            <div className="text-xs text-slate-500">Evening Total</div>
            <div className="text-lg font-bold">{formatLitres(summary.evening_litres)}</div>
          </div>
          <div>
            <div className="text-xs text-slate-500">Monthly Total</div>
            <div className="text-lg font-bold text-brand-700">
              {formatLitres(summary.total_litres)}
            </div>
          </div>
          <div>
            <div className="text-xs text-slate-500">Milk Charges</div>
            <div className="text-lg font-bold text-slate-900">
              {formatINR(summary.total_charge)}
            </div>
          </div>
        </div>
      )}

      {loading ? (
        <LoadingSpinner />
      ) : days.length === 0 ? (
        <EmptyState
          title="No deliveries recorded for this month"
          description="Select another month or check back after your daily milk delivery."
        />
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3 text-left">Date</th>
                <th className="px-4 py-3 text-right">Morning</th>
                <th className="px-4 py-3 text-right">Evening</th>
                <th className="px-4 py-3 text-right">Total</th>
                <th className="px-4 py-3 text-right">Rate/L</th>
                <th className="px-4 py-3 text-right">Charge</th>
                <th className="px-4 py-3 text-right">Issue?</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {days.map((d) => (
                <tr key={d.date}>
                  <td className="px-4 py-3 font-semibold text-slate-900">{d.date}</td>
                  <td className="px-4 py-3 text-right">
                    {d.morning_status === 'not_taken'
                      ? 'Not Taken'
                      : d.morning_status
                      ? formatLitres(d.morning_litres)
                      : '-'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {d.evening_status === 'not_taken'
                      ? 'Not Taken'
                      : d.evening_status
                      ? formatLitres(d.evening_litres)
                      : '-'}
                  </td>
                  <td className="px-4 py-3 text-right font-semibold">
                    {formatLitres(d.total_litres)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {formatINR(d.applicable_price_per_litre)}
                  </td>
                  <td className="px-4 py-3 text-right font-bold text-slate-900">
                    {formatINR(d.daily_charge)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => openCorrectionModal(d)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                    >
                      <AlertCircle className="h-3.5 w-3.5" /> Request Fix
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Customer's submitted correction requests */}
      {requests.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="mb-3 text-base font-bold text-slate-900">
            My Correction Requests
          </h2>
          <div className="divide-y divide-slate-100 text-sm">
            {requests.map((r) => (
              <div key={r.id} className="flex items-center justify-between py-2.5">
                <div>
                  <div className="font-semibold">
                    {r.requested_date} ({r.session}) →{' '}
                    {r.requested_status === 'not_taken'
                      ? 'Not Taken'
                      : `${r.requested_quantity_ml} ml`}
                  </div>
                  <div className="text-xs text-slate-500">
                    {r.reason}
                    {r.review_notes ? ` • Admin note: ${r.review_notes}` : ''}
                  </div>
                </div>
                <StatusBadge status={r.status} />
              </div>
            ))}
          </div>
        </div>
      )}

      <Modal
        open={reqOpen}
        onClose={() => setReqOpen(false)}
        title="Request Delivery Correction"
        subtitle="Your request is reviewed by the dairy administrator."
      >
        <form onSubmit={submitRequest} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700">Date</label>
              <input
                required
                type="date"
                value={reqForm.requested_date}
                onChange={(e) => setReqForm({ ...reqForm, requested_date: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Session</label>
              <select
                value={reqForm.session}
                onChange={(e) =>
                  setReqForm({
                    ...reqForm,
                    session: e.target.value as 'morning' | 'evening',
                  })
                }
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="morning">Morning</option>
                <option value="evening">Evening</option>
              </select>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Correct Status
              </label>
              <select
                value={reqForm.requested_status}
                onChange={(e) =>
                  setReqForm({
                    ...reqForm,
                    requested_status: e.target.value as 'delivered' | 'not_taken',
                  })
                }
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="delivered">Delivered</option>
                <option value="not_taken">Not Taken</option>
              </select>
            </div>
            {reqForm.requested_status === 'delivered' && (
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Correct Quantity (ml)
                </label>
                <input
                  required
                  type="number"
                  min={1}
                  value={reqForm.requested_quantity_ml}
                  onChange={(e) =>
                    setReqForm({
                      ...reqForm,
                      requested_quantity_ml: Number(e.target.value),
                    })
                  }
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            )}
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Reason *</label>
            <textarea
              required
              minLength={5}
              rows={3}
              value={reqForm.reason}
              onChange={(e) => setReqForm({ ...reqForm, reason: e.target.value })}
              placeholder="Explain what needs correction..."
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setReqOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-sm"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-xl bg-brand-700 px-5 py-2 text-sm font-semibold text-white"
            >
              Submit Request
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
