/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // Lumiere 品牌色系（小红书 + 美妆调性）
        brand: {
          primary: "#FF6B8A",       // 柔粉，按钮/选中
          "primary-light": "#FFE4EC", // 选中态背景
          bg: "#FFF8F5",            // 暖白主背景
          card: "#FFFFFF",
          text: "#3D3D3D",
          "text-muted": "#9B9B9B",
          success: "#A8B89A",        // 莫兰迪绿，已完成
          warning: "#E8A87C",        // 暖橙，待审稿
          pending: "#7BA7D9",        // 雾蓝，待选题
          border: "#F0E6E8",
        },
      },
      fontFamily: {
        sans: ["-apple-system", "PingFang SC", "Microsoft YaHei", "sans-serif"],
      },
      borderRadius: {
        card: "12px",
        btn: "8px",
        tag: "4px",
      },
      boxShadow: {
        soft: "0 2px 8px rgba(0,0,0,0.04)",
        card: "0 2px 12px rgba(255,107,138,0.08)",
      },
    },
  },
  plugins: [],
};
