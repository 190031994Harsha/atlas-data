// Tests of these scripts: cd app && npx vitest run --root ../android/web        (libraries come from app/node_modules)
import { fileURLToPath } from 'node:url';
const at = (p) => fileURLToPath(new URL(`../../app/node_modules/${p}`, import.meta.url));
export default { resolve: { alias: { pmtiles: at('pmtiles'), fflate: at('fflate') } }, cacheDir: at('.vite-android') };
