import { defineConfig } from "@hey-api/openapi-ts";

export default defineConfig({
  input: "../../contracts/openapi.json",
  output: {
    path: "src/lib/api/generated",
    clean: true,
  },
  // 僅生成純 TypeScript 型別，不綁定生成 SDK，讓前端維持自控的 http-client.ts（對齊 D-17）
  plugins: ["@hey-api/typescript"],
});
