export function MetricCard({
  label,
  value,
  unit,
  icon,
}: {
  label: string;
  value: number | null | undefined;
  unit: string;
  icon: string;
}) {
  return (
    <section className="card metric">
      <span className="metric__icon" aria-hidden="true">
        {icon}
      </span>
      <span className="metric__label">{label}</span>
      <span className="metric__value">
        {value === null || value === undefined ? "—" : value.toFixed(1)}
        <small> {unit}</small>
      </span>
    </section>
  );
}
