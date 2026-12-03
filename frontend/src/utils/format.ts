export const MONTH_NAMES = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

export function formatINR(value: string | number | null | undefined): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return '₹0.00';
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(num);
}

export function formatLitres(mlOrLitres: number | string, isMl = false): string {
  const val = isMl ? Number(mlOrLitres) / 1000 : Number(mlOrLitres);
  if (Number.isNaN(val)) return '0.000 L';
  return `${val.toFixed(3)} L`;
}

export function formatMonthYear(year: number, month: number): string {
  return `${MONTH_NAMES[month - 1] || month} ${year}`;
}

export function todayIST(): string {
  const now = new Date();
  const fmt = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });
  return fmt.format(now);
}

export function currentMonthYearIST(): { year: number; month: number } {
  const iso = todayIST();
  const [y, m] = iso.split('-').map(Number);
  return { year: y, month: m };
}
