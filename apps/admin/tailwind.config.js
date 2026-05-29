/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        admin: {
          bg: "#0f1117",
          panel: "#171a23",
          border: "#2a3142",
          accent: "#60a5fa",
          muted: "#94a3b8",
          danger: "#f87171",
          warn: "#fbbf24",
          success: "#34d399",
        },
      },
    },
  },
  plugins: [],
};
