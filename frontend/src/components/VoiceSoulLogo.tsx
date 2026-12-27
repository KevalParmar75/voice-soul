export function VoiceSoulLogo({ prefix = "" }: { prefix?: string }) {
  return (
    <svg viewBox="0 0 1744 328" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id={prefix + "voice-bars"} x1="0" y1="110" x2="240" y2="320" gradientUnits="userSpaceOnUse">
          <stop stopColor="#191acc" />
          <stop offset=".48" stopColor="#403ce6" />
          <stop offset=".8" stopColor="#9687ed" />
          <stop offset="1" stopColor="#edbfd0" />
        </linearGradient>
        <linearGradient id={prefix + "voice-light"} x2="1" y2="1">
          <stop stopColor="#6867ed" />
          <stop offset="1" stopColor="#ebd1fa" />
        </linearGradient>
        <linearGradient id={prefix + "voice-warm"} x2="1" y2=".6">
          <stop stopColor="#d69dc7" />
          <stop offset="1" stopColor="#ffab73" />
        </linearGradient>
        <linearGradient id={prefix + "soul-text"} x1="1230" y1="112" x2="1742" y2="227" gradientUnits="userSpaceOnUse">
          <stop stopColor="#2826ff" />
          <stop offset=".25" stopColor="#7258df" />
          <stop offset=".52" stopColor="#e59894" />
          <stop offset=".72" stopColor="#ffa461" />
          <stop offset="1" stopColor="#f77722" />
        </linearGradient>
      </defs>
      <g fill={`url(#${prefix}voice-bars)`}>
        <rect x="1" y="136" width="44" height="58" rx="22" />
        <rect x="62" y="103" width="44" height="125" rx="22" />
        <rect x="124" y="61" width="51" height="207" rx="25.5" />
        <rect x="193" y="1" width="66" height="326" rx="33" />
      </g>
      <path fill={`url(#${prefix}voice-light)`} d="M193 122V34a33 33 0 0 1 66 0v169q-7-74-66-81Z" />
      <g fill="#f77924">
        <rect x="279" y="61" width="51" height="207" rx="25.5" />
        <rect x="349" y="102" width="44" height="126" rx="22" />
        <rect x="410" y="136" width="44" height="58" rx="22" />
      </g>
      <path fill={`url(#${prefix}voice-warm)`} d="M279 240V86.5a25.5 25.5 0 0 1 51 0V138q-43 34-51 102Z" />
      <path fill="#ffc09d" opacity=".53" d="M279 240q8-68 51-102v104.5a25.5 25.5 0 0 1-51 0Z" />
      <g fill="currentColor" fillRule="evenodd">
        <path d="M523 66h41l52 143 53-143h41l-71 183h-46Z" />
        <path d="M759 108a74 72 0 1 0 0 144 74 72 0 1 0 0-144m0 33a36 39 0 1 0 0 78 36 39 0 1 0 0-78" />
        <circle cx="863" cy="82" r="21" />
        <path d="M844 112h38v137h-38Z" />
        <path d="M1030 157l-39 4q-8-20-30-20c-43 0-43 78 0 78q22 0 30-21l39 3q-12 51-69 51c-94 0-94-144 0-144q55 0 69 49Z" />
        <path d="M1174 191h-101q4 29 34 29 19 0 27-15h37q-13 47-65 47c-95 0-96-144-1-144q73 0 69 83Zm-101-25h63q-5-26-31-26t-32 26Z" />
      </g>
      <path fill={`url(#${prefix}soul-text)`} fillRule="evenodd" d="M1385 121h-46q-2-26-33-26-31 0-31 20c0 31 115 10 115 81q0 60-82 60-79 0-83-67h47q4 31 37 31 35 0 35-22c0-32-114-11-114-81q0-58 76-58 75 0 79 62Z
        M1472 108a76 73 0 1 0 0 146 76 73 0 1 0 0-146m0 34a35 39 0 1 0 0 78 35 39 0 1 0 0-78
        M1559 110h41v83q0 28 24 28t24-28v-83h41v83q0 62-65 62t-65-62Z
        M1703 64h40v187h-40Z" />
    </svg>
  );
}
