# Third-party dependency licence inventory

This file is a consolidated **metadata index** generated from the checked-in Node and Python licence inventories. It is not a legal notice bundle and does not replace the actual licence texts, copyright statements or NOTICE obligations of the packaged dependencies. Do not treat a licence expression, author or homepage in this table as a full attribution notice or legal advice.

- Node inventory (2026-12-19): **287 package entries / 292 name-version pairs** across 10 licence expressions; source: `pnpm --dir apps/app licenses list --json`.
- Python inventory (2026-12-19): **23 installed distributions**; source: `importlib.metadata.distributions()`.
- Scope limits: Node covers the full installed production+development graph. Python covers the current `.venv` (project/test tools) and not every optional-extra component in the all-groups SBOM.
- Companion collected licence/notice text bundle: `THIRD_PARTY_LICENSES.txt` (306 package versions, 1057262 bytes, sha256 `db30daf3d6880d2b58219605576e9ad722dff6a43133f385224cff362818489a`), with 8 explicitly unresolved package versions and metadata in `docs/compliance/licenses/LICENSE_BUNDLE_2026-12-19.json`.
- Limits: the text bundle collects locally installed root/packaged licence and notice files only. Some installed Node packages ship no root licence file (listed as unresolved), compound expressions still require legal review, optional Python extras are outside the current-environment inventory, and neither SBOM is signed or externally integrity-verified. This remains distribution evidence, not legal advice or a complete compliance certification.

## Node dependency entries

Grouped by pnpm-reported licence expression, then package name. `name@version` tokens are the identity to check in a future notice bundle.

### 0BSD (1 entries / 1 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `tslib@2.9.1` | 2.9.1 | 0BSD | Microsoft Corp. / https://www.typescriptlang.org/ |

### Apache-2.0 (9 entries / 10 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `@playwright/test@1.66.0` | 1.66.0 | Apache-2.0 | Microsoft Corporation / https://playwright.dev |
| `@swc/helpers@0.5.24` | 0.5.24 | Apache-2.0 | 강동윤 / https://swc.rs |
| `aria-query@5.3.0, aria-query@5.3.2` | 5.3.0, 5.3.2 | Apache-2.0 | Jesse Beach / https://github.com/A11yance/aria-query#readme |
| `baseline-browser-mapping@2.11.45` | 2.11.45 | Apache-2.0 | https://github.com/web-platform-dx/baseline-browser-mapping#readme |
| `expect-type@1.4.0` | 1.4.0 | Apache-2.0 | https://github.com/mmkal/expect-type#readme |
| `playwright@1.66.0` | 1.66.0 | Apache-2.0 | Microsoft Corporation / https://playwright.dev |
| `playwright-core@1.66.0` | 1.66.0 | Apache-2.0 | Microsoft Corporation / https://playwright.dev |
| `typescript@5.7.3` | 5.7.3 | Apache-2.0 | Microsoft Corp. / https://www.typescriptlang.org/ |
| `xml-name-validator@5.0.0` | 5.0.0 | Apache-2.0 | Domenic Denicola / https://github.com/jsdom/xml-name-validator#readme |

### BSD-2-Clause (2 entries / 2 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `entities@6.0.1` | 6.0.1 | BSD-2-Clause | Felix Boehm / https://github.com/fb55/entities#readme |
| `webidl-conversions@7.0.0` | 7.0.0 | BSD-2-Clause | Domenic Denicola / https://github.com/jsdom/webidl-conversions#readme |

### BSD-3-Clause (4 entries / 4 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `d3-ease@3.0.2` | 3.0.2 | BSD-3-Clause | Mike Bostock / https://d3js.org/d3-ease/ |
| `react-transition-group@4.4.5` | 4.4.5 | BSD-3-Clause | https://github.com/reactjs/react-transition-group#readme |
| `source-map-js@1.3.0` | 1.3.0 | BSD-3-Clause | Valentin 7rulnik Semirulnik / https://github.com/7rulnik/source-map-js |
| `tough-cookie@5.1.2` | 5.1.2 | BSD-3-Clause | Jeremy Stashewsky / https://github.com/salesforce/tough-cookie |

### CC-BY-4.0 (1 entries / 1 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `caniuse-lite@1.0.30001835` | 1.0.30001835 | CC-BY-4.0 | Ben Briggs / https://github.com/browserslist/caniuse-lite#readme |

