export const defaultPeriod = { start: "2025-07-01", end: "2026-06-30" };

const millisecondsPerDay = 86_400_000;

function formatDate(date) {
  const [year, month, day] = date.split("-");
  return `${day}/${month}/${year}`;
}

export function formatPeriod(period) {
  return `${formatDate(period.start)}–${formatDate(period.end)}`;
}

function isAvailableDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value < defaultPeriod.start || value > defaultPeriod.end) {
    return false;
  }
  const date = new Date(value);
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

export function getPeriodError({ start, end }) {
  if (!start || !end) return "Escolha as datas de início e fim.";
  if (!isAvailableDate(start) || !isAvailableDate(end)) {
    return `Escolha datas entre ${formatDate(defaultPeriod.start)} e ${formatDate(defaultPeriod.end)}.`;
  }
  if (start > end) return "A data de início deve ser anterior ou igual à data de fim.";
  return "";
}

export function periodDays({ start, end }) {
  return (Date.parse(end) - Date.parse(start)) / millisecondsPerDay + 1;
}

function shiftDate(value, yearsBack) {
  const [year, month, day] = value.split("-").map(Number);
  const targetYear = year - yearsBack;
  const lastDay = new Date(Date.UTC(targetYear, month, 0)).getUTCDate();
  return new Date(Date.UTC(targetYear, month - 1, Math.min(day, lastDay))).toISOString().slice(0, 10);
}

function shiftPeriod({ start, end }, yearsBack) {
  return { start: shiftDate(start, yearsBack), end: shiftDate(end, yearsBack) };
}

export function getComparison(period, requestedYear) {
  const endYear = Number(period.end.slice(0, 4));
  const years = [endYear - 1, endYear - 2];
  const year = years.includes(requestedYear) ? requestedYear : years[0];
  const yearsBack = endYear - year;
  const shifted = shiftPeriod(period, yearsBack);

  return {
    year, years, yearsBack, period: shifted,
    days: periodDays(shifted),
    referenceDays: periodDays(shiftPeriod(defaultPeriod, yearsBack)),
  };
}
