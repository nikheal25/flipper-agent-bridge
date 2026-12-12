/** @type {import('@docusaurus/plugin-content-docs').SidebarsConfig} */
const sidebars = {
  docs: [
    'intro',
    {
      type: 'category',
      label: 'Use it',
      collapsed: false,
      items: [
        'usage/getting-started',
        'usage/the-screen',
        'usage/questions-and-queue',
        'usage/files-and-diff',
        'usage/settings',
      ],
    },
    {
      type: 'category',
      label: 'Connect an agent',
      collapsed: false,
      items: [
        'usage/claude-code',
        'usage/cursor',
        'usage/pi',
        'usage/mcp',
        'usage/how-a-turn-runs',
      ],
    },
    {
      type: 'category',
      label: 'Launch, infrared, NFC',
      collapsed: false,
      items: ['usage/launch-and-schedule', 'usage/infrared', 'usage/nfc'],
    },
    {
      type: 'category',
      label: 'Run and fix',
      collapsed: false,
      items: ['usage/daemon', 'usage/cli', 'usage/troubleshooting'],
    },
    {
      type: 'category',
      label: 'Reference',
      collapsed: true,
      items: [
        'reference/mcp-tools',
        'reference/daemon-socket',
        'reference/wire-messages',
        'reference/alerts',
        'reference/device-log',
      ],
    },
    {
      type: 'category',
      label: 'Architecture',
      collapsed: true,
      items: [
        'architecture/overview',
        'architecture/mcp',
        'architecture/host',
        'architecture/device',
        'architecture/sessions',
        'architecture/security',
      ],
    },
    'faq',
  ],
};

export default sidebars;
