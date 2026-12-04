// The group's NF monogram, traced from the original artwork.
const PATH =
  'M45.74 35.88 L45.74 49.85 L54.50 56.64 L76.35 73.18 L76.94 73.43 L97.56 73.43 L97.71 73.33 L97.71 66.44 L97.56 66.34 L96.58 66.34 L95.20 65.94 L94.27 65.45 L93.09 64.52 L92.15 63.44 L91.76 62.75 L91.26 61.42 L91.07 60.24 L91.07 31.50 L91.26 30.81 L91.26 30.31 L91.76 29.04 L92.45 27.95 L93.28 27.12 L94.37 26.33 L95.40 25.84 L97.66 25.34 L97.71 18.65 L97.61 18.55 L77.19 18.60 L77.19 59.30 L77.09 59.45 L76.85 59.40 L67.40 52.26 L46.24 36.02 L45.89 35.83Z M77.19 0.05 L23.06 0.00 L22.76 0.10 L22.71 0.25 L22.76 6.94 L23.01 7.09 L24.48 7.23 L25.81 7.73 L26.89 8.42 L28.17 9.79 L28.91 11.12 L29.31 12.65 L29.36 23.08 L29.11 23.18 L23.15 18.75 L22.56 18.50 L2.39 18.50 L2.29 18.60 L2.29 25.30 L4.60 25.84 L5.59 26.28 L6.72 27.12 L7.36 27.76 L8.24 29.13 L8.74 30.71 L8.78 59.35 L8.69 61.32 L8.54 61.96 L7.95 63.24 L7.36 64.07 L6.57 64.86 L4.80 65.94 L3.57 66.34 L2.34 66.49 L2.34 73.38 L22.81 73.38 L22.86 32.82 L23.06 32.73 L29.31 37.60 L29.31 88.09 L28.91 89.62 L28.12 90.99 L27.09 92.08 L26.21 92.72 L25.22 93.21 L23.84 93.60 L22.76 93.70 L22.71 99.80 L22.81 99.95 L43.13 100.00 L43.33 99.90 L43.33 80.51 L43.58 80.27 L71.28 80.22 L70.89 79.72 L53.17 66.49 L43.58 66.44 L43.38 66.19 L43.38 13.73 L43.63 13.58 L56.47 13.63 L56.57 13.73 L56.62 31.99 L69.86 42.18 L70.55 42.52 L70.64 42.37 L70.69 12.94 L70.94 11.81 L71.38 10.63 L72.61 8.96 L73.60 8.17 L74.58 7.63 L75.81 7.23 L76.85 7.19 L77.29 7.04 L77.34 0.30Z'

export default function Logo({ size = 40, color = '#00002E', tile = false, className = '' }) {
  const mark = (
    <svg width={tile ? size * 0.68 : size} height={tile ? size * 0.68 : size} viewBox="0 0 100 100" aria-hidden={tile} role={tile ? undefined : 'img'} aria-label={tile ? undefined : 'Friends And Family Funding'}>
      <path fill={color} fillRule="evenodd" d={PATH} />
    </svg>
  )
  if (!tile) return <span className={className}>{mark}</span>
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center rounded-xl shadow-sm ${className}`}
      style={{ width: size, height: size, backgroundColor: '#FFFFFF' }}
      role="img"
      aria-label="Friends And Family Funding"
    >
      {mark}
    </span>
  )
}
