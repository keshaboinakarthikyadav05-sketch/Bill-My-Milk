import React from 'react';
import { AlertCircle, CheckCircle2, Clock, Edit3, History, Minus } from 'lucide-react';
import { DeliveryRecord, MonthlyHistoryDayRow, SessionDayState } from '../../types';
import { formatINR, formatLitres } from '../../utils/format';

interface DailyConsumptionTableProps {
  days: MonthlyHistoryDayRow[];
  showFinancials?: boolean;
  canCorrect?: boolean;
  onCorrectDelivery?: (record: DeliveryRecord) => void;
  onViewAudit?: (record: DeliveryRecord) => void;
}

const renderSessionCell = (
  state: SessionDayState,
  record: DeliveryRecord | null,
  canCorrect: boolean,
  onCorrectDelivery?: (record: DeliveryRecord) => void,
  onViewAudit?: (record: DeliveryRecord) => void
) => {
  if (state === 'not_scheduled') {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-slate-400">
        <Minus className="h-3 w-3" /> Off Schedule
      </span>
    );
  }
  if (state === 'upcoming') {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-slate-400">
        <Clock className="h-3 w-3" /> Upcoming
      </span>
    );
  }
  if (state === 'missing') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800">
        <AlertCircle className="h-3 w-3" /> Missing
      </span>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {state === 'delivered' && record ? (
        <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-800">
          <CheckCircle2 className="h-3 w-3" /> {formatLitres(record.quantity_litres)}
        </span>
      ) : (
        <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
          Not Taken
        </span>
      )}

      {record?.is_corrected && (
        <span
          className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700"
          title={record.correction_reason || 'Corrected by admin'}
        >
          Edited
        </span>
      )}

      {canCorrect && record && onCorrectDelivery && (
        <button
          type="button"
          onClick={() => onCorrectDelivery(record)}
          className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-brand-700"
          title="Edit / Correct delivery"
        >
          <Edit3 className="h-3.5 w-3.5" />
        </button>
      )}
      {canCorrect && record && onViewAudit && (
        <button
          type="button"
          onClick={() => onViewAudit(record)}
          className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-800"
          title="View audit history"
        >
          <History className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
};

export const DailyConsumptionTable: React.FC<DailyConsumptionTableProps> = ({
  days,
  showFinancials = true,
  canCorrect = false,
  onCorrectDelivery,
  onViewAudit,
}) => {
  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
            <tr>
              <th className="px-4 py-3 text-left">Date</th>
              <th className="px-4 py-3 text-left">Morning</th>
              <th className="px-4 py-3 text-left">Evening</th>
              <th className="px-4 py-3 text-right">Day Total</th>
              {showFinancials && <th className="px-4 py-3 text-right">Rate</th>}
              {showFinancials && <th className="px-4 py-3 text-right">Amount</th>}
              <th className="px-4 py-3 text-left">Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {days.map((day) => {
              const notes = [day.morning?.notes, day.evening?.notes]
                .filter(Boolean)
                .join(' • ');
              return (
                <tr
                  key={day.date}
                  className={!day.in_service ? 'bg-slate-50/50 text-slate-400' : 'hover:bg-slate-50/70'}
                >
                  <td className="px-4 py-2.5 whitespace-nowrap">
                    <span className="font-semibold text-slate-900">{day.date}</span>{' '}
                    <span className="text-xs text-slate-500">({day.weekday})</span>
                  </td>
                  <td className="px-4 py-2.5">
                    {renderSessionCell(
                      day.morning_state,
                      day.morning,
                      canCorrect,
                      onCorrectDelivery,
                      onViewAudit
                    )}
                  </td>
                  <td className="px-4 py-2.5">
                    {renderSessionCell(
                      day.evening_state,
                      day.evening,
                      canCorrect,
                      onCorrectDelivery,
                      onViewAudit
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-right font-semibold text-slate-900">
                    {day.day_total_ml > 0 ? formatLitres(day.day_total_litres) : '0.000 L'}
                  </td>
                  {showFinancials && (
                    <td className="px-4 py-2.5 text-right text-xs text-slate-600">
                      {day.effective_price_per_litre
                        ? `${formatINR(day.effective_price_per_litre)}/L`
                        : '-'}
                    </td>
                  )}
                  {showFinancials && (
                    <td className="px-4 py-2.5 text-right font-semibold text-slate-900">
                      {formatINR(day.day_charge)}
                    </td>
                  )}
                  <td className="px-4 py-2.5 text-xs text-slate-600">{notes || '-'}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
