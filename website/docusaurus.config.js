// @ts-check
import {readFileSync} from 'node:fs';
import {themes as prismThemes} from 'prism-react-renderer';

// The version has one home: pyproject.toml.
const version = readFileSync(new URL('../pyproject.toml', import.meta.url), 'utf8').match(/^version = "([^"]+)"/m)[1];

// The defaults are the published site. A fork sets these four variables to build its own copy;
// .github/workflows/docs.yml sets them from the repository that runs it.
const org = process.env.DOCUSAURUS_ORG || 'nikheal25';
const project = process.env.DOCUSAURUS_PROJECT || 'flipper-agent-bridge';
const siteUrl = process.env.DOCUSAURUS_URL || `https://${org}.github.io`;
const baseUrl = process.env.DOCUSAURUS_BASE_URL || `/${project}/`;
const repoUrl = `https://github.com/${org}/${project}`;

const description =
  'Flipper Agent Bridge shows your AI coding agent sessions (Claude Code, Cursor, pi, any other AI agent) ' +
  'on a Flipper Zero over Bluetooth LE. Answer their questions with the Flipper buttons.';

/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'Flipper Agent Bridge',
  tagline: 'See your coding agents on a Flipper Zero, and answer with its buttons.',
  favicon: 'img/favicon.png',
  url: siteUrl,
  baseUrl,
  trailingSlash: false,
  organizationName: org,
  projectName: project,
  onBrokenLinks: 'throw',
  onBrokenAnchors: 'throw',
  onDuplicateRoutes: 'throw',
  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },
  markdown: {
    mermaid: true,
    hooks: {
      onBrokenMarkdownLinks: 'throw',
      onBrokenMarkdownImages: 'throw',
    },
  },
  themes: [
    '@docusaurus/theme-mermaid',
    [
      // Search that runs in the browser: the index is built with the site, nothing is sent anywhere.
      '@easyops-cn/docusaurus-search-local',
      /** @type {import('@easyops-cn/docusaurus-search-local').PluginOptions} */
      ({
        hashed: true,
        indexBlog: false,
        indexPages: false,
        docsRouteBasePath: '/docs',
        highlightSearchTermsOnTargetPage: false,
        searchBarShortcutHint: true,
      }),
    ],
  ],
  presets: [
    [
      'classic',
      /** @type {import('@docusaurus/preset-classic').Options} */
      ({
        docs: {
          sidebarPath: './sidebars.js',
          editUrl: `${repoUrl}/tree/main/website/`,
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      }),
    ],
  ],
  themeConfig:
    /** @type {import('@docusaurus/preset-classic').ThemeConfig} */
    ({
      mermaid: {
        theme: {light: 'neutral', dark: 'dark'},
        options: {fontFamily: 'inherit', fontSize: 15},
      },
      image: 'img/home-list.png',
      metadata: [
        {name: 'description', content: description},
        {name: 'keywords', content: 'Flipper Zero, Claude Code, Cursor, MCP, coding agent, Bluetooth LE'},
      ],
      colorMode: {
        defaultMode: 'light',
        respectPrefersColorScheme: false,
      },
      navbar: {
        title: 'Flipper Agent Bridge',
        items: [
          {type: 'docSidebar', sidebarId: 'docs', position: 'left', label: 'Docs'},
          {to: '/docs/usage/install', label: 'Install', position: 'left'},
          {to: '/docs/usage/troubleshooting', label: 'Troubleshooting', position: 'left'},
          {to: '/docs/contributing', label: 'Contributing', position: 'left'},
          {href: repoUrl, label: 'GitHub', position: 'right'},
        ],
      },
      footer: {
        style: 'dark',
        links: [
          {
            title: 'Get started',
            items: [
              {label: 'Quickstart', to: '/docs/quickstart'},
              {label: 'Install', to: '/docs/usage/install'},
              {label: 'How it works', to: '/docs/usage/how-it-works'},
              {label: 'Supported agents', to: '/docs/usage/supported-agents'},
            ],
          },
          {
            title: 'Features',
            items: [
              {label: 'Agent sessions', to: '/docs/agent-sessions'},
              {label: 'Flipper tools for agents', to: '/docs/flipper-tools'},
              {label: 'Launch, infrared and NFC', to: '/docs/launch-infrared-nfc'},
              {label: 'Settings', to: '/docs/usage/settings'},
            ],
          },
          {
            title: 'Help',
            items: [
              {label: 'Troubleshooting', to: '/docs/usage/troubleshooting'},
              {label: 'FAQ', to: '/docs/usage/faq'},
              {label: 'Report a bug', to: '/docs/contributing#report-a-bug'},
              {label: 'Security model', to: '/docs/architecture/security'},
              {label: 'For developers', to: '/docs/developers'},
            ],
          },
          {
            title: 'Project',
            items: [
              {label: 'GitHub', href: repoUrl},
              {label: 'Issues', href: `${repoUrl}/issues`},
              {label: 'Contributing', to: '/docs/contributing'},
              {label: 'Changelog', href: `${repoUrl}/blob/main/CHANGELOG.md`},
              {label: 'MIT license', href: `${repoUrl}/blob/main/LICENSE`},
              {label: 'Docs for AI agents (llms.txt)', href: 'pathname:///llms.txt'},
            ],
          },
        ],
        copyright: `Version ${version} · macOS tested · official Flipper firmware 1.5.x · MIT license`,
      },
      prism: {
        theme: prismThemes.github,
        darkTheme: prismThemes.dracula,
        additionalLanguages: ['bash', 'json', 'toml'],
      },
    }),
};

export default config;
