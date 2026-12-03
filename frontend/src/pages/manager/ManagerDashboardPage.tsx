import React, { useCallback, useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  Check,
  Copy,
  Eye,
  EyeOff,
  History,
  KeyRound,
  Power,
  Search,
  ShieldCheck,
  UserPlus,
  Users,
} from 'lucide-react';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { DataTable, Column } from '../../components/DataTable';
import { EmptyState } from '../../components/EmptyState';
import { LoadingSpinner } from '../../components/LoadingSpinner';
import { Modal } from '../../components/Modal';
import { StatusBadge } from '../../components/StatusBadge';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { api, extractApiError } from '../../services/api';
import { ManagerActivityLog, PaginationMeta, User } from '../../types';

const createAdminSchema = z
  .object({
    full_name: z.string().trim().min(2, 'Admin full name must be at least 2 characters.').max(120),
    email: z.string().trim().email('Enter a valid email address.').max(160),
    username: z
      .string()
      .trim()
      .min(3, 'Username must be at least 3 characters.')
      .max(80)
      .regex(/^[A-Za-z0-9_.-]+$/, 'Username may contain letters, numbers, _, ., and - only.'),
    mobile_number: z
      .string()
      .trim()
      .regex(/^\+?[0-9]{10,15}$/, 'Mobile number must be 10 to 15 digits.'),
    password: z
      .string()
      .min(8, 'Password must be at least 8 characters.')
      .regex(/[A-Za-z]/, 'Password must contain at least one letter.')
      .regex(/[0-9]/, 'Password must contain at least one digit.')
      .refine((v) => !/\s/.test(v), 'Password must not contain spaces.'),
    confirm_password: z.string().min(1, 'Confirm password is required.'),
    is_active: z.boolean(),
    require_change_on_login: z.boolean(),
  })
  .refine((vals) => vals.password === vals.confirm_password, {
    message: 'Passwords do not match.',
    path: ['confirm_password'],
  });

type CreateAdminValues = z.infer<typeof createAdminSchema>;

interface DashboardSummary {
  stats: {
    total_admins: number;
    active_admins: number;
    inactive_admins: number;
  };
  recent_activities: ManagerActivityLog[];
}

