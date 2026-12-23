/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        cream: "#F8F3EA",
        pink: "#E9B8C1",
        sage: "#9CAA91",
        beige: "#D9C4A5",
        brown: "#57483D",
      },
      boxShadow: {
        soft: "0 10px 30px rgba(87, 72, 61, 0.08)",
      },
    },
  },
  plugins: [],
};