### ISC (18 entries / 19 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `d3-array@3.2.5` | 3.2.5 | ISC | Mike Bostock / https://d3js.org/d3-array/ |
| `d3-color@3.1.1` | 3.1.1 | ISC | Mike Bostock / https://d3js.org/d3-color/ |
| `d3-format@3.1.3` | 3.1.3 | ISC | Mike Bostock / https://d3js.org/d3-format/ |
| `d3-interpolate@3.0.2` | 3.0.2 | ISC | Mike Bostock / https://d3js.org/d3-interpolate/ |
| `d3-path@3.1.1` | 3.1.1 | ISC | Mike Bostock / https://d3js.org/d3-path/ |
| `d3-scale@4.0.3` | 4.0.3 | ISC | Mike Bostock / https://d3js.org/d3-scale/ |
| `d3-shape@3.2.1` | 3.2.1 | ISC | Mike Bostock / https://d3js.org/d3-shape/ |
| `d3-time@3.1.1` | 3.1.1 | ISC | Mike Bostock / https://d3js.org/d3-time/ |
| `d3-time-format@4.1.1` | 4.1.1 | ISC | Mike Bostock / https://d3js.org/d3-time-format/ |
| `d3-timer@3.0.2` | 3.0.2 | ISC | Mike Bostock / https://d3js.org/d3-timer/ |
| `electron-to-chromium@1.5.511` | 1.5.511 | ISC | Kilian Valkhof / https://github.com/Kilian/electron-to-chromium#readme |
| `internmap@2.0.3` | 2.0.3 | ISC | Mike Bostock / https://github.com/mbostock/internmap/ |
| `lru-cache@5.1.1, lru-cache@10.4.3` | 5.1.1, 10.4.3 | ISC | Isaac Z. Schlueter / https://github.com/isaacs/node-lru-cache#readme |
| `picocolors@1.1.1` | 1.1.1 | ISC | Alexey Raspopov / https://github.com/alexeyraspopov/picocolors#readme |
| `saxes@6.0.0` | 6.0.0 | ISC | Louis-Dominique Dubeau / https://github.com/lddubeau/saxes#readme |
| `semver@6.3.2` | 6.3.2 | ISC | GitHub Inc. / https://github.com/npm/node-semver#readme |
| `siginfo@2.0.0` | 2.0.0 | ISC | Emil Bay / https://github.com/emilbayes/siginfo#readme |
| `yallist@3.1.1` | 3.1.1 | ISC | Isaac Z. Schlueter / https://github.com/isaacs/yallist#readme |

