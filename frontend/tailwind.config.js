export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        forest: { 50: '#f0f7f3', 100: '#dcede4', 200: '#b9dbca', 300: '#8bc2a8', 400: '#5aa383', 500: '#2f8a68', 600: '#1f6e53', 700: '#175a44', 800: '#124836', 900: '#0d3a2c', 950: '#072219' },
        ink: { 900: '#161b18', 700: '#2c352f', 500: '#5b665f', 400: '#7f8a83', 300: '#aab3ad', 200: '#d8dedb', 100: '#ebefed', 50: '#f6f8f7' },
      },
      fontFamily: { sans: ['Inter', 'ui-sans-serif', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'], mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'] },
      boxShadow: { card: '0 1px 2px rgba(13,58,44,.05), 0 4px 16px -6px rgba(13,58,44,.08)' },
    },
  },
  plugins: [],
}
