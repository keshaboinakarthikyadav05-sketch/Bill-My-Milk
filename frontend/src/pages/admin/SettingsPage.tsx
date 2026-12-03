import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Save, ShieldCheck } from 'lucide-react';
import { DataTable, Column } from '../../components/DataTable';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { StatusBadge } from '../../components/StatusBadge';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { api, extractApiError } from '../../services/api';
import { AuditLogEntry, BusinessSettings, MilkType, PaginationMeta, User } from '../../types';
import { formatINR } from '../../utils/format';

export const SettingsPage: React.FC = () => {
  const { user: currentUser } = useAuth();
  const { showToast } = useToast();
  const [settings, setSettings] = useState<BusinessSettings | null>(null);
  const [milkTypes, setMilkTypes] = useState<MilkType[]>([]);
  const [admins, setAdmins] = useState<User[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [auditMeta, setAuditMeta] = useState<PaginationMeta | null>(null);
  const [auditPage, setAuditPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [newMt, setNewMt] = useState({ code: '', name: '', default_price_per_litre: '65.00' });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [setResp, mtResp, adminResp, auditResp] = await Promise.all([
        api.get('/settings'),
        api.get('/milk-types'),
        api.get('/admin/admins'),
        api.get(`/admin/audit-logs?page=${auditPage}&per_page=15`),
      ]);
      setSettings(setResp.data?.data ?? null);
      setMilkTypes(mtResp.data?.data ?? []);
      setAdmins(adminResp.data?.data ?? []);
      setAuditLogs(auditResp.data?.data ?? []);
      setAuditMeta(auditResp.data?.meta ?? null);
    } catch (err) {
      showToast(extractApiError(err), 'error');
    } finally {
      setLoading(false);
    }
  }, [auditPage, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!settings) return;
    try {
      const resp = await api.put('/settings', settings);
      setSettings(resp.data?.data ?? settings);
      showToast('Business settings saved.');
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const handleCreateMilkType = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/milk-types', newMt);
      showToast('Milk type added.');
      setNewMt({ code: '', name: '', default_price_per_litre: '65.00' });
      loadData();
    } catch (err) {
      showToast(extractApiError(err), 'error');
    }
  };

  const auditColumns: Column<AuditLogEntry>[] = [
    {
      key: 'when',
      header: 'Timestamp',
      render: (a) => <span className="text-xs">{new Date(a.created_at).toLocaleString()}</span>,
    },
    {
      key: 'action',
      header: 'Action',
      render: (a) => (
        <div>
          <div className="font-semibold text-slate-900">{a.action}</div>
          <div className="text-xs text-slate-500">
            {a.entity_type} ({a.entity_id.slice(0, 8)}…)
          </div>
        </div>
      ),
    },
    {
      key: 'role',
      header: 'Role / IP',
      render: (a) => (
        <span className="text-xs text-slate-600">
          {a.actor_role || 'system'} • {a.ip_address || '-'}
        </span>
      ),
    },
    {
      key: 'reason',
      header: 'Reason',
      render: (a) => <span className="text-xs text-slate-700">{a.reason || '-'}</span>,
    },
  ];

  if (loading || !settings) return <LoadingSpinner />;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Settings &amp; Audit Logs</h1>
        <p className="text-sm text-slate-500">
          Configure dairy invoice branding, UPI details, milk categories, and inspect immutable audit logs.
        </p>
      </div>

      {/* Business & Invoice Settings */}
      <form
        onSubmit={handleSaveSettings}
        className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4"
      >
        <h2 className="text-base font-bold text-slate-900">Dairy &amp; Invoice Configuration</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-semibold text-slate-700">Dairy Name</label>
            <input
              required
              value={settings.dairy_name}
              onChange={(e) => setSettings({ ...settings, dairy_name: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Tagline</label>
            <input
              value={settings.tagline}
              onChange={(e) => setSettings({ ...settings, tagline: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Contact Phone</label>
            <input
              value={settings.phone}
              onChange={(e) => setSettings({ ...settings, phone: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Contact Email</label>
            <input
              value={settings.email}
              onChange={(e) => setSettings({ ...settings, email: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700">Dairy Address</label>
            <input
              value={settings.address}
              onChange={(e) => setSettings({ ...settings, address: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">UPI ID</label>
            <input
              value={settings.upi_id || ''}
              onChange={(e) => setSettings({ ...settings, upi_id: e.target.value })}
              placeholder="billmymilk@upi"
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">UPI Payee Name</label>
            <input
              value={settings.upi_payee_name || ''}
              onChange={(e) => setSettings({ ...settings, upi_payee_name: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Invoice Prefix</label>
            <input
              value={settings.invoice_prefix}
              onChange={(e) => setSettings({ ...settings, invoice_prefix: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700">Default Due Days</label>
            <input
              type="number"
              min={1}
              max={60}
              value={settings.default_due_days}
              onChange={(e) =>
                setSettings({ ...settings, default_due_days: Number(e.target.value) })
              }
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700">
              Payment Instructions (printed on PDF invoices)
            </label>
            <textarea
              rows={2}
              value={settings.payment_instructions}
              onChange={(e) =>
                setSettings({ ...settings, payment_instructions: e.target.value })
              }
              className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>
        <div className="flex justify-end">
          <button
            type="submit"
            className="inline-flex items-center gap-2 rounded-xl bg-brand-700 px-5 py-2 text-sm font-semibold text-white hover:bg-brand-800"
          >
            <Save className="h-4 w-4" /> Save Settings
          </button>
        </div>
      </form>

      {/* Milk Types */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h2 className="text-base font-bold text-slate-900">Configured Milk Types</h2>
        <div className="flex flex-wrap gap-3">
          {milkTypes.map((mt) => (
            <div
              key={mt.id}
              className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-sm"
            >
              <span className="font-semibold text-slate-900">{mt.name}</span>{' '}
              <span className="text-xs text-slate-500">({mt.code})</span> •{' '}
              <span className="font-semibold text-brand-700">
                {formatINR(mt.default_price_per_litre)}/L
              </span>
            </div>
          ))}
        </div>
        <form onSubmit={handleCreateMilkType} className="grid gap-3 pt-2 sm:grid-cols-4">
          <input
            required
            placeholder="Code (e.g. a2_cow)"
            value={newMt.code}
            onChange={(e) => setNewMt({ ...newMt, code: e.target.value })}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            required
            placeholder="Display Name (e.g. A2 Cow Milk)"
            value={newMt.name}
            onChange={(e) => setNewMt({ ...newMt, name: e.target.value })}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            required
            type="number"
            step="0.01"
            min="1"
            value={newMt.default_price_per_litre}
            onChange={(e) => setNewMt({ ...newMt, default_price_per_litre: e.target.value })}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white"
          >
            <Plus className="h-4 w-4" /> Add Milk Type
          </button>
        </form>
      </div>

      {/* Administrator Accounts (Managed exclusively by Manager Portal) */}
      <div id="admins" className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <ShieldCheck className="h-4 w-4 text-brand-700" /> Administrator Accounts
            </h2>
            <p className="text-xs text-slate-500">
              Administrator creation, activation, deactivation, and password resets are restricted exclusively to the Bill My Milk Manager Portal.
            </p>
          </div>
          <span className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-600">
            Read-only in Admin Portal
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-2.5 text-left">Name</th>
                <th className="px-4 py-2.5 text-left">Username</th>
                <th className="px-4 py-2.5 text-left">Email</th>
                <th className="px-4 py-2.5 text-left">Status</th>
                <th className="px-4 py-2.5 text-left">Last Login</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {admins.map((a) => (
                <tr key={a.id}>
                  <td className="px-4 py-2.5 font-semibold text-slate-900">
                    {a.display_name}
                    {a.id === currentUser?.id && (
                      <span className="ml-2 rounded-full bg-brand-50 px-2 py-0.5 text-[10px] font-semibold text-brand-700">
                        You
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-slate-600">@{a.username}</td>
                  <td className="px-4 py-2.5 text-slate-500">{a.email || '-'}</td>
                  <td className="px-4 py-2.5">
                    <StatusBadge status={a.is_active ? 'active' : 'inactive'} />
                  </td>
                  <td className="px-4 py-2.5 text-xs text-slate-500">
                    {a.last_login_at ? new Date(a.last_login_at).toLocaleString() : 'Never'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Audit Logs */}
      <div>
        <h2 className="mb-3 text-base font-bold text-slate-900">Security &amp; Audit History</h2>
        <DataTable
          columns={auditColumns}
          rows={auditLogs}
          rowKey={(a) => a.id}
          meta={auditMeta}
          onPageChange={setAuditPage}
        />
      </div>
    </div>
  );
};
