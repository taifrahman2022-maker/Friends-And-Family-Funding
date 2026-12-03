/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        brand: { 50: '#eef5fb', 100: '#d6e6f4', 500: '#2b6cb0', 600: '#1f4e78', 700: '#173b5c', 900: '#0d2236' },
      },
    },
  },
  plugins: [],
}
