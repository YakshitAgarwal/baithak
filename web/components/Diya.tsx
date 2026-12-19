export function Diya({ className = "h-11 w-11" }: { className?: string }) {
  return (
    <svg viewBox="0 0 48 48" className={className} aria-hidden>
      <circle cx="24" cy="24" r="22" fill="#F6DDE3" />
      <path d="M24 8c4 5 6 8 6 12a6 6 0 0 1-12 0c0-2 1-4 3-6 0 2 1 3 2 3-1-4 0-6 1-9z" fill="#E8A33D" />
      <path d="M24 14c2 3 3 4.500 3 6.500a3 3 0 0 1-6 0c0-1.200.600-2.200 1.500-3 0 1 .500 1.500 1 1.500-.500-2 0-3.500.500-5z" fill="#F7D774" />
      <path d="M10 28h28c0 7-6 11-14 11s-14-4-14-11z" fill="#A12D52" />
      <path d="M13 31h22" stroke="#E8A33D" strokeWidth="1.500" strokeLinecap="round" />
    </svg>
  );
}
