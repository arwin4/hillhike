// Where a loop starts, as a sign instead of words (Arwin, 23 Dec): P for a car park, a train
// for a station. The label stays for screen readers and as a tooltip.
export default function StartIcon({ kind }: { kind: string }) {
  if (kind === 'car park') return (
    <svg className="sicon" width="20" height="20" viewBox="0 0 20 20" role="img" aria-label="Car park">
      <title>Car park</title>
      <rect width="20" height="20" rx="5" fill="#2E5F8A" />
      <path d="M7 15V5h3.6a3.1 3.1 0 0 1 0 6.2H7" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinejoin="round" />
    </svg>
  );
  if (kind === 'station') return (
    <svg className="sicon" width="20" height="20" viewBox="0 0 20 20" role="img" aria-label="Station">
      <title>Station</title>
      <rect width="20" height="20" rx="5" fill="#1E2B22" />
      <rect x="5.5" y="3.5" width="9" height="10" rx="2.5" fill="none" stroke="#fff" strokeWidth="1.8" />
      <path d="M5.8 8.6h8.4M7 17l1.6-3.2M13 17l-1.6-3.2" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="8" cy="11.2" r=".9" fill="#fff" /><circle cx="12" cy="11.2" r=".9" fill="#fff" />
    </svg>
  );
  return null;
}
