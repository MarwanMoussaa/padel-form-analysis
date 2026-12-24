/** Where to put the phone, drawn on the court from above, and how to set it. */
export function FilmingTips() {
  return (
    <aside className="card tips">
      <h2>For the best result</h2>
      <svg
        className="tips-court"
        viewBox="0 0 260 150"
        role="img"
        aria-label="Phone behind the back glass, in the middle, seeing your whole half of the court"
      >
        <path className="view" d="M130 128L34 16H226Z" />
        <path className="lines" d="M50 16V106H210V16M50 42H210M130 42V16" />
        <path className="glass" d="M50 106H210" />
        <rect className="phone" x="117" y="122" width="26" height="14" rx="4" />
      </svg>
      <ul>
        <li>
          Film from behind the back glass, in the middle, about 3 m up and as far back as you can.
        </li>
        <li>Keep your whole half of the court in the picture.</li>
        <li>Use 1080p at 60 frames a second, in good light.</li>
        <li>Keep the phone still, on a tripod or fixed to the fence.</li>
        <li>Ask the other players before you film them.</li>
      </ul>
    </aside>
  )
}
