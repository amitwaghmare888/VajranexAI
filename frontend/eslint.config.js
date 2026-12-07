// @ts-check
import js from '@eslint/js'
import prettier from 'eslint-config-prettier'
import boundaries from 'eslint-plugin-boundaries'
import reactHooks from 'eslint-plugin-react-hooks'
import reactRefresh from 'eslint-plugin-react-refresh'
import { defineConfig, globalIgnores } from 'eslint/config'
import globals from 'globals'
import tseslint from 'typescript-eslint'

/**
 * Feature-sliced boundaries (engineering-standards):
 *   app      -> pages, features (public index.ts only), shared
 *   pages    -> features (public index.ts only), shared
 *   features -> shared, other features (public index.ts only)
 *   shared   -> shared
 * Imports inside one element (e.g. within a single feature) are always allowed.
 * src/main.tsx (bootstrap) and src/styles are outside the layer model.
 * Test files (*.test.ts[x]) may additionally import the shared test helpers in src/test.
 */
const to = (/** @type {Record<string, string>} */ element) => ({ to: { element } })
const featurePublicApi = to({ type: 'feature', fileInternalPath: 'index.ts' })
const components = to({ type: 'components' })
const shared = to({ type: 'shared' })
const testSupport = to({ type: 'test' })

const layerPolicies = [
  {
    from: { element: { type: 'app' } },
    allow: [to({ type: 'pages' }), featurePublicApi, components, shared],
  },
  { from: { element: { type: 'pages' } }, allow: [featurePublicApi, components, shared] },
  { from: { element: { type: 'feature' } }, allow: [featurePublicApi, components, shared] },
  { from: { element: { type: 'components' } }, allow: [shared] },
  { from: { element: { type: 'shared' } }, allow: [shared] },
  { from: { element: { type: 'test' } }, allow: [shared] },
]

/** @param {typeof layerPolicies} policies */
const boundaryRule = (policies) => [
  'error',
  {
    default: 'disallow',
    message: 'Layer violation: see the feature-sliced rules in eslint.config.js.',
    policies,
  },
]

export default defineConfig([
  globalIgnores(['dist', 'coverage', 'src/shared/api/schema.d.ts']),

  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      js.configs.recommended,
      tseslint.configs.strictTypeChecked,
      tseslint.configs.stylisticTypeChecked,
      reactHooks.configs.flat['recommended-latest'],
      reactRefresh.configs.vite,
    ],
    languageOptions: {
      ecmaVersion: 2023,
      globals: globals.browser,
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      '@typescript-eslint/no-explicit-any': 'error',
      '@typescript-eslint/consistent-type-imports': ['error', { fixStyle: 'inline-type-imports' }],
      '@typescript-eslint/restrict-template-expressions': ['error', { allowNumber: true }],
    },
  },

  {
    files: ['src/**/*.{ts,tsx}'],
    plugins: { boundaries },
    settings: {
      'import/resolver': { typescript: { project: './tsconfig.app.json' } },
      'boundaries/include': ['src/**/*'],
      'boundaries/elements': [
        { type: 'app', pattern: 'src/app' },
        { type: 'pages', pattern: 'src/pages' },
        { type: 'feature', pattern: 'src/features/*', capture: ['feature'] },
        { type: 'components', pattern: 'src/components' },
        { type: 'shared', pattern: 'src/shared' },
        { type: 'test', pattern: 'src/test' },
      ],
    },
    rules: {
      'boundaries/dependencies': boundaryRule(layerPolicies),
    },
  },

  {
    files: ['src/**/*.test.{ts,tsx}'],
    rules: {
      'boundaries/dependencies': boundaryRule(
        layerPolicies.map((policy) => ({ ...policy, allow: [...policy.allow, testSupport] })),
      ),
    },
  },

  {
    // Generated shadcn/ui primitives: relax purely stylistic rules so `shadcn add` output stays
    // lint-clean. Type-safety rules still apply.
    files: ['src/shared/ui/**/*.tsx'],
    rules: {
      'react-refresh/only-export-components': 'off',
      '@typescript-eslint/consistent-type-definitions': 'off',
      '@typescript-eslint/no-confusing-void-expression': 'off',
    },
  },

  {
    files: ['**/*.js'],
    extends: [js.configs.recommended],
    languageOptions: { globals: globals.node },
  },

  prettier,
])
