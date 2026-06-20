import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        aurora: {
          bg: "#0a0b14",
          panel: "#10121f",
          panel2: "#161a2c",
          border: "#232842",
          accent: "#7c5cff",
          accent2: "#2dd4bf",
          text: "#e6e8f0",
          muted: "#8b90a8",
        },
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
export default config;
