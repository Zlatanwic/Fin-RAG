import typography from '@tailwindcss/typography'

/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        surface: {
          0: '#09090b',
          1: '#0f0f12',
          2: '#15151b',
        },
      },
    },
  },
  plugins: [typography],
}


