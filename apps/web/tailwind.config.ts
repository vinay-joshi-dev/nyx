import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        nyx: {
          bg: '#F7F7F5',
          surface: '#FFFFFF',
          subtle: '#F1F1EE',
          text: '#191919',
          muted: '#707070',
          border: '#E7E7E4',
          accent: '#315E55',
          'accent-hover': '#264B43',
          'accent-soft': '#EDF3F1',
          amber: '#9A6700',
          'amber-soft': '#FDF7E7',
          red: '#B42318',
          'red-soft': '#FEF0EE',
        },
      },
      fontFamily: {
        sans: ['var(--font-inter)', 'system-ui', 'sans-serif'],
        serif: ['var(--font-newsreader)', 'Georgia', 'serif'],
        mono: ['var(--font-mono)', 'ui-monospace', 'monospace'],
      },
    },
  },
  plugins: [],
};

export default config;
