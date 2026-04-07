/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        apex: {
          950: '#0B1437', 900: '#0F172A', 800: '#1E293B',
          700: '#334155', cyan: '#38BDF8', blue: '#3B82F6',
        }
      },
      fontFamily: {
        sans:  ['Inter', 'system-ui', 'sans-serif'],
        mono:  ['JetBrains Mono', 'monospace'],
      }
    }
  },
  plugins: [],
  darkMode: 'class',
}
