import React from 'react';
import { Calendar, MapPin, Phone, UserCheck } from 'lucide-react';
import { StatusBadge } from '../StatusBadge';
import { Customer } from '../../types';
import { formatINR } from '../../utils/format';

interface CustomerProfileHeaderProps {
  customer: Customer;
  showPrice?: boolean;
  actions?: React.ReactNode;
}

export const CustomerProfileHeader: React.FC<CustomerProfileHeaderProps> = ({
  customer,
  showPrice = true,
  actions,
}) => {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-xl font-bold text-slate-900">{customer.full_name}</h2>
            <span className="rounded-lg bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-700">
              {customer.customer_code}
            </span>
            <StatusBadge
              status={
                customer.is_deleted
                  ? 'archived'
                  : customer.is_active
                    ? 'active'
                    : 'inactive'
              }
              label={customer.is_deleted ? 'Archived' : undefined}
            />
          </div>

          <div className="flex flex-wrap gap-x-5 gap-y-1.5 text-sm text-slate-600">
            <span className="inline-flex items-center gap-1.5">
              <Phone className="h-3.5 w-3.5 text-slate-400" />
              {customer.whatsapp_number}
              {customer.alternate_phone ? ` / ${customer.alternate_phone}` : ''}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 text-slate-400" />
              {customer.area ? `${customer.area} • ` : ''}
              {customer.address}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <UserCheck className="h-3.5 w-3.5 text-slate-400" />
              Staff: {customer.assigned_staff?.full_name || 'Unassigned'}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Calendar className="h-3.5 w-3.5 text-slate-400" />
              Started: {customer.service_start_date}
              {customer.service_end_date ? ` • Ended: ${customer.service_end_date}` : ''}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
            <span className="rounded-lg border border-brand-200 bg-brand-50 px-2.5 py-1 font-semibold text-brand-800">
              {customer.milk_type?.name || 'Milk'}
              {showPrice ? ` • ${formatINR(customer.current_price_per_litre)}/L` : ''}
            </span>
            {customer.morning_enabled && (
              <span className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1 font-medium text-amber-800">
                Morning Enabled
              </span>
            )}
            {customer.evening_enabled && (
              <span className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 font-medium text-indigo-800">
                Evening Enabled
              </span>
            )}
          </div>
        </div>

        {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
      </div>
    </div>
  );
};
