import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./src/**/*.{js,ts,jsx,tsx,mdx}'],
  theme: {
    extend: {
      colors: {
        obsidian: '#07080c',
        ink: '#0c0e14',
        graphite: '#141821',
        paper: '#eae4d8',
        bone: '#d8d1c2',
        amber: '#e7b879',
        cyan: '#7ee3e0',
        muted: '#8b93a3',
      },
      fontFamily: {
        sans: ['var(--font-sans)', 'Inter', 'system-ui', 'sans-serif'],
        display: ['var(--font-display)', 'Georgia', 'serif'],
        mono: ['var(--font-mono)', 'ui-monospace', 'monospace'],
      },
      boxShadow: {
        spotlight: '0 0 120px 20px rgba(231,184,121,0.08)',
        card: '0 40px 100px -30px rgba(0,0,0,0.9)',
        glow: '0 0 40px rgba(126,227,224,0.28)',
      },
      keyframes: {
        grain: {
          '0%, 100%': { transform: 'translate(0, 0)' },
          '10%': { transform: 'translate(-5%, -10%)' },
          '20%': { transform: 'translate(-15%, 5%)' },
          '30%': { transform: 'translate(7%, -25%)' },
          '40%': { transform: 'translate(-5%, 25%)' },
          '50%': { transform: 'translate(-15%, 10%)' },
          '60%': { transform: 'translate(15%, 0%)' },
          '70%': { transform: 'translate(0%, 15%)' },
          '80%': { transform: 'translate(3%, 35%)' },
          '90%': { transform: 'translate(-10%, 10%)' },
        },
        sweep: {
          '0%': { transform: 'translateY(-120%)' },
          '100%': { transform: 'translateY(220%)' },
        },
      },
      animation: {
        grain: 'grain 8s steps(10) infinite',
        sweep: 'sweep 2.4s ease-in-out infinite',
      },
    },
  },
  plugins: [],
};

export default config;