### MIT (249 entries / 252 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `@adobe/css-tools@4.5.0` | 4.5.0 | MIT | TJ Holowaychuk / https://github.com/adobe/css-tools#readme |
| `@asamuzakjp/css-color@3.2.0` | 3.2.0 | MIT | asamuzaK / https://github.com/asamuzaK/cssColor#readme |
| `@babel/code-frame@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-code-frame |
| `@babel/compat-data@7.29.17` | 7.29.17 | MIT | The Babel Team / https://github.com/babel/babel#readme |
| `@babel/core@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-core |
| `@babel/generator@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-generator |
| `@babel/helper-compilation-targets@7.29.17` | 7.29.17 | MIT | The Babel Team / https://github.com/babel/babel#readme |
| `@babel/helper-globals@7.29.17` | 7.29.17 | MIT | The Babel Team / https://github.com/babel/babel#readme |
| `@babel/helper-module-imports@7.29.17` | 7.29.17 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-helper-module-imports |
| `@babel/helper-module-transforms@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-helper-module-transforms |
| `@babel/helper-plugin-utils@7.29.17` | 7.29.17 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-helper-plugin-utils |
| `@babel/helper-string-parser@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-helper-string-parser |
| `@babel/helper-validator-identifier@7.29.20` | 7.29.20 | MIT | The Babel Team / https://github.com/babel/babel#readme |
| `@babel/helper-validator-option@7.29.17` | 7.29.17 | MIT | The Babel Team / https://github.com/babel/babel#readme |
| `@babel/helpers@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-helpers |
| `@babel/parser@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-parser |
| `@babel/plugin-transform-react-jsx-self@7.29.7` | 7.29.7 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-plugin-transform-react-jsx-self |
| `@babel/plugin-transform-react-jsx-source@7.29.7` | 7.29.7 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-plugin-transform-react-jsx-source |
| `@babel/runtime@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-runtime |
| `@babel/template@7.29.17` | 7.29.17 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-template |
| `@babel/traverse@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-traverse |
| `@babel/types@7.29.20` | 7.29.20 | MIT | The Babel Team / https://babel.dev/docs/en/next/babel-types |
| `@csstools/css-calc@2.1.4` | 2.1.4 | MIT | https://github.com/csstools/postcss-plugins/tree/main/packages/css-calc#readme |
| `@csstools/css-color-parser@3.1.0` | 3.1.0 | MIT | https://github.com/csstools/postcss-plugins/tree/main/packages/css-color-parser#readme |
| `@csstools/css-parser-algorithms@3.0.5` | 3.0.5 | MIT | https://github.com/csstools/postcss-plugins/tree/main/packages/css-parser-algorithms#readme |
| `@csstools/css-tokenizer@3.0.4` | 3.0.4 | MIT | https://github.com/csstools/postcss-plugins/tree/main/packages/css-tokenizer#readme |
| `@emotion/hash@0.9.2` | 0.9.2 | MIT | https://github.com/emotion-js/emotion/tree/main#readme |
| `@esbuild/darwin-arm64@0.25.12` | 0.25.12 | MIT | https://github.com/evanw/esbuild#readme |
| `@floating-ui/core@1.8.0` | 1.8.0 | MIT | atomiks / https://floating-ui.com |
| `@floating-ui/devtools@0.2.3` | 0.2.3 | MIT | https://github.com/floating-ui/floating-ui#readme |
| `@floating-ui/dom@1.8.0` | 1.8.0 | MIT | atomiks / https://floating-ui.com |
| `@floating-ui/utils@0.2.12` | 0.2.12 | MIT | atomiks / https://floating-ui.com |
| `@fluentui/keyboard-keys@9.0.10` | 9.0.10 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/priority-overflow@9.4.4` | 9.4.4 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-accordion@9.12.6` | 9.12.6 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-alert@9.0.2-beta.1` | 9.0.2-beta.1 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-aria@9.17.17` | 9.17.17 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-avatar@9.11.11` | 9.11.11 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-badge@9.5.9` | 9.5.9 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-breadcrumb@9.4.9` | 9.4.9 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-button@9.11.4` | 9.11.4 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-card@9.7.5` | 9.7.5 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-carousel@9.9.17` | 9.9.17 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-checkbox@9.6.7` | 9.6.7 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-color-picker@9.3.4` | 9.3.4 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-combobox@9.17.10` | 9.17.10 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-components@9.75.3` | 9.75.3 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-context-selector@9.2.22` | 9.2.22 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-dialog@9.18.7` | 9.18.7 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-divider@9.7.7` | 9.7.7 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-drawer@9.13.6` | 9.13.6 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-field@9.5.7` | 9.5.7 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-icons@2.0.348` | 2.0.348 | MIT | https://github.com/microsoft/fluentui-system-icons#readme |
| `@fluentui/react-image@9.4.7` | 9.4.7 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-infobutton@9.0.1-beta.1` | 9.0.1-beta.1 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-infolabel@9.4.29` | 9.4.29 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-input@9.8.10` | 9.8.10 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-jsx-runtime@9.4.8` | 9.4.8 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-label@9.4.7` | 9.4.7 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-link@9.8.7` | 9.8.7 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-list@9.7.1` | 9.7.1 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-menu@9.25.10` | 9.25.10 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-message-bar@9.7.10` | 9.7.10 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-motion@9.16.6` | 9.16.6 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-motion-components-preview@0.15.11` | 0.15.11 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-nav@9.4.11` | 9.4.11 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-overflow@9.9.6` | 9.9.6 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-persona@9.7.13` | 9.7.13 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-popover@9.14.11` | 9.14.11 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-portal@9.8.18` | 9.8.18 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-positioning@9.23.5` | 9.23.5 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-progress@9.5.8` | 9.5.8 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-provider@9.22.24` | 9.22.24 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-radio@9.6.8` | 9.6.8 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-rating@9.4.9` | 9.4.9 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-search@9.4.10` | 9.4.10 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-select@9.5.9` | 9.5.9 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-shared-contexts@9.26.5` | 9.26.5 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-skeleton@9.7.8` | 9.7.8 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-slider@9.6.9` | 9.6.9 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-spinbutton@9.6.9` | 9.6.9 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-spinner@9.8.8` | 9.8.8 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-swatch-picker@9.6.4` | 9.6.4 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-switch@9.7.8` | 9.7.8 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-table@9.20.0` | 9.20.0 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-tabs@9.12.7` | 9.12.7 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-tabster@9.26.20` | 9.26.20 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-tag-picker@9.11.0` | 9.11.0 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-tags@9.9.10` | 9.9.10 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-teaching-popover@9.7.10` | 9.7.10 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-text@9.6.22` | 9.6.22 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-textarea@9.7.9` | 9.7.9 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-theme@9.2.3` | 9.2.3 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-toast@9.8.6` | 9.8.6 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-toolbar@9.8.8` | 9.8.8 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-tooltip@9.10.9` | 9.10.9 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-tree@9.17.2` | 9.17.2 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-utilities@9.27.1` | 9.27.1 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/react-virtualizer@9.0.0-alpha.116` | 9.0.0-alpha.116 | MIT | https://github.com/microsoft/fluentui#readme |
| `@fluentui/tokens@1.0.0-alpha.25` | 1.0.0-alpha.25 | MIT | https://github.com/microsoft/fluentui#readme |
| `@griffel/core@1.21.4` | 1.21.4 | MIT | https://github.com/microsoft/griffel#readme |
| `@griffel/react@1.7.8` | 1.7.8 | MIT | https://github.com/microsoft/griffel#readme |
| `@griffel/style-types@1.4.3` | 1.4.3 | MIT | https://github.com/microsoft/griffel#readme |
| `@jridgewell/gen-mapping@0.3.13` | 0.3.13 | MIT | Justin Ridgewell / https://github.com/jridgewell/sourcemaps/tree/main/packages/gen-mapping |
| `@jridgewell/remapping@2.3.5` | 2.3.5 | MIT | Justin Ridgewell / https://github.com/jridgewell/sourcemaps/tree/main/packages/remapping |
| `@jridgewell/resolve-uri@3.1.3` | 3.1.3 | MIT | Justin Ridgewell / https://github.com/jridgewell/resolve-uri#readme |
| `@jridgewell/sourcemap-codec@1.6.0` | 1.6.0 | MIT | Justin Ridgewell / https://github.com/jridgewell/sourcemaps/tree/main/packages/sourcemap-codec |
| `@jridgewell/trace-mapping@0.3.31` | 0.3.31 | MIT | Justin Ridgewell / https://github.com/jridgewell/sourcemaps/tree/main/packages/trace-mapping |
| `@rolldown/pluginutils@1.0.0-beta.27` | 1.0.0-beta.27 | MIT | https://github.com/rolldown/rolldown#readme |
| `@rollup/rollup-darwin-arm64@4.71.1` | 4.71.1 | MIT | Lukas Taegert-Atkinson / https://rollupjs.org/ |
| `@standard-schema/spec@1.1.0` | 1.1.0 | MIT | Colin McDonnell / https://standardschema.dev |
| `@tanstack/query-core@5.108.8` | 5.108.8 | MIT | tannerlinsley / https://tanstack.com/query |
| `@tanstack/react-query@5.108.8` | 5.108.8 | MIT | tannerlinsley / https://tanstack.com/query |
| `@testing-library/dom@10.4.2` | 10.4.2 | MIT | Kent C. Dodds / https://github.com/testing-library/dom-testing-library#readme |
| `@testing-library/jest-dom@6.9.1` | 6.9.1 | MIT | Ernesto Garcia / https://github.com/testing-library/jest-dom#readme |
| `@testing-library/react@16.3.3` | 16.3.3 | MIT | Kent C. Dodds / https://github.com/testing-library/react-testing-library#readme |
| `@testing-library/user-event@14.6.15` | 14.6.15 | MIT | Giorgio Polvara / https://github.com/testing-library/user-event#readme |
| `@types/aria-query@5.0.4` | 5.0.4 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/aria-query |
| `@types/babel__core@7.20.5` | 7.20.5 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/babel__core |
| `@types/babel__generator@7.27.1` | 7.27.1 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/babel__generator |
| `@types/babel__template@7.4.4` | 7.4.4 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/babel__template |
| `@types/babel__traverse@7.28.0` | 7.28.0 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/babel__traverse |
| `@types/chai@5.2.3` | 5.2.3 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/chai |
| `@types/d3-array@3.2.2` | 3.2.2 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/d3-array |
| `@types/d3-color@3.1.3` | 3.1.3 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/d3-color |
| `@types/d3-ease@3.0.2` | 3.0.2 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/d3-ease |
| `@types/d3-interpolate@3.0.4` | 3.0.4 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/d3-interpolate |
| `@types/d3-path@3.1.1` | 3.1.1 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/d3-path |
| `@types/d3-scale@4.0.9` | 4.0.9 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/d3-scale |
| `@types/d3-shape@3.2.0` | 3.2.0 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/d3-shape |
| `@types/d3-time@3.0.4` | 3.0.4 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/d3-time |
| `@types/d3-timer@3.0.2` | 3.0.2 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/d3-timer |
| `@types/deep-eql@4.0.2` | 4.0.2 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/deep-eql |
| `@types/estree@1.0.11` | 1.0.11 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/estree |
| `@types/node@22.20.8` | 22.20.8 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/node |
| `@types/prop-types@15.7.15` | 15.7.15 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/prop-types |
| `@types/react@18.3.33` | 18.3.33 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/react |
| `@types/react-dom@18.3.7` | 18.3.7 | MIT | https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/react-dom |
| `@vitejs/plugin-react@4.7.0` | 4.7.0 | MIT | Evan You / https://github.com/vitejs/vite-plugin-react/tree/main/packages/plugin-react#readme |
| `@vitest/expect@4.1.12` | 4.1.12 | MIT | https://vitest.dev/api/expect |
| `@vitest/mocker@4.1.12` | 4.1.12 | MIT | https://github.com/vitest-dev/vitest/tree/main/packages/mocker |
| `@vitest/pretty-format@4.1.12` | 4.1.12 | MIT | https://github.com/vitest-dev/vitest/tree/main/packages/pretty-format |
| `@vitest/runner@4.1.12` | 4.1.12 | MIT | https://vitest.dev/api/advanced/runner |
| `@vitest/snapshot@4.1.12` | 4.1.12 | MIT | https://vitest.dev/guide/snapshot |
| `@vitest/spy@4.1.12` | 4.1.12 | MIT | https://vitest.dev/api/mock |
| `@vitest/utils@4.1.12` | 4.1.12 | MIT | https://github.com/vitest-dev/vitest/tree/main/packages/utils |
| `agent-base@7.1.4` | 7.1.4 | MIT | Nathan Rajlich / https://github.com/TooTallNate/proxy-agents#readme |
| `ansi-regex@5.0.1` | 5.0.1 | MIT | Sindre Sorhus / https://github.com/chalk/ansi-regex#readme |
| `ansi-styles@5.2.0` | 5.2.0 | MIT | Sindre Sorhus / https://github.com/chalk/ansi-styles#readme |
| `assertion-error@2.0.1` | 2.0.1 | MIT | Jake Luer / https://github.com/chaijs/assertion-error#readme |
| `browserslist@4.29.6` | 4.29.6 | MIT | Andrey Sitnik / https://github.com/browserslist/browserslist#readme |
| `chai@6.3.0` | 6.3.0 | MIT | Jake Luer / http://chaijs.com |
| `clsx@2.1.1` | 2.1.1 | MIT | Luke Edwards / https://github.com/lukeed/clsx#readme |
| `convert-source-map@2.0.0` | 2.0.0 | MIT | Thorsten Lorenz / https://github.com/thlorenz/convert-source-map |
| `cookie@1.1.1` | 1.1.1 | MIT | Roman Shtylman / https://github.com/jshttp/cookie#readme |
| `css.escape@1.5.1` | 1.5.1 | MIT | Mathias Bynens / https://mths.be/cssescape |
| `cssstyle@4.6.0` | 4.6.0 | MIT | https://github.com/jsdom/cssstyle |
| `csstype@3.2.4` | 3.2.4 | MIT | Fredrik Nicol / https://github.com/frenic/csstype#readme |
| `data-urls@5.0.0` | 5.0.0 | MIT | Domenic Denicola / https://github.com/jsdom/data-urls#readme |
| `debug@4.4.3` | 4.4.3 | MIT | Josh Junon / https://github.com/debug-js/debug#readme |
| `decimal.js@10.6.0` | 10.6.0 | MIT | Michael Mclaughlin / https://github.com/MikeMcl/decimal.js#readme |
| `decimal.js-light@2.5.1` | 2.5.1 | MIT | Michael Mclaughlin / https://github.com/MikeMcl/decimal.js-light#readme |
| `dequal@2.0.3` | 2.0.3 | MIT | Luke Edwards / https://github.com/lukeed/dequal#readme |
| `dom-accessibility-api@0.5.16, dom-accessibility-api@0.6.3` | 0.5.16, 0.6.3 | MIT | https://github.com/eps1lon/dom-accessibility-api#readme |
| `dom-helpers@5.2.1` | 5.2.1 | MIT | Jason Quense / https://github.com/react-bootstrap/dom-helpers#readme |
| `embla-carousel@8.6.0` | 8.6.0 | MIT | David Jerleke / https://www.embla-carousel.com |
| `embla-carousel-autoplay@8.6.0` | 8.6.0 | MIT | David Jerleke / https://www.embla-carousel.com |
| `embla-carousel-fade@8.6.0` | 8.6.0 | MIT | David Jerleke / https://www.embla-carousel.com |
| `es-module-lexer@2.3.2` | 2.3.2 | MIT | Guy Bedford / https://github.com/guybedford/es-module-lexer#readme |
| `esbuild@0.25.12` | 0.25.12 | MIT | https://github.com/evanw/esbuild#readme |
| `escalade@3.2.0` | 3.2.0 | MIT | Luke Edwards / https://github.com/lukeed/escalade#readme |
| `estree-walker@3.0.3` | 3.0.3 | MIT | Rich Harris / https://github.com/Rich-Harris/estree-walker#readme |
| `eventemitter3@4.0.7` | 4.0.7 | MIT | Arnout Kazemier / https://github.com/primus/eventemitter3#readme |
| `fast-equals@5.4.8` | 5.4.8 | MIT | Tony Quetano / https://github.com/planttheidea/fast-equals#readme |
| `fdir@6.5.0` | 6.5.0 | MIT | thecodrr / https://github.com/thecodrr/fdir#readme |
| `fsevents@2.3.3` | 2.3.3 | MIT | https://github.com/fsevents/fsevents |
| `gensync@1.0.0-beta.2` | 1.0.0-beta.2 | MIT | Logan Smyth / https://github.com/loganfsmyth/gensync |
| `html-encoding-sniffer@4.0.0` | 4.0.0 | MIT | Domenic Denicola / https://github.com/jsdom/html-encoding-sniffer#readme |
| `http-proxy-agent@7.0.2` | 7.0.2 | MIT | Nathan Rajlich / https://github.com/TooTallNate/proxy-agents#readme |
| `https-proxy-agent@7.0.6` | 7.0.6 | MIT | Nathan Rajlich / https://github.com/TooTallNate/proxy-agents#readme |
| `iconv-lite@0.6.3` | 0.6.3 | MIT | Alexander Shtuchkin / https://github.com/ashtuchkin/iconv-lite |
| `indent-string@4.0.0` | 4.0.0 | MIT | Sindre Sorhus / https://github.com/sindresorhus/indent-string#readme |
| `is-potential-custom-element-name@1.0.1` | 1.0.1 | MIT | Mathias Bynens / https://github.com/mathiasbynens/is-potential-custom-element-name |
| `js-tokens@4.0.0` | 4.0.0 | MIT | Simon Lydell / https://github.com/lydell/js-tokens#readme |
| `jsdom@26.1.0` | 26.1.0 | MIT | https://github.com/jsdom/jsdom#readme |
| `jsesc@3.1.0` | 3.1.0 | MIT | Mathias Bynens / https://mths.be/jsesc |
| `json5@2.2.3` | 2.2.3 | MIT | Aseem Kishore / http://json5.org/ |
| `keyborg@3.498.0` | 3.498.0 | MIT | Marat Abdullin / https://github.com/microsoft/keyborg#readme |
| `lodash@4.18.1` | 4.18.1 | MIT | John-David Dalton / https://lodash.com/ |
| `loose-envify@1.4.0` | 1.4.0 | MIT | Andres Suarez / https://github.com/zertosh/loose-envify |
| `lz-string@1.5.0` | 1.5.0 | MIT | pieroxy / http://pieroxy.net/blog/pages/lz-string/index.html |
| `magic-string@0.30.21` | 0.30.21 | MIT | Rich Harris / https://github.com/Rich-Harris/magic-string#readme |
| `min-indent@1.0.1` | 1.0.1 | MIT | James Kyle / https://github.com/thejameskyle/min-indent#readme |
| `ms@2.1.3` | 2.1.3 | MIT | https://github.com/vercel/ms#readme |
| `nanoid@3.3.20` | 3.3.20 | MIT | Andrey Sitnik / https://github.com/ai/nanoid#readme |
| `node-releases@2.0.69` | 2.0.69 | MIT | Sergey Rubanov / https://github.com/chicoxyzzy/node-releases#readme |
| `nwsapi@2.2.28` | 2.2.28 | MIT | Diego Perini / https://javascript.nwbox.com/nwsapi/ |
| `object-assign@4.1.1` | 4.1.1 | MIT | Sindre Sorhus / https://github.com/sindresorhus/object-assign#readme |
| `obug@2.2.1` | 2.2.1 | MIT | Kevin Deng / https://github.com/sxzz/obug#readme |
| `parse5@7.3.0` | 7.3.0 | MIT | Ivan Nikulin / https://parse5.js.org |
| `pathe@2.0.3` | 2.0.3 | MIT | https://github.com/unjs/pathe#readme |
| `picomatch@4.0.7` | 4.0.7 | MIT | Jon Schlinkert / https://github.com/micromatch/picomatch |
| `postcss@8.5.35` | 8.5.35 | MIT | Andrey Sitnik / https://postcss.org/ |
| `pretty-format@27.5.1` | 27.5.1 | MIT | James Kyle / https://github.com/facebook/jest#readme |
| `prop-types@15.8.1` | 15.8.1 | MIT | https://facebook.github.io/react/ |
| `punycode@2.3.1` | 2.3.1 | MIT | Mathias Bynens / https://mths.be/punycode |
| `react@18.3.1` | 18.3.1 | MIT | https://reactjs.org/ |
| `react-dom@18.3.1` | 18.3.1 | MIT | https://reactjs.org/ |
| `react-is@16.13.1, react-is@17.0.2, react-is@18.3.1` | 16.13.1, 17.0.2, 18.3.1 | MIT | https://reactjs.org/ |
| `react-refresh@0.17.0` | 0.17.0 | MIT | https://react.dev/ |
| `react-router@7.18.8` | 7.18.8 | MIT | Remix Software / https://github.com/remix-run/react-router#readme |
| `react-router-dom@7.18.8` | 7.18.8 | MIT | Remix Software / https://github.com/remix-run/react-router#readme |
| `react-smooth@4.0.4` | 4.0.4 | MIT | JasonHzq / https://github.com/recharts/react-smooth#readme |
| `recharts@2.15.4` | 2.15.4 | MIT | recharts group / https://github.com/recharts/recharts |
| `recharts-scale@0.4.5` | 0.4.5 | MIT | recharts group / https://github.com/recharts/recharts-scale |
| `redent@3.0.0` | 3.0.0 | MIT | Sindre Sorhus / https://github.com/sindresorhus/redent#readme |
| `rollup@4.71.1` | 4.71.1 | MIT | Rich Harris / https://rollupjs.org/ |
| `rrweb-cssom@0.8.0` | 0.8.0 | MIT | Nikita Vasilyev / https://github.com/rrweb-io/CSSOM#readme |
| `rtl-css-js@1.16.1` | 1.16.1 | MIT | Kent C. Dodds / https://github.com/kentcdodds/rtl-css-js#readme |
| `safer-buffer@2.1.2` | 2.1.2 | MIT | Nikita Skovoroda / https://github.com/ChALkeR/safer-buffer#readme |
| `scheduler@0.23.2` | 0.23.2 | MIT | https://reactjs.org/ |
| `set-cookie-parser@2.7.3` | 2.7.3 | MIT | Nathan Friedly / https://github.com/nfriedly/set-cookie-parser |
| `stackback@0.0.2` | 0.0.2 | MIT | Roman Shtylman / https://github.com/shtylman/node-stackback#readme |
| `std-env@4.3.0` | 4.3.0 | MIT | https://github.com/unjs/std-env#readme |
| `strip-indent@3.0.0` | 3.0.0 | MIT | Sindre Sorhus / https://github.com/sindresorhus/strip-indent#readme |
| `stylis@4.4.0` | 4.4.0 | MIT | Sultan Tarimo / https://github.com/thysultan/stylis.js |
| `symbol-tree@3.2.4` | 3.2.4 | MIT | Joris van der Wel / https://github.com/jsdom/js-symbol-tree#symbol-tree |
| `tabster@8.9.0` | 8.9.0 | MIT | Marat Abdullin / https://github.com/microsoft/tabster#readme |
| `tiny-invariant@1.3.3` | 1.3.3 | MIT | Alex Reardon / https://github.com/alexreardon/tiny-invariant#readme |
| `tinybench@2.9.0` | 2.9.0 | MIT | https://github.com/tinylibs/tinybench#readme |
| `tinyexec@1.5.1` | 1.5.1 | MIT | James Garbutt / https://github.com/tinylibs/tinyexec#readme |
| `tinyglobby@0.2.17` | 0.2.17 | MIT | Superchupu / https://superchupu.dev/tinyglobby |
| `tinyrainbow@3.2.1` | 3.2.1 | MIT | https://github.com/tinylibs/tinyrainbow#readme |
| `tldts@6.1.86` | 6.1.86 | MIT | Rémi Berson / https://github.com/remusao/tldts#readme |
| `tldts-core@6.1.86` | 6.1.86 | MIT | Rémi Berson / https://github.com/remusao/tldts#readme |
| `tr46@5.1.1` | 5.1.1 | MIT | Sebastian Mayr / https://github.com/jsdom/tr46#readme |
| `undici-types@6.21.0` | 6.21.0 | MIT | https://undici.nodejs.org |
| `update-browserslist-db@1.4.0` | 1.4.0 | MIT | Andrey Sitnik / https://github.com/browserslist/update-db#readme |
| `use-sync-external-store@1.7.0` | 1.7.0 | MIT | https://github.com/react/react#readme |
| `vite@6.4.6` | 6.4.6 | MIT | Evan You / https://vite.dev |
| `vitest@4.1.12` | 4.1.12 | MIT | Anthony Fu / https://vitest.dev |
| `w3c-xmlserializer@5.0.0` | 5.0.0 | MIT | https://github.com/jsdom/w3c-xmlserializer#readme |
| `whatwg-encoding@3.1.1` | 3.1.1 | MIT | Domenic Denicola / https://github.com/jsdom/whatwg-encoding#readme |
| `whatwg-mimetype@4.0.0` | 4.0.0 | MIT | Domenic Denicola / https://github.com/jsdom/whatwg-mimetype#readme |
| `whatwg-url@14.2.0` | 14.2.0 | MIT | Sebastian Mayr / https://github.com/jsdom/whatwg-url#readme |
| `why-is-node-running@2.3.0` | 2.3.0 | MIT | Mathias Buus / https://github.com/mafintosh/why-is-node-running |
| `ws@8.23.3` | 8.23.3 | MIT | Einar Otto Stangvik / https://github.com/websockets/ws |
| `xmlchars@2.2.0` | 2.2.0 | MIT | Louis-Dominique Dubeau / https://github.com/lddubeau/xmlchars#readme |
| `zustand@5.1.0` | 5.1.0 | MIT | Paul Henschel / https://github.com/pmndrs/zustand |

