export default {
  'frontend/**/*.{ts,tsx,js,mjs}': [
    'node frontend/node_modules/prettier/bin/prettier.cjs --write',
    'node frontend/node_modules/oxlint/bin/oxlint -c frontend/.oxlintrc.json',
  ],
  'frontend/**/*.{css,json}': 'node frontend/node_modules/prettier/bin/prettier.cjs --write',
}
