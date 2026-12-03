import React from 'react';
import { CustomerMonthlyHistoryResponse } from '../../types';
import { formatINR, formatLitres } from '../../utils/format';

interface MonthlyConsumptionSummaryProps {
  summary: CustomerMonthlyHistoryResponse['summary'];
  showCharges?: boolean;
}

export const MonthlyConsumptionSummary: React.FC<MonthlyConsumptionSummaryProps> = ({
  summary,
  showCharges = true,
}) => {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="text-xs font-medium text-slate-500">Morning Milk</div>
        <div className="mt-1 text-xl font-bold text-slate-900">
          {formatLitres(summary.morning_litres)}
        </div>
      </div>
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="text-xs font-medium text-slate-500">Evening Milk</div>
        <div className="mt-1 text-xl font-bold text-slate-900">
          {formatLitres(summary.evening_litres)}
        </div>
      </div>
      <div className="rounded-2xl border border-brand-200 bg-brand-50/70 p-4 shadow-sm">
        <div className="text-xs font-medium text-brand-700">Total Monthly Milk</div>
        <div className="mt-1 text-xl font-bold text-brand-900">
          {formatLitres(summary.total_litres)}
        </div>
      </div>
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="text-xs font-medium text-slate-500">Delivery Coverage</div>
        <div className="mt-1 text-xl font-bold text-slate-900">
          {summary.delivered_days} days
        </div>
        <div className="mt-0.5 text-[11px] text-slate-500">
          {summary.not_taken_count} Not Taken • {summary.missing_sessions_count} Missing
        </div>
      </div>
      {showCharges && (
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Month Milk Charges</div>
          <div className="mt-1 text-xl font-bold text-slate-900">
            {formatINR(summary.milk_charges)}
          </div>
        </div>
      )}
    </div>
  );
};
