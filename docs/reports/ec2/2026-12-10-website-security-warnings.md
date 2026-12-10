# The 38 website security warnings — 2026-12-10

## Bottom line

- **31 of 38 are in tools used to build and test the website.** They are not part of what visitors load.
- **7 are in one library that visitors do load** (React Router, which moves between pages). No critical ones.
- **21 can be fixed with small updates.** The other 17 need major version upgrades.
- Recommendation: do the 21 small updates now; plan the major upgrades separately.

| Severity | Total | Small update | Major upgrade |
|---|---|---|---|
| Critical | 3 | 1 | 2 |
| High | 11 | 9 | 2 |
| Medium | 21 | 9 | 12 |
| Low | 3 | 2 | 1 |
| **Total** | **38** | **21** | **17** |

## 1. What visitors load (7)

| Problem | Severity | Fix | Does it affect us? |
|---|---|---|---|
| Open redirect with `//` paths (`@remix-run/router`) | Medium | Small | Could send a person to another site from a crafted link |
| Open redirect with `//` paths (`react-router`) | Medium | Small | Same issue |
| Open redirect leading to script injection (`react-router-dom`) | Medium | Small | Same family |
| Slow path matching (`react-router`) | High | Major (v7) | Would only slow the visitor's own browser tab |
| Open redirect with backslash (`react-router`) | Medium | Major (v7) | A search of the code found no page that redirects to an address taken from the link |
| Open redirect with tab character (`react-router`) | Medium | Major (v7) | Same |
| Server-rendering injection (`react-router`) | Medium | Major (v7) | No: the website does not use server rendering |

## 2. Build and test tools (31)

These matter only on a machine that builds or tests the website. No development server was listening on this server when checked.

| Tool | Installed | Warnings | Worst | Fix |
|---|---|---|---|---|
| tinypool (used by the test runner) | 1.1.1 | 2 | Critical | Major: needs Vitest 4 |
| vitest (test runner) | 3.2.4 | 2 | Critical | Critical one: small (3.2.6). Medium one: major (4.x) |
| @vitest/mocker | 3.2.4 | 2 | Medium | Major (4.x) |
| vite (builds the site) | 5.4.21 | 8 | High | Major (6.4.4). Mostly Windows or development-server issues |
| postcss | 8.5.6 | 4 | High | Small |
| rollup | 4.54.0 | 1 | High | Small |
| ws | 8.20.0 | 1 | High | Small |
| form-data | 4.0.5 | 1 | High | Small |
| nanoid | 3.3.11 | 1 | High | Small |
| browserslist | 4.28.1 | 1 | High | Small |
| source-map-js | 1.2.1 | 1 | High | Small |
| playwright (browser tests) | 1.49.1 | 1 | High | Small (1.55.1) |
| picomatch | 2.3.1 / 4.0.3 | 2 | Medium | Small |
| postcss-selector-parser | 6.1.2 | 2 | Medium | Small |
| baseline-browser-mapping | 2.9.11 | 1 | Medium | Small |
| @babel/core | 7.28.5 | 1 | Low | Small |

## 3. Recommended plan

1. **Now (21 warnings, low risk):** small updates, rebuild, run the website tests, put on Demo.
2. **Later (13 warnings):** Vite 6 and Vitest 4. Affects only building and testing.
3. **Later (4 warnings):** React Router 7. Touches page navigation, so every screen needs a click-through.

Source: GitHub Dependabot open alerts and the lock files, 2026-12-10. Nothing was upgraded for this report.
