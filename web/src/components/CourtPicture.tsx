/** A padel court seen from the back corner, with a lob on its way over the net. */
export function CourtPicture() {
  return (
    <svg
      className="court-picture"
      viewBox="500 110 1000 660"
      preserveAspectRatio="xMinYMax slice"
      aria-hidden="true"
    >
      <polygon className="floor" points="541,778 1719,778 1087,337 719,337" />
      <polygon className="glass" points="719,337 1087,337 1096,224 716,224" />
      <polygon
        className="glass side"
        points="1719,778 1087,337 1096,224 1145,239 1486,339 1862,420"
      />
      <path
        className="mesh"
        d="M716 224V185H1100L1096 224M1100 185L1150 193L1145 239M793 337V224M866 337V224M940 337L944 224M1013 337L1020 224M1553 662L1621 379M1438 582L1486 339M1353 523L1389 311M1289 478L1316 289M1196 413L1214 259M1162 389L1177 248M1133 369L1145 239M1108 352L1119 231"
      />
      <path
        className="lines"
        d="M541 778L719 337H1087L1719 778M606 617H1488M710 361H1121M1047 617L915 361"
      />
      <polygon className="net" points="677,442 1237,442 1244,392 675,392" />
      <path className="lob" d="M1398 554C1290 385 1160 219 1019 219C945 219 905 262 867 316" />
      <circle className="lob-ball" cx="867" cy="316" r="11" />
    </svg>
  )
}
