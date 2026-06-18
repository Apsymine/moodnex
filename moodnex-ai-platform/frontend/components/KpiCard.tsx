type KpiCardProps = {
  label: string;
  value: string;
  detail?: string;
};

export default function KpiCard({ label, value, detail }: KpiCardProps) {
  return (
    <article className="kpi-card">
      <p className="kpi-card__label">{label}</p>
      <strong className="kpi-card__value">{value}</strong>
      {detail ? <span className="kpi-card__detail">{detail}</span> : null}
    </article>
  );
}
