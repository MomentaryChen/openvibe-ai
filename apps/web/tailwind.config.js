/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}"
  ],
  theme: {
    extend: {
      colors: {
        openvibe: {
          bg: "#0A0A0A",
          surface: "rgba(255,255,255,0.04)",
          cyan: "#22d3ee",
          indigo: "#818cf8",
          muted: "rgba(245,245,245,0.65)"
        }
      },
      boxShadow: {
        glow: "0 0 80px rgba(56,189,248,0.12)",
        "glow-sm": "0 0 32px rgba(34,211,238,0.2)",
        card: "0 0 0 1px rgba(34,211,238,0.12), 0 0 48px rgba(34,211,238,0.15)"
      },
      animation: {
        "pulse-soft": "pulse-soft 2s ease-in-out infinite",
        shimmer: "shimmer 1.6s ease-in-out infinite"
      },
      keyframes: {
        "pulse-soft": {
          "0%, 100%": { opacity: "0.55" },
          "50%": { opacity: "1" }
        },
        shimmer: {
          "0%": { backgroundPosition: "200% 0" },
          "100%": { backgroundPosition: "-200% 0" }
        }
      }
    }
  },
  plugins: []
};
