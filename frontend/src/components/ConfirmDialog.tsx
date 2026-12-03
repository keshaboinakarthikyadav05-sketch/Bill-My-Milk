import React from 'react';
import { AlertTriangle } from 'lucide-react';
import { Modal } from './Modal';

interface ConfirmDialogProps {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  message: string;
  confirmLabel?: string;
  danger?: boolean;
  loading?: boolean;
}

export const ConfirmDialog: React.FC<ConfirmDialogProps> = ({
  open,
  onClose,
  onConfirm,
  title,
  message,
  confirmLabel = 'Confirm',
  danger = false,
  loading = false,
}) => (
  <Modal open={open} onClose={onClose} title={title} maxWidthClass="max-w-md">
    <div className="flex items-start gap-3">
      <div
        className={`rounded-full p-2 ${
          danger ? 'bg-red-100 text-red-700' : 'bg-brand-100 text-brand-700'
        }`}
      >
        <AlertTriangle className="h-5 w-5" />
      </div>
      <p className="text-sm text-slate-700">{message}</p>
    </div>
    <div className="mt-6 flex justify-end gap-2.5">
      <button
        type="button"
        onClick={onClose}
        disabled={loading}
        className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
      >
        Cancel
      </button>
      <button
        type="button"
        onClick={onConfirm}
        disabled={loading}
        className={`rounded-xl px-4 py-2 text-sm font-semibold text-white disabled:opacity-50 ${
          danger
            ? 'bg-red-600 hover:bg-red-700'
            : 'bg-brand-700 hover:bg-brand-800'
        }`}
      >
        {loading ? 'Processing...' : confirmLabel}
      </button>
    </div>
  </Modal>
);
