import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  RefreshCw,
  Send,
} from 'lucide-react';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { DataTable, Column } from '../../components/DataTable';
import { EmptyState } from '../../components/EmptyState';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { Modal } from '../../components/Modal';
import { StatusBadge } from '../../components/StatusBadge';
import { useToast } from '../../context/ToastContext';
import { api, downloadBlobFromApi, extractApiError } from '../../services/api';
import { MonthlyBill, WhatsAppLog, WhatsAppStatusInfo } from '../../types';
import {
  currentMonthYearIST,
  formatINR,
  formatMonthYear,
  MONTH_NAMES,
} from '../../utils/format';

interface BulkPreviewItem {
  bill_id: string;
  invoice_number: string;
  billing_year: number;
  billing_month: number;
  balance_due: string;
  customer_name: string;
  recipient_phone: string;
  opt_in: boolean;
  already_sent: boolean;
  eligible: boolean;
  skip_reason: string | null;
  pdf_download_url: string;
  message_preview: string;
}

export const WhatsAppPage: React.FC = () => {
  const { showToast } = useToast();
  const [searchParams, setSearchParams] = useSearchParams();
  const defaultPeriod = currentMonthYearIST();

  const [year, setYear] = useState(
    Number(searchParams.get('year')) || defaultPeriod.year
  );
  const [month, setMonth] = useState(
    Number(searchParams.get('month')) || defaultPeriod.month
  );

  const [statusInfo, setStatusInfo] = useState<WhatsAppStatusInfo | null>(null);
  const [bills, setBills] = useState<MonthlyBill[]>([]);
  const [selectedBillIds, setSelectedBillIds] = useState<string[]>([]);
  const [logs, setLogs] = useState<WhatsAppLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [sendingId, setSendingId] = useState<string | null>(null);
  const [customMsg, setCustomMsg] = useState('');

  const [previewItems, setPreviewItems] = useState<BulkPreviewItem[] | null>(null);
  const [resendTarget, setResendTarget] = useState<MonthlyBill | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [stResp, billsResp, logsResp] = await Promise.all([
        api.get('/whatsapp/status'),
        api.get(`/billing?year=${year}&month=${month}&per_page=100&current_only=true`),
        api.get('/whatsapp/logs?per_page=50'),
      ]);
      setStatusInfo(stResp.data?.data ?? null);
      const allBills: MonthlyBill[] = (billsResp.data?.data ?? []).filter(
        (b: MonthlyBill) => b.status !== 'draft'
      );
      setBills(allBills);
      setLogs(logsResp.data?.data ?? []);
    } catch (err) {
      showToast(extractApiError(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [year, month, showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handlePeriodChange = (newYear: number, newMonth: number) => {
    setYear(newYear);
    setMonth(newMonth);
    setSelectedBillIds([]);
    setSearchParams({ year: String(newYear), month: String(newMonth) });
  };

  const handlePreviewBulk = async () => {
    if (selectedBillIds.length === 0) {
      showToast('Select at least one finalized invoice first.', 'error');
      return;
    }
    try {
      const resp = await api.post('/whatsapp/preview-bulk', {
        bill_ids: selectedBillIds,
        custom_message: customMsg || null,
      });
      setPreviewItems(resp.data?.data?.previews ?? []);
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleSendBulk = async () => {
    try {
      const resp = await api.post('/whatsapp/send-bulk', {
        bill_ids: selectedBillIds,
        custom_message: customMsg || null,
      });
      showToast(resp.data?.message || 'WhatsApp dispatch processed.');
      setPreviewItems(null);
      setSelectedBillIds([]);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleSendSingle = async (bill: MonthlyBill, force = false) => {
    setSendingId(bill.id);
    try {
      const resp = await api.post(
        `/whatsapp/send-invoice${force ? '?force=true' : ''}`,
        {
          bill_id: bill.id,
          custom_message: customMsg || null,
          force_resend: force,
        }
      );
      const log: WhatsAppLog | undefined = resp.data?.data;
      if (log?.status === 'not_configured') {
        showToast(
          log.error_message ||
            'WhatsApp integration is not configured. Please configure your official Meta Business Cloud API credentials.',
          'info'
        );
      } else if (log?.status === 'failed') {
        showToast(
          `Dispatch failed${log.error_code ? ` [${log.error_code}]` : ''}: ${log.error_message || 'Unknown error'}`,
          'error'
        );
      } else {
        showToast(`Invoice ${bill.invoice_number} sent via WhatsApp.`);
      }
      setResendTarget(null);
      loadAll();
    } catch (err) {
      const msg = extractApiError(err);
      if (msg.toLowerCase().includes('already sent') && !force) {
        setResendTarget(bill);
      } else {
        showToast(msg, 'error');
      }
    } finally {
      setSendingId(null);
    }
  };

  const handleRetry = async (log: WhatsAppLog) => {
    try {
      const resp = await api.post(`/whatsapp/logs/${log.id}/retry`);
      const updated: WhatsAppLog | undefined = resp.data?.data;
      if (updated?.status === 'failed') {
        showToast(
          `Retry failed${updated.error_code ? ` [${updated.error_code}]` : ''}: ${updated.error_message || ''}`,
          'error'
        );
      } else {
        showToast(resp.data?.message || 'Retry processed.');
      }
      loadAll();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const logColumns: Column<WhatsAppLog>[] = [
    {
      key: 'recipient',
      header: 'Customer & Invoice',
      render: (l) => (
        <div>
          <div className="font-semibold text-slate-900">{l.customer_name}</div>
          <div className="text-xs text-slate-500">
            {l.recipient_phone} • {l.invoice_number || '-'}
            {l.billing_year && l.billing_month
              ? ` (${formatMonthYear(l.billing_year, l.billing_month)})`
              : ''}
          </div>
        </div>
      ),
    },
    {
      key: 'provider',
      header: 'Provider & ID',
      render: (l) => (
        <div>
          <div className="text-xs font-semibold uppercase">{l.provider}</div>
          <div className="max-w-[180px] truncate text-[11px] text-slate-500" title={l.provider_message_id || ''}>
            {l.provider_message_id || 'No provider ID'}
          </div>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status & Diagnostics',
      render: (l) => (
        <div>
          <div className="flex items-center gap-1.5">
            <StatusBadge status={l.status} />
            {l.error_code && (
              <span className="rounded bg-red-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-red-700">
                {l.error_code}
              </span>
            )}
          </div>
          {l.error_message && (
            <div className="mt-1 max-w-xs text-xs text-red-600">{l.error_message}</div>
          )}
        </div>
      ),
    },
    {
      key: 'timestamps',
      header: 'Timestamps',
      render: (l) => (
        <div className="text-[11px] text-slate-600 space-y-0.5">
          <div>Sent: {l.sent_at ? new Date(l.sent_at).toLocaleString() : '-'}</div>
          {l.delivered_at && (
            <div>Delivered: {new Date(l.delivered_at).toLocaleString()}</div>
          )}
          {l.read_at && <div>Read: {new Date(l.read_at).toLocaleString()}</div>}
        </div>
      ),
    },
    {
      key: 'attempts',
      header: 'Attempts',
      align: 'center',
      render: (l) => `${l.attempt_count}/${l.max_attempts}`,
    },
    {
      key: 'actions',
      header: '',
      align: 'right',
      render: (l) =>
        (l.status === 'failed' || l.status === 'not_configured' || l.status === 'queued') && (
          <button
            type="button"
            onClick={() => handleRetry(l)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Retry
          </button>
        ),
    },
  ];

  const sentMap = new Map<string, WhatsAppLog>();
  for (const log of logs) {
    if (log.bill_id && !sentMap.has(log.bill_id)) {
      sentMap.set(log.bill_id, log);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">WhatsApp Invoice Dispatch</h1>
          <p className="text-sm text-slate-500">
            Official Meta WhatsApp Business Cloud API delivery with PDF invoice attachments,
            opt-in compliance, and live webhook status tracking.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            aria-label="Billing month"
            value={month}
            onChange={(e) => handlePeriodChange(year, Number(e.target.value))}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
          >
            {MONTH_NAMES.map((m, idx) => (
              <option key={m} value={idx + 1}>
                {m}
              </option>
            ))}
          </select>
          <input
            aria-label="Billing year"
            type="number"
            min={2020}
            max={2100}
            value={year}
            onChange={(e) => handlePeriodChange(Number(e.target.value) || year, month)}
            className="w-24 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
          />
        </div>
      </div>

      {/* Live Integration Configuration Banner */}
      {statusInfo && (
        <div
          className={`flex items-start gap-3 rounded-2xl border p-4 text-sm ${
            statusInfo.configured && statusInfo.provider === 'meta_cloud'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-950'
              : statusInfo.configured
                ? 'border-sky-200 bg-sky-50 text-sky-950'
                : 'border-amber-200 bg-amber-50 text-amber-950'
          }`}
        >
          {statusInfo.configured ? (
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" />
          ) : (
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
          )}
          <div>
            <div className="font-bold">
              WhatsApp Integration Status: {statusInfo.mode.replace('_', ' ').toUpperCase()} (
              {statusInfo.provider})
            </div>
            <div className="text-xs opacity-90">
              {statusInfo.reason ||
                'Meta WhatsApp Business Cloud API credentials are active and verified.'}
            </div>
          </div>
        </div>
      )}

      {loading ? (
        <LoadingSpinner label="Loading finalized bills and WhatsApp logs..." />
      ) : (
        <>
          {/* Send Queue Selection */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
            <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
              <h2 className="text-base font-bold text-slate-900">
                Finalized Invoices ({formatMonthYear(year, month)})
              </h2>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => setSelectedBillIds(bills.map((b) => b.id))}
                  className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-50"
                >
                  Select All
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedBillIds([])}
                  className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-50"
                >
                  Clear
                </button>
                <button
                  type="button"
                  onClick={handlePreviewBulk}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-brand-700 px-4 py-1.5 text-xs font-semibold text-white hover:bg-brand-800"
                >
                  <Send className="h-3.5 w-3.5" /> Preview &amp; Send ({selectedBillIds.length})
                </button>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-600">
                Optional Custom Message Override
              </label>
              <input
                value={customMsg}
                onChange={(e) => setCustomMsg(e.target.value)}
                placeholder="Leave blank to send Bill My Milk approved template & invoice summary..."
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            {bills.length === 0 ? (
              <p className="text-sm text-slate-500">
                No finalized invoices for {formatMonthYear(year, month)} yet. Generate and finalize
                invoices in Billing first.
              </p>
            ) : (
              <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 rounded-xl border border-slate-200">
                {bills.map((b) => {
                  const latestLog = sentMap.get(b.id);
                  return (
                    <div
                      key={b.id}
                      className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5 text-sm hover:bg-slate-50"
                    >
                      <label className="flex cursor-pointer items-center gap-3">
                        <input
                          type="checkbox"
                          checked={selectedBillIds.includes(b.id)}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setSelectedBillIds([...selectedBillIds, b.id]);
                            } else {
                              setSelectedBillIds(selectedBillIds.filter((id) => id !== b.id));
                            }
                          }}
                        />
                        <div>
                          <div className="font-semibold text-slate-900">
                            {b.invoice_number} • {b.customer_name}
                          </div>
                          <div className="text-xs text-slate-500">
                            {b.whatsapp_number || 'No WhatsApp number'}
                          </div>
                        </div>
                      </label>

                      <div className="flex items-center gap-2">
                        {latestLog && <StatusBadge status={latestLog.status} />}
                        <span className="font-semibold text-slate-900">
                          {formatINR(b.balance_due)}
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            downloadBlobFromApi(
                              `/invoices/${b.id}/download`,
                              `${b.invoice_number}.pdf`
                            ).catch((e) => showToast(extractApiError(e), 'error'))
                          }
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-brand-700"
                          title="Download Invoice PDF"
                        >
                          <Download className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          disabled={sendingId === b.id}
                          onClick={() => handleSendSingle(b, false)}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
                        >
                          <Send className="h-3 w-3" />
                          {sendingId === b.id ? 'Sending...' : 'Send'}
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>

          {/* Delivery Logs */}
          <div>
            <h2 className="mb-3 text-base font-bold text-slate-900">Send &amp; Webhook Logs</h2>
            {logs.length === 0 ? (
              <EmptyState
                title="No WhatsApp messages logged"
                description="Send attempts, Meta provider IDs, delivery receipts, and failures appear here."
              />
            ) : (
              <DataTable columns={logColumns} rows={logs} rowKey={(l) => l.id} />
            )}
          </div>
        </>
      )}

      {/* Bulk Preview Modal */}
      <Modal
        open={Boolean(previewItems)}
        onClose={() => setPreviewItems(null)}
        title="Preview WhatsApp Dispatch"
        maxWidthClass="max-w-2xl"
      >
        {previewItems && (
          <div className="space-y-4">
            <div className="max-h-80 overflow-y-auto space-y-3">
              {previewItems.map((item) => (
                <div
                  key={item.bill_id}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 font-semibold text-slate-900">
                    <span>
                      {item.customer_name} ({item.recipient_phone}) • {item.invoice_number} •{' '}
                      {formatINR(item.balance_due)}
                    </span>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          downloadBlobFromApi(
                            item.pdf_download_url,
                            `${item.invoice_number}.pdf`
                          ).catch((e) => showToast(extractApiError(e), 'error'))
                        }
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="h-3 w-3" /> PDF
                      </button>
                      <StatusBadge
                        status={item.eligible ? 'approved' : 'rejected'}
                        label={item.eligible ? 'Eligible' : item.skip_reason || 'Skipped'}
                      />
                    </div>
                  </div>
                  <pre className="mt-2 whitespace-pre-wrap font-sans text-slate-700">
                    {item.message_preview}
                  </pre>
                </div>
              ))}
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setPreviewItems(null)}
                className="rounded-xl border border-slate-300 px-4 py-2 text-sm"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleSendBulk}
                className="rounded-xl bg-brand-700 px-5 py-2 text-sm font-semibold text-white"
              >
                Confirm &amp; Send Eligible
              </button>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(resendTarget)}
        onClose={() => setResendTarget(null)}
        onConfirm={() => resendTarget && handleSendSingle(resendTarget, true)}
        title="Resend Already Dispatched Invoice?"
        message={`Invoice ${resendTarget?.invoice_number} for ${resendTarget?.customer_name} has already been sent via WhatsApp. Send it again anyway?`}
        confirmLabel="Resend Invoice"
      />
    </div>
  );
};
