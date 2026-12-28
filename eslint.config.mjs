import nextCoreWebVitals from "eslint-config-next/core-web-vitals"
import nextTypescript from "eslint-config-next/typescript"

const config = [
  { ignores: [".next/**", "node_modules/**", "backend/**", "next-env.d.ts"] },
  ...nextCoreWebVitals,
  ...nextTypescript,
  { rules: { "react/no-unescaped-entities": "off" } },
  {
    // Minor project and generated code written before lint worked (audit D8).
    // Shown as warnings here; still errors in new code.
    files: ["components/gsp/**", "components/ui/**", "hooks/**"],
    rules: { "react-hooks/purity": "warn", "react-hooks/set-state-in-effect": "warn" },
  },
]

export default config
