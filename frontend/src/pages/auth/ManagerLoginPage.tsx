import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Eye,
  EyeOff,
  KeyRound,
  Lock,
  Mail,
  Milk,
  ShieldCheck,
} from 'lucide-react';
import { Modal } from '../../components/Modal';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { api, extractApiError } from '../../services/api';
import { getRoleHomePath } from '../../routes/ProtectedRoute';

const managerLoginSchema = z.object({
  username: z.string().trim().min(1, 'Manager email or username is required.'),
  password: z.string().min(1, 'Password is required.'),
});

type ManagerLoginValues = z.infer<typeof managerLoginSchema>;

export const ManagerLoginPage: React.FC = () => {
  const { user, loading, login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [serverError, setServerError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);

  const [recoveryOpen, setRecoveryOpen] = useState(false);
  const [recoveryIdent, setRecoveryIdent] = useState('');
  const [recoveryMessage, setRecoveryMessage] = useState<string | null>(null);
  const [recovering, setRecovering] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ManagerLoginValues>({
    resolver: zodResolver(managerLoginSchema),
  });

  if (!loading && user) {
    if (user.must_change_password) {
      return <Navigate to="/change-password" replace />;
    }
    return <Navigate to={getRoleHomePath(user.role)} replace />;
  }

  const onSubmit = async (values: ManagerLoginValues) => {
    setServerError(null);
    try {
      const loggedIn = await login(values.username.trim(), values.password, 'manager');
      if (loggedIn.must_change_password) {
        navigate('/change-password', { replace: true });
      } else {
        navigate('/manager', { replace: true });
      }
    } catch (err) {
      setServerError(
        extractApiError(err, 'Manager authentication failed. Verify your credentials.')
      );
    }
  };

  const handleRecoverySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setRecovering(true);
    setRecoveryMessage(null);
    try {
      const resp = await api.post('/auth/manager/recovery-request', {
        identifier: recoveryIdent.trim(),
      });
      setRecoveryMessage(
        resp.data?.message ||
          'Use the backend CLI command flask --app wsgi:app reset-manager-password to reset the Manager password.'
      );
      showToast('Recovery request recorded.');
    } catch (err) {
      showToast(extractApiError(err, 'Unable to submit recovery request.'), 'error');
    } finally {
      setRecovering(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-900 p-6 sm:p-10">
      <div className="w-full max-w-md rounded-2xl border border-slate-700/60 bg-white p-8 shadow-xl">
        <div className="mb-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-700 text-white shadow-sm">
              <Milk className="h-6 w-6" />
            </div>
            <div>
              <div className="text-lg font-bold text-slate-900">Bill My Milk</div>
              <div className="text-xs font-medium text-brand-700">
                Smart Milk Billing &amp; Delivery Management
              </div>
            </div>
          </div>
        </div>

        <div className="mb-5 flex items-center gap-2 rounded-xl border border-brand-200 bg-brand-50 px-3.5 py-2.5 text-xs font-semibold text-brand-900">
          <ShieldCheck className="h-4 w-4 shrink-0 text-brand-700" />
          <span>Authorized Manager Governance Portal Only</span>
        </div>

        <h1 className="text-2xl font-bold text-slate-900">Manager Login</h1>
        <p className="mt-1 text-sm text-slate-500">
          Sign in with your Manager email or username to authorize and manage Admin accounts.
        </p>

        {serverError && (
          <div
            role="alert"
            className="mt-5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800"
          >
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-5" noValidate>
          <div>
            <label
              htmlFor="manager-username"
              className="block text-sm font-medium text-slate-700"
            >
              Manager Email or Username
            </label>
            <div className="relative mt-1.5">
              <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
              <input
                id="manager-username"
                type="text"
                autoComplete="username"
                placeholder="manager@example.com"
                {...register('username')}
                className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-3.5 text-sm text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
              />
            </div>
            {errors.username && (
              <p className="mt-1 text-xs text-red-600">{errors.username.message}</p>
            )}
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label
                htmlFor="manager-password"
                className="block text-sm font-medium text-slate-700"
              >
                Password
              </label>
              <button
                type="button"
                onClick={() => {
                  setRecoveryMessage(null);
                  setRecoveryOpen(true);
                }}
                className="text-xs font-semibold text-brand-700 hover:text-brand-800 hover:underline"
              >
                Forgot password?
              </button>
            </div>
            <div className="relative mt-1.5">
              <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
              <input
                id="manager-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                placeholder="Enter your manager password"
                {...register('password')}
                className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-10 text-sm text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-3 top-2.5 text-slate-400 hover:text-slate-600"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {errors.password && (
              <p className="mt-1 text-xs text-red-600">{errors.password.message}</p>
            )}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-xl bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-800 disabled:opacity-60"
          >
            {isSubmitting ? 'Verifying Manager...' : 'Sign In to Manager Portal'}
          </button>
        </form>

        <div className="mt-6 border-t border-slate-100 pt-4 text-center">
          <Link
            to="/login"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-brand-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Admin, Staff &amp; Customer Login
          </Link>
        </div>
      </div>

      <p className="mt-6 text-center text-xs text-slate-400">
        &copy; {new Date().getFullYear()} Bill My Milk &bull; Smart Milk Billing &amp; Delivery
        Management
      </p>

      <Modal
        open={recoveryOpen}
        onClose={() => setRecoveryOpen(false)}
        title="Manager Password Recovery"
        maxWidthClass="max-w-md"
      >
        <form onSubmit={handleRecoverySubmit} className="space-y-4">
          <p className="text-xs leading-relaxed text-slate-600">
            For security, Manager credentials cannot be reset via unauthenticated browser links.
            Submit your Manager email/username to log a recovery audit event and view server CLI
            recovery instructions.
          </p>
          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Manager Email or Username
            </label>
            <div className="relative mt-1">
              <KeyRound className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <input
                required
                minLength={3}
                value={recoveryIdent}
                onChange={(e) => setRecoveryIdent(e.target.value)}
                placeholder="manager@example.com"
                className="w-full rounded-xl border border-slate-300 py-2 pl-9 pr-3 text-sm"
              />
            </div>
          </div>

          {recoveryMessage && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
              {recoveryMessage}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={() => setRecoveryOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={recovering}
              className="rounded-xl bg-brand-700 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
            >
              {recovering ? 'Submitting...' : 'Request Recovery Instructions'}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
