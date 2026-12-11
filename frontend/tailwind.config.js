/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        enterprise: {
          50: "#f0f4f8",
          100: "#d9e2ec",
          500: "#2454a1",
          600: "#1a3e78",
          700: "#142f5c",
          900: "#0b192e",
        },
      },
    },
  },
  plugins: [],
};
