import js from '@eslint/js'
import reactHooks from 'eslint-plugin-react-hooks'
import tseslint from 'typescript-eslint'

export default tseslint.config(
  { ignores: ['dist', 'src/api/schema.d.ts', 'playwright-report', 'test-results'] },
  js.configs.recommended,
  ...tseslint.configs.strict,
  reactHooks.configs.flat.recommended,
  {
    // Hilfsskripte laufen in Node und steuern einen Browser.
    files: ['scripts/**'],
    languageOptions: {
      globals: { process: 'readonly', URL: 'readonly', localStorage: 'readonly', window: 'readonly' },
    },
  },
)
