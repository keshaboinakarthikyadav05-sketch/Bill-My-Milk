import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { AvailableMonthItem } from '../../types';
import { formatLitres } from '../../utils/format';

const MONTH_NAMES = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

interface MonthYearSelectorProps {
  year: number;
  month: number;
  onChange: (year: number, month: number) => void;
  availableMonths?: AvailableMonthItem[];
}

export const MonthYearSelector: React.FC<MonthYearSelectorProps> = ({
  year,
  month,
  onChange,
  availableMonths = [],
}) => {
  const goPrev = () => {
    if (month === 1) {
      onChange(year - 1, 12);
    } else {
      onChange(year, month - 1);
    }
  };

  const goNext = () => {
    if (month === 12) {
      onChange(year + 1, 1);
    } else {
      onChange(year, month + 1);
    }
  };

  const yearOptions = Array.from(
    new Set([year - 1, year, year + 1, ...availableMonths.map((a) => a.year)])
  ).sort((a, b) => b - a);

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={goPrev}
            aria-label="Previous month"
            className="rounded-xl border border-slate-300 bg-white p-2 text-slate-600 hover:bg-slate-50"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>

          <select
            aria-label="Select month"
            value={month}
            onChange={(e) => onChange(year, Number(e.target.value))}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-900"
          >
            {MONTH_NAMES.map((name, idx) => (
              <option key={name} value={idx + 1}>
                {name}
              </option>
            ))}
          </select>

          <select
            aria-label="Select year"
            value={year}
            onChange={(e) => onChange(Number(e.target.value), month)}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-900"
          >
            {yearOptions.map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={goNext}
            aria-label="Next month"
            className="rounded-xl border border-slate-300 bg-white p-2 text-slate-600 hover:bg-slate-50"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>

        <div className="text-xs text-slate-500">
          Showing month:{' '}
          <span className="font-semibold text-slate-900">
            {MONTH_NAMES[month - 1]} {year}
          </span>
        </div>
      </div>

      {availableMonths.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pt-1">
          {availableMonths.slice(0, 8).map((item) => {
            const active = item.year === year && item.month === month;
            return (
              <button
                key={`${item.year}-${item.month}`}
                type="button"
                onClick={() => onChange(item.year, item.month)}
                className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                  active
                    ? 'border-brand-600 bg-brand-50 text-brand-800 font-semibold'
                    : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100'
                }`}
              >
                {item.label} • {formatLitres(item.total_litres)}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
};
