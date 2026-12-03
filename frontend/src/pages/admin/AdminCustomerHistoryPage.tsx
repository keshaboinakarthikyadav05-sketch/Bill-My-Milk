import React, { useCallback, useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, FileText } from 'lucide-react';
import {
  AuditHistoryTable,
  CustomerProfileHeader,
  DailyConsumptionTable,
  InvoiceHistoryTable,
  MonthlyConsumptionSummary,
  MonthYearSelector,
  PaymentHistoryTable,
  PreviousDuesCard,
} from '../../components/history';
import { EmptyState } from '../../components/EmptyState';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { Modal } from '../../components/Modal';
import { useToast } from '../../context/ToastContext';
import { api, downloadBlobFromApi, extractApiError } from '../../services/api';
import {
  AuditLogEntry,
  CustomerMonthlyHistoryResponse,
  DeliveryRecord,
  MonthlyBill,
  PaymentRecord,
} from '../../types';
import { currentMonthYearIST } from '../../utils/format';

export const AdminCustomerHistoryPage: React.FC = () => {
  const { customerId } = useParams<{ customerId: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const { showToast } = useToast();

  const fallback = currentMonthYearIST();
  const year = Number(searchParams.get('year')) || fallback.year;
  const month = Number(searchParams.get('month')) || fallback.month;

  const [historyData, setHistoryData] = useState<CustomerMonthlyHistoryResponse | null>(null);
  const [invoices, setInvoices] = useState<MonthlyBill[]>([]);
  const [payments, setPayments] = useState<PaymentRecord[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [activeTab, setActiveTab] = useState<'daily' | 'invoices' | 'payments' | 'audit'>('daily');
  const [loading, setLoading] = useState(true);

  const [correcting, setCorrecting] = useState<DeliveryRecord | null>(null);
  const [corrStatus, setCorrStatus] = useState<'delivered' | 'not_taken'>('delivered');
  const [corrMl, setCorrMl] = useState('1000');
  const [corrReason, setCorrReason] = useState('');

  const [auditModal, setAuditModal] = useState<{
    delivery: DeliveryRecord;
    history: Array<{
      id: string;
      action: string;
      reason: string | null;
      before_state: Record<string, unknown> | null;
      after_state: Record<string, unknown> | null;
      created_at: string;
    }>;
  } | null>(null);

  const loadAll = useCallback(async () => {
    if (!customerId) return;
    setLoading(true);
    try {
      const [monthResp, invResp, payResp, auditResp] = await Promise.all([
        api.get(`/customers/${customerId}/monthly-history?year=${year}&month=${month}`),
        api.get(`/customers/${customerId}/invoice-history`),
        api.get(`/customers/${customerId}/payment-history`),
        api.get(`/customers/${customerId}/audit-history`),
      ]);
      setHistoryData(monthResp.data?.data ?? null);
      setInvoices(invResp.data?.data ?? []);
      setPayments(payResp.data?.data ?? []);
      setAuditLogs(auditResp.data?.data ?? []);
    } catch (err) {
      showToast(extractApiError(err, 'Failed to load customer history.'), 'error');
    } finally {
      setLoading(false);
    }
  }, [customerId, year, month, showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handlePeriodChange = (newYear: number, newMonth: number) => {
    setSearchParams({ year: String(newYear), month: String(newMonth) });
  };

  const openCorrection = (r: DeliveryRecord) => {
    setCorrecting(r);
    setCorrStatus(r.status);
    setCorrMl(r.status === 'not_taken' ? '0' : String(r.quantity_ml));
    setCorrReason('');
  };

  const handleCorrectSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!correcting) return;
    try {
      await api.patch(`/deliveries/${correcting.id}/correct`, {
        status: corrStatus,
        quantity_ml: corrStatus === 'not_taken' ? 0 : Number(corrMl),
        reason: corrReason,
      });
      showToast('Delivery corrected and logged in audit trail.');
      setCorrecting(null);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to correct delivery.'), 'error');
    }
  };

  const openDeliveryAudit = async (r: DeliveryRecord) => {
    try {
      const resp = await api.get(`/deliveries/${r.id}/audit`);
      setAuditModal(resp.data?.data ?? null);
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleShareWhatsApp = async (bill: MonthlyBill) => {
    try {
      const resp = await api.post('/whatsapp/send-invoice', { bill_id: bill.id });
      const log = resp.data?.data;
      if (log?.status === 'not_configured') {
        showToast(
          log.error_message ||
            'WhatsApp integration is not configured. Please configure your official Meta Business Cloud API credentials.',
          'info'
        );
      } else if (log?.status === 'failed') {
        showToast(log.error_message || 'WhatsApp delivery failed.', 'error');
      } else {
        showToast(`Invoice ${bill.invoice_number} sent via WhatsApp.`);
      }
    } catch (err) {
      showToast(extractApiError(err, 'Failed to share invoice via WhatsApp.'), 'error');
    }
  };

  if (loading && !historyData) {
    return <LoadingSpinner label="Loading customer history and ledger..." />;
  }

  if (!historyData) {
    return (
      <div className="space-y-4">
        <Link
          to={`/admin/deliveries?year=${year}&month=${month}`}
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Deliveries &amp; Audit
        </Link>
        <EmptyState title="Customer not found" description="Check the link or return to customer list." />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Breadcrumbs & Back */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs font-medium text-slate-500">
          <Link to="/admin" className="hover:text-brand-700">
            Admin Portal
          </Link>{' '}
          /{' '}
          <Link
            to={`/admin/deliveries?year=${year}&month=${month}`}
            className="hover:text-brand-700"
          >
            Deliveries &amp; Audit
          </Link>{' '}
          / <span className="text-slate-700">{historyData.customer.full_name}</span> /{' '}
          <span className="font-semibold text-slate-900">{historyData.period.label}</span>
        </div>

        <Link
          to={`/admin/deliveries?year=${year}&month=${month}`}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Customers
        </Link>
      </div>

      <CustomerProfileHeader
        customer={historyData.customer}
        actions={
          <Link
            to="/admin/billing"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <FileText className="h-3.5 w-3.5" /> Open Billing
          </Link>
        }
      />

      <MonthYearSelector
        year={year}
        month={month}
        onChange={handlePeriodChange}
        availableMonths={historyData.available_months}
      />

      <MonthlyConsumptionSummary summary={historyData.summary} />

      <PreviousDuesCard balance={historyData.balance_summary} showFullLedger />

      {/* Section Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {(
          [
            ['daily', `Daily Log (${historyData.days.length} days)`],
            ['invoices', `Invoices (${invoices.length})`],
            ['payments', `Payments (${payments.length})`],
            ['audit', `Audit Trail (${auditLogs.length})`],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setActiveTab(key)}
            className={`rounded-xl px-4 py-2 text-xs font-semibold transition ${
              activeTab === key
                ? 'bg-brand-700 text-white'
                : 'border border-slate-300 bg-white text-slate-700 hover:bg-slate-50'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {activeTab === 'daily' && (
        <DailyConsumptionTable
          days={historyData.days}
          showFinancials
          canCorrect
          onCorrectDelivery={openCorrection}
          onViewAudit={openDeliveryAudit}
        />
      )}

      {activeTab === 'invoices' && (
        <InvoiceHistoryTable
          bills={invoices}
          onDownloadPdf={(bill) =>
            downloadBlobFromApi(
              `/invoices/${bill.id}/download`,
              `${bill.invoice_number}.pdf`
            ).catch((e) => showToast(extractApiError(e), 'error'))
          }
          onShareWhatsApp={handleShareWhatsApp}
        />
      )}

      {activeTab === 'payments' && <PaymentHistoryTable payments={payments} />}

      {activeTab === 'audit' && <AuditHistoryTable logs={auditLogs} />}

      {/* Admin Correction Modal */}
      <Modal
        open={Boolean(correcting)}
        onClose={() => setCorrecting(null)}
        title="Correct Delivery Record"
        subtitle={
          correcting
            ? `${historyData.customer.full_name} • ${correcting.delivery_date} (${correcting.session})`
            : ''
        }
      >
        <form onSubmit={handleCorrectSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700">Status</label>
            <select
              value={corrStatus}
              onChange={(e) => {
                const st = e.target.value as 'delivered' | 'not_taken';
                setCorrStatus(st);
                if (st === 'not_taken') setCorrMl('0');
              }}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="delivered">Delivered</option>
              <option value="not_taken">Not Taken (0 ml)</option>
            </select>
          </div>
          {corrStatus === 'delivered' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700">Quantity (ml)</label>
              <input
                required
                type="number"
                min="1"
                value={corrMl}
                onChange={(e) => setCorrMl(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          )}
          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Mandatory Correction Reason *
            </label>
            <textarea
              required
              minLength={5}
              rows={3}
              value={corrReason}
              onChange={(e) => setCorrReason(e.target.value)}
              placeholder="Explain why this entry is being corrected..."
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setCorrecting(null)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-medium"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-xl bg-brand-700 px-5 py-2 text-sm font-semibold text-white"
            >
              Save Audited Correction
            </button>
          </div>
        </form>
      </Modal>

      {/* Delivery Audit Modal */}
      <Modal
        open={Boolean(auditModal)}
        onClose={() => setAuditModal(null)}
        title="Delivery Audit History"
        maxWidthClass="max-w-2xl"
      >
        {auditModal && (
          <div className="space-y-3 text-xs">
            {auditModal.history.map((h) => (
              <div key={h.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                <div className="flex items-center justify-between font-semibold text-slate-900">
                  <span>{h.action}</span>
                  <span className="text-slate-500">{h.created_at}</span>
                </div>
                {h.reason && <div className="mt-1 text-slate-700">Reason: {h.reason}</div>}
                {h.before_state && (
                  <div className="mt-1 text-slate-600">
                    Before: <code>{JSON.stringify(h.before_state)}</code>
                  </div>
                )}
                {h.after_state && (
                  <div className="mt-0.5 text-slate-600">
                    After: <code>{JSON.stringify(h.after_state)}</code>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  );
};