### MIT AND ISC (1 entries / 1 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `victory-vendor@36.9.2` | 36.9.2 | MIT AND ISC | Formidable / https://commerce.nearform.com/open-source/victory |

### MIT-0 (1 entries / 1 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `@csstools/color-helpers@5.1.0` | 5.1.0 | MIT-0 | https://github.com/csstools/postcss-plugins/tree/main/packages/color-helpers#readme |

### MPL-2.0 (1 entries / 1 name-version pairs)

| Package | Version(s) | Licence | Author / homepage |
|---|---|---|---|
| `axe-core@4.14.1` | 4.14.1 | MPL-2.0 | https://www.deque.com/axe/ |

## Python installed distributions

Grouped by the `license_expression` reported by package metadata. These metadata strings are not normalized licence expressions and may omit bundled third-party notices.

### Apache-2.0 (2 distributions)

| Distribution | Version | Reported licence |
|---|---|---|
| `coverage` | 7.18.0 | Apache-2.0 |
| `pyarrow` | 23.0.1 | Apache-2.0 |

### Apache-2.0 OR BSD-2-Clause (1 distributions)

| Distribution | Version | Reported licence |
|---|---|---|
| `packaging` | 26.4 | Apache-2.0 OR BSD-2-Clause |

### BSD-2-Clause (1 distributions)

