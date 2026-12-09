/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        obsidian: "#09090b",
        surface: "#111114",
        border: "#27272a",
      },
    },
  },
  plugins: [],
};
