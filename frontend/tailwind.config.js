/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#eefaf3',
          100: '#d7f2e2',
          200: '#b2e4c8',
          300: '#7fcfa5',
          400: '#49b47e',
          500: '#259761',
          600: '#17794c',
          700: '#13603e',
          800: '#124d34',
          900: '#0f3f2b',
          950: '#072318',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        display: ['Plus Jakarta Sans', 'Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