| Distribution | Version | Reported licence |
|---|---|---|
| `Pygments` | 2.21.0 | BSD-2-Clause |

### ISC License (1 distributions)

| Distribution | Version | Reported licence |
|---|---|---|
| `shellingham` | 1.5.4 | ISC License |

### MIT (15 distributions)

| Distribution | Version | Reported licence |
|---|---|---|
| `annotated-doc` | 0.0.7 | MIT |
| `annotated-types` | 0.8.0 | MIT |
| `build` | 1.6.1 | MIT |
| `copilot-rag-benchmark` | 0.1.0 | MIT |
| `iniconfig` | 2.3.1 | MIT |
| `pluggy` | 1.7.0 | MIT |
| `pydantic` | 2.14.4 | MIT |
| `pydantic_core` | 2.50.5 | MIT |
| `pyproject_hooks` | 1.3.3 | MIT |
| `pytest` | 9.2.0 | MIT |
| `pytest-cov` | 7.1.0 | MIT |
| `rich` | 15.0.0 | MIT |
| `ruff` | 0.17.8 | MIT |
| `typer` | 0.29.5 | MIT |
| `typing-inspection` | 0.4.5 | MIT |

### MIT License (2 distributions)

| Distribution | Version | Reported licence |
|---|---|---|
| `markdown-it-py` | 4.4.0 | MIT License |
| `mdurl` | 0.1.2 | MIT License |

### PSF-2.0 (1 distributions)

| Distribution | Version | Reported licence |
|---|---|---|
| `typing_extensions` | 4.16.0 | PSF-2.0 |

## Required follow-up before distribution

Resolve the explicitly listed missing Node licence-text entries with upstream source ownership, review dual-licensed expressions against the chosen use, cover any optional Python extras in release packaging, and produce signed release provenance verified on clean machines. This index and companion bundle do not claim those steps are complete or sufficient.
