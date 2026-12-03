import React, { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import {
  Eye,
  EyeOff,
  Lock,
  Milk,
  ShieldAlert,
  ShieldCheck,
  User as UserIcon,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { extractApiError } from '../../services/api';
import { getRoleHomePath } from '../../routes/ProtectedRoute';

const loginSchema = z.object({
  username: z.string().min(1, 'Username, email, or WhatsApp number is required.'),
  password: z.string().min(1, 'Password is required.'),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export const LoginPage: React.FC = () => {
  const { user, loading, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [serverError, setServerError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
  });

  if (!loading && user) {
    if (user.must_change_password) {
      return <Navigate to="/change-password" replace />;
    }
    return <Navigate to={getRoleHomePath(user.role)} replace />;
  }

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);
    try {
      const loggedIn = await login(values.username.trim(), values.password, 'standard');
      if (loggedIn.must_change_password) {
        navigate('/change-password', { replace: true });
      } else {
        const fromPath = (location.state as { from?: { pathname?: string } } | null)?.from
          ?.pathname;
        const targetHome = getRoleHomePath(loggedIn.role);
        const safeReturn =
          fromPath && fromPath.startsWith(targetHome) ? fromPath : targetHome;
        navigate(safeReturn, { replace: true });
      }
    } catch (err) {
      setServerError(extractApiError(err, 'Unable to sign in. Check your credentials.'));
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      {/* Brand Panel */}
      <div className="hidden flex-col justify-between bg-brand-900 p-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-white/15">
            <Milk className="h-6 w-6 text-brand-200" />
          </div>
          <div>
            <div className="text-xl font-bold tracking-tight">Bill My Milk</div>
            <div className="text-xs text-brand-200">
              Smart Milk Billing &amp; Delivery Management
            </div>
          </div>
        </div>

        <div className="max-w-md space-y-6">
          <h1 className="text-4xl font-extrabold leading-tight">
            Smart Milk Billing &amp; Delivery Management
          </h1>
          <p className="text-base text-brand-100/90">
            Unified portal for dairy administrators, morning and evening delivery staff,
            and household milk subscribers.
          </p>
          <div className="space-y-3 pt-2 text-sm text-brand-100">
            <div className="flex items-center gap-2.5">
              <ShieldCheck className="h-4 w-4 text-brand-300" />
              <span>Role-isolated portals for Admin, Staff, and Customers</span>
            </div>
            <div className="flex items-center gap-2.5">
              <ShieldCheck className="h-4 w-4 text-brand-300" />
              <span>Effective-dated milk pricing and immutable PDF invoices</span>
            </div>
            <div className="flex items-center gap-2.5">
              <ShieldCheck className="h-4 w-4 text-brand-300" />
              <span>Customer-wise monthly logs, Excel exports, and WhatsApp billing</span>
            </div>
          </div>
        </div>

        <div className="text-xs text-brand-300">
          &copy; {new Date().getFullYear()} Bill My Milk &bull; Asia/Kolkata (IST)
        </div>
      </div>

      {/* Login Form */}
      <div className="flex flex-col items-center justify-center bg-slate-50 p-6 sm:p-10">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <div className="mb-7 flex items-center gap-3 lg:hidden">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-700 text-white">
              <Milk className="h-5 w-5" />
            </div>
            <div>
              <div className="text-lg font-bold text-slate-900">Bill My Milk</div>
              <div className="text-xs text-brand-700">
                Smart Milk Billing &amp; Delivery Management
              </div>
            </div>
          </div>

          <h2 className="text-2xl font-bold text-slate-900">Sign in to Bill My Milk</h2>
          <p className="mt-1 text-sm text-slate-500">
            Enter your administrator username, staff username, or registered WhatsApp number.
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
                htmlFor="username"
                className="block text-sm font-medium text-slate-700"
              >
                Username / Email / WhatsApp Number
              </label>
              <div className="relative mt-1.5">
                <UserIcon className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="username"
                  type="text"
                  autoComplete="username"
                  placeholder="Enter username or 10-digit WhatsApp"
                  {...register('username')}
                  className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pl-10 pr-3.5 text-sm text-slate-900 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                />
              </div>
              {errors.username && (
                <p className="mt-1 text-xs text-red-600">{errors.username.message}</p>
              )}
            </div>

            <div>
              <label
                htmlFor="password"
                className="block text-sm font-medium text-slate-700"
              >
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  placeholder="Enter your password"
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
              {isSubmitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-6 border-t border-slate-100 pt-5 text-center space-y-2">
            <p className="flex items-center justify-center gap-1.5 text-xs text-slate-600">
              <ShieldAlert className="h-3.5 w-3.5 text-brand-700" />
              <span>Admin account provisioning?</span>{' '}
              <Link
                to="/manager/login"
                className="font-semibold text-brand-700 hover:text-brand-800 hover:underline"
              >
                Manager Login
              </Link>
            </p>
          </div>
        </div>
        <p className="mt-6 text-center text-xs text-slate-400">
          &copy; {new Date().getFullYear()} Bill My Milk. All rights reserved.
        </p>
      </div>
    </div>
  );
};
