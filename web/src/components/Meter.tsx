/** How much of something is in the good range. The number is written beside it. */
export function Meter({ share }: { share: number }) {
  return (
    <span className="meter" aria-hidden="true">
      <i style={{ width: `${share * 100}%` }} />
    </span>
  )
}
