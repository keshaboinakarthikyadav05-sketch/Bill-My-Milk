import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { useNavigate } from 'react-router-dom';
import { KeyRound, ShieldAlert } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { extractApiError } from '../../services/api';
import { getRoleHomePath } from '../../routes/ProtectedRoute';

const schema = z
  .object({
    current_password: z.string().min(1, 'Current password is required.'),
    new_password: z
      .string()
      .min(8, 'New password must be at least 8 characters.')
      .regex(/[A-Za-z]/, 'Must include at least one letter.')
      .regex(/[0-9]/, 'Must include at least one digit.')
      .refine((v) => !/\s/.test(v), 'Must not contain spaces.'),
    confirm_password: z.string().min(1, 'Please confirm your new password.'),
  })
  .refine((vals) => vals.new_password === vals.confirm_password, {
    message: 'New passwords do not match.',
    path: ['confirm_password'],
  });

type FormValues = z.infer<typeof schema>;

export const ChangePasswordPage: React.FC = () => {
  const { user, changePassword, logout } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
  });

  if (!user) return null;

  const onSubmit = async (values: FormValues) => {
    setServerError(null);
    try {
      const updated = await changePassword(values.current_password, values.new_password);
      showToast('Password updated successfully.');
      navigate(getRoleHomePath(updated.role), { replace: true });
    } catch (err) {
      setServerError(extractApiError(err, 'Failed to change password.'));
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-700 text-white">
            <KeyRound className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900">Update Password</h1>
            <p className="text-xs text-slate-500">
              Account: {user.display_name} (@{user.username})
            </p>
          </div>
        </div>

        {user.must_change_password && (
          <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs font-medium text-amber-900">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
            <span>
              Security requirement: you must change your temporary/initial password before
              continuing to Bill My Milk.
            </span>
          </div>
        )}

        {serverError && (
          <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-700">
              Current Password
            </label>
            <input
              type="password"
              autoComplete="current-password"
              {...register('current_password')}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:outline-none"
            />
            {errors.current_password && (
              <p className="mt-1 text-xs text-red-600">
                {errors.current_password.message}
              </p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700">
              New Password (8+ chars, letters & numbers)
            </label>
            <input
              type="password"
              autoComplete="new-password"
              {...register('new_password')}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:outline-none"
            />
            {errors.new_password && (
              <p className="mt-1 text-xs text-red-600">{errors.new_password.message}</p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700">
              Confirm New Password
            </label>
            <input
              type="password"
              autoComplete="new-password"
              {...register('confirm_password')}
              className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-brand-600 focus:outline-none"
            />
            {errors.confirm_password && (
              <p className="mt-1 text-xs text-red-600">
                {errors.confirm_password.message}
              </p>
            )}
          </div>

          <div className="flex items-center justify-between gap-3 pt-2">
            {user.must_change_password ? (
              <button
                type="button"
                onClick={async () => {
                  await logout();
                  navigate('/login');
                }}
                className="text-xs font-medium text-slate-500 hover:text-slate-700"
              >
                Sign out
              </button>
            ) : (
              <button
                type="button"
                onClick={() => navigate(getRoleHomePath(user.role))}
                className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Back
              </button>
            )}
            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-800 disabled:opacity-60"
            >
              {isSubmitting ? 'Saving...' : 'Save New Password'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
