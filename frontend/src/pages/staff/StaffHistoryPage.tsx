import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, History, MapPin, Phone, Search } from 'lucide-react';
import { EmptyState } from '../../components/EmptyState';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { StatusBadge } from '../../components/StatusBadge';
import { useToast } from '../../context/ToastContext';
import { api, extractApiError } from '../../services/api';
import { Customer } from '../../types';
import { currentMonthYearIST, formatMonthYear } from '../../utils/format';

export const StaffHistoryPage: React.FC = () => {
  const { showToast } = useToast();
  const initialPeriod = currentMonthYearIST();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [search, setSearch] = useState('');
  const [year, setYear] = useState(initialPeriod.year);
  const [month, setMonth] = useState(initialPeriod.month);
  const [loading, setLoading] = useState(true);

  const loadCustomers = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ per_page: '100' });
      if (search.trim()) params.set('q', search.trim());
      const resp = await api.get(`/customers?${params.toString()}`);
      setCustomers(resp.data?.data ?? []);
    } catch (err) {
      showToast(extractApiError(err, 'Failed to load assigned customers.'), 'error');
    } finally {
      setLoading(false);
    }
  }, [search, showToast]);

  useEffect(() => {
    loadCustomers();
  }, [loadCustomers]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <div className="text-xs font-medium text-slate-500">
            Staff Portal / Delivery History
          </div>
          <h1 className="mt-0.5 text-2xl font-bold text-slate-900">
            Customer Delivery History
          </h1>
          <p className="text-sm text-slate-500">
            Select an assigned customer to inspect full monthly morning &amp; evening records and
            prior dues for {formatMonthYear(year, month)}.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            aria-label="Month"
            value={month}
            onChange={(e) => setMonth(Number(e.target.value))}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
          >
            {Array.from({ length: 12 }, (_, idx) => idx + 1).map((m) => (
              <option key={m} value={m}>
                {formatMonthYear(year, m).split(' ')[0]}
              </option>
            ))}
          </select>
          <select
            aria-label="Year"
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
          >
            {[initialPeriod.year - 1, initialPeriod.year, initialPeriod.year + 1].map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="relative">
        <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search assigned customers by name, customer code, area, or WhatsApp..."
          className="w-full rounded-2xl border border-slate-300 bg-white py-2.5 pl-10 pr-4 text-sm focus:border-brand-600 focus:outline-none"
        />
      </div>

      {loading ? (
        <LoadingSpinner label="Loading assigned customers..." />
      ) : customers.length === 0 ? (
        <EmptyState
          title="No assigned customers found"
          description="No assigned customers match your search, or no route customers are assigned to you yet."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {customers.map((c) => (
            <div
              key={c.id}
              className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-brand-300"
            >
              <div className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-bold text-slate-900">{c.full_name}</div>
                    <div className="text-xs font-mono text-slate-500">{c.customer_code}</div>
                  </div>
                  <StatusBadge status={c.is_active ? 'active' : 'inactive'} />
                </div>

                <div className="space-y-1 text-xs text-slate-600">
                  <div className="flex items-center gap-1.5">
                    <Phone className="h-3.5 w-3.5 text-slate-400" />
                    <span>{c.whatsapp_number}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <MapPin className="h-3.5 w-3.5 text-slate-400" />
                    <span className="truncate">{c.area || c.address}</span>
                  </div>
                </div>

                <div className="flex flex-wrap gap-1.5 pt-1 text-[11px] font-medium">
                  <span className="rounded-lg bg-slate-100 px-2 py-0.5 text-slate-700">
                    {c.milk_type?.name || 'Milk'}
                  </span>
                  {c.morning_enabled && (
                    <span className="rounded-lg bg-amber-50 px-2 py-0.5 text-amber-800">
                      Morning
                    </span>
                  )}
                  {c.evening_enabled && (
                    <span className="rounded-lg bg-indigo-50 px-2 py-0.5 text-indigo-800">
                      Evening
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 flex justify-end">
                <Link
                  to={`/staff/history/${c.id}?year=${year}&month=${month}`}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-brand-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-brand-800"
                >
                  <History className="h-3.5 w-3.5" /> View History <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
