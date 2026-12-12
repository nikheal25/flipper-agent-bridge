/** @type {import('@docusaurus/plugin-content-docs').SidebarsConfig} */
const sidebars = {
  docs: [
    'intro',
    'usage/getting-started',
    'usage/the-screen',
    'usage/how-it-works',
    'usage/settings',
    {
      type: 'category',
      label: 'Extras',
      collapsed: false,
      items: ['usage/launch-and-schedule', 'usage/infrared', 'usage/nfc', 'usage/mcp'],
    },
    'usage/troubleshooting',
    'contributing',
    {
      type: 'category',
      label: 'For developers',
      collapsed: true,
      items: [
        'architecture/overview',
        'usage/how-a-turn-runs',
        'architecture/agent-hooks',
        'usage/daemon',
        'usage/cli',
        'architecture/mcp',
        'architecture/host',
        'architecture/device',
        'architecture/sessions',
        'architecture/security',
        'reference/mcp-tools',
        'reference/daemon-socket',
        'reference/wire-messages',
        'reference/alerts',
        'reference/device-log',
      ],
    },
  ],
};

export default sidebars;
