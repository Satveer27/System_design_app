/** Blurred, drifting glows that fill the nearest positioned ancestor. */
export function Aurora() {
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute inset-0 -z-10 overflow-hidden [mask-image:radial-gradient(closest-side,black_60%,transparent)]"
    >
      <div className="absolute top-0 left-12 size-96 rounded-full bg-aurora-1 opacity-30 blur-[100px] motion-safe:animate-drift" />
      <div className="absolute top-12 left-1/3 size-96 rounded-full bg-aurora-2 opacity-25 blur-[120px] motion-safe:animate-drift motion-safe:[animation-delay:-8s]" />
      <div className="absolute right-12 bottom-0 size-96 rounded-full bg-aurora-3 opacity-20 blur-[120px] motion-safe:animate-drift motion-safe:[animation-delay:-16s]" />
    </div>
  )
}
