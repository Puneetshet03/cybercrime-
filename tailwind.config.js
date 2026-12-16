
/** @type {import('tailwindcss').Config} */
export default {
    content: [
        "./index.html",
        "./src/**/*.{js,ts,jsx,tsx}",
    ],
    theme: {
        extend: {
            colors: {
                cyber: {
                    background: "#080d1b",
                    panel: "#101a30",
                    blue: "#2563eb",
                    cyan: "#22d3ee",
                    purple: "#8b5cf6",
                },
            },
        },
    },
    plugins: [],
};
