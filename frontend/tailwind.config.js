/** @type {import('tailwindcss').Config} */
// Palette: bottle green (trust, the group), marigold (attention: dues, the collection window),
// flag red only for overdue, ink for text, a cool mist page background with a kantha-stitch pattern.
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Hind Siliguri"', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
      },
      colors: {
        brand: {
          50: '#EEF5F1', 100: '#D5E8DD', 200: '#A9D0BB', 300: '#74B293', 400: '#3F8F6A',
          500: '#1F7350', 600: '#145E42', 700: '#0F4C3A', 800: '#0B3A2C', 900: '#072A20',
        },
        marigold: { 50: '#FDF6E8', 100: '#FAE8C2', 400: '#ECB65A', 500: '#E3A13A', 600: '#C4821F', 700: '#9A6414' },
        flag: { 50: '#FCEDEE', 500: '#C8323C', 700: '#9E2129' },
        ink: { DEFAULT: '#1C2823', soft: '#4A5A53', faint: '#7C8A84' },
        mist: '#F2F6F3',
      },
      boxShadow: {
        card: '0 1px 0 rgba(15,76,58,0.06), 0 6px 18px -10px rgba(15,76,58,0.25)',
      },
    },
  },
  plugins: [],
}
