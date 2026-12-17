import type { Config } from 'tailwindcss';

const config: Config = {
  darkMode: ['class'],
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Inter"', '"Noto Sans Tamil"', 'system-ui', 'sans-serif'],
        serif: ['"Inter"', '"Noto Serif Tamil"', 'Georgia', 'serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
        tamil: ['"Noto Sans Tamil"', '"IBM Plex Sans"', 'sans-serif'],
      },
      colors: {
        canvas: '#F7F8F8',
        surface: '#FFFFFF',
        subtle: '#F5F5F5',
        ink: '#152337',
        muted: '#5C6C80',
        border: '#DFE4EA',
        accent: {
          DEFAULT: '#213C60',
          foreground: '#FFFFFF',
          soft: '#EAF0F7',
        },
        saffron: {
          DEFAULT: '#925C19',
          soft: '#FAFAFA',
        },
        crimson: {
          DEFAULT: '#B42318',
          soft: '#FFFFFF',
        },
        emerald: {
          DEFAULT: '#267568',
          soft: '#F5F5F5',
        },
      },
    },
  },
  plugins: [],
};

export default config;
