export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <span className="brand-lockup" aria-label="AeroDK AI">
      <span className="brand-mark" aria-hidden="true">
        <svg width="21" height="21" viewBox="0 0 24 24" fill="none">
          <path d="M4.2 15.7c3.8-6.2 8.2-9 15.6-9.2-1.6 6.7-5.2 11.1-11.5 12.1" stroke="currentColor" strokeWidth="1.45" strokeLinecap="round" />
          <path d="M7.4 18.5 4.7 21m7.6-8.2 2.2 2.2M9 9.2l-2.4-.6" stroke="currentColor" strokeWidth="1.35" strokeLinecap="round" />
          <circle cx="14.8" cy="9.9" r="1.15" fill="currentColor" />
        </svg>
      </span>
      <span>
        <span className="brand-name">AeroDK AI</span>
        {!compact && <span className="brand-sub">Orbital intelligence</span>}
      </span>
    </span>
  );
}
