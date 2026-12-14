export function dateLabel(value) {
  if (!value) return 'No activity yet';
  const date = new Date(value.length === 10 ? value + 'T12:00:00' : value);
  return Number.isNaN(date.valueOf()) ? value : date.toLocaleDateString(undefined, { dateStyle: 'medium' });
}