export const ManagerDashboardPage: React.FC = () => {
  const { user: managerUser } = useAuth();
  const { showToast } = useToast();

  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [admins, setAdmins] = useState<User[]>([]);
  const [adminMeta, setAdminMeta] = useState<PaginationMeta | null>(null);
  const [adminPage, setAdminPage] = useState(1);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');

  const [logs, setLogs] = useState<ManagerActivityLog[]>([]);
  const [logMeta, setLogMeta] = useState<PaginationMeta | null>(null);
  const [logPage, setLogPage] = useState(1);

  const [loading, setLoading] = useState(true);
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [showCreatePw, setShowCreatePw] = useState(false);

  const [createdCredentials, setCreatedCredentials] = useState<{
    title: string;
    fullName: string;
    username: string;
    email: string;
    password: string;
  } | null>(null);
  const [copiedCreds, setCopiedCreds] = useState(false);

  const [detailModal, setDetailModal] = useState<{
    admin: User;
    activity_history: ManagerActivityLog[];
  } | null>(null);

  const [toggleTarget, setToggleTarget] = useState<User | null>(null);
  const [resetTarget, setResetTarget] = useState<User | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<CreateAdminValues>({
    resolver: zodResolver(createAdminSchema),
    defaultValues: {
      full_name: '',
      email: '',
      username: '',
      mobile_number: '',
      password: '',
      confirm_password: '',
      is_active: true,
      require_change_on_login: true,
    },
  });

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const adminParams = new URLSearchParams({
        page: String(adminPage),
        per_page: '15',
        status: statusFilter,
      });
      if (search.trim()) adminParams.set('q', search.trim());

      const [dashResp, listResp, logsResp] = await Promise.all([
        api.get('/manager/dashboard'),
        api.get(`/manager/admins?${adminParams.toString()}`),
        api.get(`/manager/activity-logs?page=${logPage}&per_page=15`),
      ]);
      setSummary(dashResp.data?.data ?? null);
      setAdmins(listResp.data?.data ?? []);
      setAdminMeta(listResp.data?.meta ?? null);
      setLogs(logsResp.data?.data ?? []);
      setLogMeta(logsResp.data?.meta ?? null);
    } catch (err) {
      showToast(extractApiError(err, 'Failed to load Manager Portal data.'), 'error');
    } finally {
      setLoading(false);
    }
  }, [adminPage, statusFilter, search, logPage, showToast]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const onCreateAdmin = async (values: CreateAdminValues) => {
    try {
      const resp = await api.post('/manager/admins', {
        full_name: values.full_name.trim(),
        email: values.email.trim(),
        username: values.username.trim(),
        mobile_number: values.mobile_number.trim(),
        password: values.password,
        confirm_password: values.confirm_password,
        is_active: values.is_active,
        require_change_on_login: values.require_change_on_login,
      });
      const createdAdmin: User = resp.data?.data?.admin;
      setCreatedCredentials({
        title: 'Admin Account Created',
        fullName: createdAdmin.full_name || createdAdmin.display_name,
        username: createdAdmin.username,
        email: createdAdmin.email || '',
        password: values.password,
      });
      setCopiedCreds(false);
      setCreateModalOpen(false);
      reset();
      showToast(`Administrator '${createdAdmin.username}' created successfully.`);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to create administrator account.'), 'error');
    }
  };

  const handleOpenDetails = async (admin: User) => {
    try {
      const resp = await api.get(`/manager/admins/${admin.id}`);
      setDetailModal(resp.data?.data ?? null);
    } catch (err) {
      showToast(extractApiError(err, 'Failed to load administrator details.'), 'error');
    }
  };

  const handleConfirmToggle = async () => {
    if (!toggleTarget) return;
    try {
      const endpoint = toggleTarget.is_active ? 'deactivate' : 'activate';
      await api.post(`/manager/admins/${toggleTarget.id}/${endpoint}`);
      showToast(
        toggleTarget.is_active
          ? `Admin '${toggleTarget.username}' deactivated.`
          : `Admin '${toggleTarget.username}' activated.`
      );
      setToggleTarget(null);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to update admin account status.'), 'error');
    }
  };

  const handleConfirmResetPassword = async () => {
    if (!resetTarget) return;
    try {
      const resp = await api.post(`/manager/admins/${resetTarget.id}/reset-password`, {
        require_change_on_login: true,
      });
      const data = resp.data?.data;
      setCreatedCredentials({
        title: 'Admin Temporary Password Generated',
        fullName: resetTarget.full_name || resetTarget.display_name,
        username: resetTarget.username,
        email: resetTarget.email || '',
        password: data.temporary_password,
      });
      setCopiedCreds(false);
      setResetTarget(null);
      showToast(`Temporary password issued for '${resetTarget.username}'.`);
      loadAll();
    } catch (err) {
      showToast(extractApiError(err, 'Failed to reset admin password.'), 'error');
    }
  };

  const copyCredentials = async () => {
    if (!createdCredentials) return;
    const text = `Bill My Milk – Admin Login Credentials\nName: ${createdCredentials.fullName}\nUsername: ${createdCredentials.username}\nEmail: ${createdCredentials.email}\nPassword: ${createdCredentials.password}\nLogin at: ${window.location.origin}/login`;
    try {
      await navigator.clipboard.writeText(text);
      setCopiedCreds(true);
      showToast('Credentials copied to clipboard.');
    } catch {
      showToast('Unable to copy automatically — copy manually from the box.', 'info');
    }
  };

  const adminColumns: Column<User>[] = [
    {
      key: 'name',
      header: 'Admin Name',
      render: (a) => (
        <div>
          <div className="font-semibold text-slate-900">{a.full_name || a.display_name}</div>
          <div className="text-xs text-slate-500">@{a.username}</div>
        </div>
      ),
    },
    {
      key: 'contact',
      header: 'Email & Mobile',
      render: (a) => (
        <div className="text-xs">
          <div className="text-slate-800">{a.email || '-'}</div>
          <div className="text-slate-500">{a.mobile_number || '-'}</div>
        </div>
      ),
    },
    {
      key: 'created',
      header: 'Created & Manager',
      render: (a) => (
        <div className="text-xs">
          <div className="text-slate-800">
            {a.created_at ? new Date(a.created_at).toLocaleDateString() : '-'}
          </div>
          <div className="text-slate-500">
            By: {a.created_by_name || 'Bootstrap / System'}
          </div>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (a) => <StatusBadge status={a.is_active ? 'active' : 'inactive'} />,
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (a) => (
        <div className="flex justify-end gap-1">
          <button
            type="button"
            onClick={() => handleOpenDetails(a)}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-brand-700"
            title="View admin details"
          >
            <Eye className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setResetTarget(a)}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-amber-700"
            title="Reset admin password"
          >
            <KeyRound className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => setToggleTarget(a)}
            className={`rounded-lg p-1.5 ${
              a.is_active
                ? 'text-slate-500 hover:bg-red-50 hover:text-red-700'
                : 'text-emerald-600 hover:bg-emerald-50'
            }`}
            title={a.is_active ? 'Deactivate admin' : 'Activate admin'}
          >
            <Power className="h-4 w-4" />
          </button>
        </div>
      ),
    },
  ];

  const logColumns: Column<ManagerActivityLog>[] = [
    {
      key: 'time',
      header: 'Timestamp',
      render: (l) => (
        <span className="text-xs text-slate-600">
          {new Date(l.created_at).toLocaleString()}
        </span>
      ),
    },
    {
      key: 'action',
      header: 'Action',
      render: (l) => (
        <span className="rounded-lg bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-800">
          {l.action}
        </span>
      ),
    },
    {
      key: 'target',
      header: 'Target Admin',
      render: (l) => (
        <span className="text-xs font-medium text-slate-800">
          {l.target_admin_name
            ? `${l.target_admin_name} (@${l.target_admin_username})`
            : '-'}
        </span>
      ),
    },
    {
      key: 'ip',
      header: 'Source IP',
      render: (l) => <span className="text-xs text-slate-500">{l.ip_address || '-'}</span>,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Welcome Header */}
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:flex-row sm:items-center">
        <div>
          <div className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-800">
            <ShieldCheck className="h-3.5 w-3.5" /> Manager Authorization Portal
          </div>
          <h1 className="mt-2 text-2xl font-bold text-slate-900">
            Welcome, {managerUser?.display_name || managerUser?.username}
          </h1>
          <p className="mt-0.5 text-sm text-slate-500">
            Bill My Milk administrator provisioning console. Only authorized Admin accounts can
            access dairy operations.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setCreateModalOpen(true)}
          className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-800"
        >
          <UserPlus className="h-4 w-4" /> Create Admin Account
        </button>
      </div>

      {/* One-time Secure Credentials Banner */}
      {createdCredentials && (
        <div className="rounded-2xl border border-emerald-300 bg-emerald-50 p-5 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-emerald-950">
                {createdCredentials.title}: {createdCredentials.fullName}
              </h2>
              <p className="mt-1 text-xs text-emerald-800">
                Share these login details securely with the new Administrator. For security,
                this password is displayed only once and is not stored in plaintext logs.
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={copyCredentials}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-800"
              >
                {copiedCreds ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                {copiedCreds ? 'Copied' : 'Copy Login Details'}
              </button>
              <button
                type="button"
                onClick={() => setCreatedCredentials(null)}
                className="rounded-xl border border-emerald-300 px-3 py-2 text-xs font-semibold text-emerald-900 hover:bg-emerald-100"
              >
                Dismiss
              </button>
            </div>
          </div>
          <div className="mt-4 grid gap-3 rounded-xl border border-emerald-200 bg-white p-4 text-xs sm:grid-cols-3">
            <div>
              <span className="text-slate-500">Username / Email</span>
              <div className="mt-0.5 font-mono font-bold text-slate-900">
                {createdCredentials.username}
              </div>
            </div>
            <div>
              <span className="text-slate-500">One-Time Password</span>
              <div className="mt-0.5 font-mono font-bold text-emerald-800">
                {createdCredentials.password}
              </div>
            </div>
            <div>
              <span className="text-slate-500">Admin Sign-In URL</span>
              <div className="mt-0.5 font-mono text-slate-700">/login</div>
            </div>
          </div>
        </div>
      )}

      {/* Strictly Admin-Only Summary KPIs (no dairy business data) */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold uppercase text-slate-500">
            <span>Total Admin Accounts</span>
            <Users className="h-4 w-4 text-brand-700" />
          </div>
          <div className="mt-2 text-3xl font-extrabold text-slate-900">
            {summary?.stats.total_admins ?? 0}
          </div>
        </div>
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/50 p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-emerald-700">Active Admins</div>
          <div className="mt-2 text-3xl font-extrabold text-emerald-900">
            {summary?.stats.active_admins ?? 0}
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-500">Inactive Admins</div>
          <div className="mt-2 text-3xl font-extrabold text-slate-700">
            {summary?.stats.inactive_admins ?? 0}
          </div>
        </div>
      </div>

      {/* Admin Accounts Section */}
      <div className="space-y-4">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <h2 className="text-lg font-bold text-slate-900">Administrator Accounts</h2>
          <div className="flex flex-wrap gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => {
                  setAdminPage(1);
                  setSearch(e.target.value);
                }}
                placeholder="Search admin name, email, username..."
                className="rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm"
              />
            </div>
            <select
              aria-label="Filter admin status"
              value={statusFilter}
              onChange={(e) => {
                setAdminPage(1);
                setStatusFilter(e.target.value);
              }}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="all">All Admins</option>
              <option value="active">Active Only</option>
              <option value="inactive">Inactive Only</option>
            </select>
          </div>
        </div>

        {loading ? (
          <LoadingSpinner label="Loading administrator accounts..." />
        ) : admins.length === 0 ? (
          <EmptyState
            title="No administrator accounts found"
            description="Create your first dairy Administrator account to operate Bill My Milk."
            action={
              <button
                type="button"
                onClick={() => setCreateModalOpen(true)}
                className="rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white"
              >
                Create Admin Account
              </button>
            }
          />
        ) : (
          <DataTable
            columns={adminColumns}
            rows={admins}
            rowKey={(a) => a.id}
            meta={adminMeta}
            onPageChange={setAdminPage}
          />
        )}
      </div>

      {/* Manager Activity Log Section */}
      <div className="space-y-3">
        <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900">
          <History className="h-4 w-4 text-brand-700" /> Manager Activity Log
        </h2>
        <DataTable
          columns={logColumns}
          rows={logs}
          rowKey={(l) => l.id}
          meta={logMeta}
          onPageChange={setLogPage}
        />
      </div>

      {/* Create Admin Account Modal */}
      <Modal
        open={createModalOpen}
        onClose={() => setCreateModalOpen(false)}
        title="Create Admin Account"
        subtitle="Provision an authorized Administrator login for Bill My Milk."
        maxWidthClass="max-w-lg"
      >
        <form onSubmit={handleSubmit(onCreateAdmin)} className="space-y-4" noValidate>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Admin Full Name *
              </label>
              <input
                type="text"
                placeholder="Karthik Yadav"
                {...register('full_name')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.full_name && (
                <p className="mt-1 text-xs text-red-600">{errors.full_name.message}</p>
              )}
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Username *</label>
              <input
                type="text"
                placeholder="karthik.admin"
                {...register('username')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.username && (
                <p className="mt-1 text-xs text-red-600">{errors.username.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Admin Email Address *
              </label>
              <input
                type="email"
                placeholder="admin@example.com"
                {...register('email')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.email && (
                <p className="mt-1 text-xs text-red-600">{errors.email.message}</p>
              )}
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Mobile Number *
              </label>
              <input
                type="text"
                placeholder="9876543210"
                {...register('mobile_number')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.mobile_number && (
                <p className="mt-1 text-xs text-red-600">{errors.mobile_number.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Initial Password *
              </label>
              <div className="relative mt-1">
                <input
                  type={showCreatePw ? 'text' : 'password'}
                  autoComplete="new-password"
                  placeholder="8+ chars, letters & numbers"
                  {...register('password')}
                  className="w-full rounded-xl border border-slate-300 py-2 pl-3 pr-9 text-sm"
                />
                <button
                  type="button"
                  onClick={() => setShowCreatePw((p) => !p)}
                  className="absolute right-2.5 top-2 text-slate-400 hover:text-slate-600"
                >
                  {showCreatePw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              {errors.password && (
                <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>
              )}
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Confirm Password *
              </label>
              <input
                type={showCreatePw ? 'text' : 'password'}
                autoComplete="new-password"
                placeholder="Re-enter password"
                {...register('confirm_password')}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              {errors.confirm_password && (
                <p className="mt-1 text-xs text-red-600">{errors.confirm_password.message}</p>
              )}
            </div>
          </div>

          <div className="grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs sm:grid-cols-2">
            <label className="flex items-center gap-2 font-medium text-slate-800">
              <input type="checkbox" {...register('is_active')} />
              Account Active Immediately
            </label>
            <label className="flex items-center gap-2 font-medium text-slate-800">
              <input type="checkbox" {...register('require_change_on_login')} />
              Require Password Change on First Login
            </label>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateModalOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded-xl bg-brand-700 px-5 py-2 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
            >
              {isSubmitting ? 'Creating Admin...' : 'Create Admin'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Admin Details Modal */}
      <Modal
        open={Boolean(detailModal)}
        onClose={() => setDetailModal(null)}
        title={`Administrator Details — ${detailModal?.admin.full_name || detailModal?.admin.display_name || ''}`}
        maxWidthClass="max-w-xl"
      >
        {detailModal && (
          <div className="space-y-4 text-sm">
            <div className="grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-2">
              <div>
                <div className="text-xs text-slate-500">Username</div>
                <div className="font-semibold text-slate-900">@{detailModal.admin.username}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Status</div>
                <StatusBadge status={detailModal.admin.is_active ? 'active' : 'inactive'} />
              </div>
              <div>
                <div className="text-xs text-slate-500">Email</div>
                <div className="text-slate-800">{detailModal.admin.email || '-'}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Mobile Number</div>
                <div className="text-slate-800">{detailModal.admin.mobile_number || '-'}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Created Date</div>
                <div className="text-slate-800">
                  {detailModal.admin.created_at
                    ? new Date(detailModal.admin.created_at).toLocaleString()
                    : '-'}
                </div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Created By Manager</div>
                <div className="text-slate-800">
                  {detailModal.admin.created_by_name || 'System Bootstrap'}
                </div>
              </div>
            </div>

            <div>
              <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                Account Authorization History
              </h3>
              <div className="max-h-56 overflow-y-auto space-y-2 text-xs">
                {detailModal.activity_history.length === 0 ? (
                  <p className="text-slate-500">No manager events recorded for this admin yet.</p>
                ) : (
                  detailModal.activity_history.map((h) => (
                    <div
                      key={h.id}
                      className="flex items-center justify-between rounded-xl border border-slate-200 px-3 py-2"
                    >
                      <span className="font-mono font-semibold text-slate-800">{h.action}</span>
                      <span className="text-slate-500">
                        {new Date(h.created_at).toLocaleString()}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={Boolean(toggleTarget)}
        onClose={() => setToggleTarget(null)}
        onConfirm={handleConfirmToggle}
        title={toggleTarget?.is_active ? 'Deactivate Admin Account' : 'Activate Admin Account'}
        message={
          toggleTarget?.is_active
            ? `Deactivate '${toggleTarget.username}'? Active sessions will be revoked immediately and they will not be able to log in.`
            : `Reactivate '${toggleTarget?.username}' so they can sign in to the Admin Portal again?`
        }
        confirmLabel={toggleTarget?.is_active ? 'Deactivate Admin' : 'Activate Admin'}
        danger={Boolean(toggleTarget?.is_active)}
      />

      <ConfirmDialog
        open={Boolean(resetTarget)}
        onClose={() => setResetTarget(null)}
        onConfirm={handleConfirmResetPassword}
        title="Reset Admin Password"
        message={`Generate a new one-time temporary password for '${resetTarget?.username}' and revoke all existing login sessions?`}
        confirmLabel="Issue Temporary Password"
        danger
      />
    </div>
  );
};
