/** Every item is a page: a folder opens its own overview page, and its pages sit under it. */
/** @type {import('@docusaurus/plugin-content-docs').SidebarsConfig} */
const sidebars = {
  docs: [
    'usage/getting-started',
    'usage/install',
    'usage/how-it-works',
    'usage/supported-agents',
    {
      type: 'category',
      label: 'Agent sessions',
      collapsed: false,
      link: {type: 'doc', id: 'agent-sessions'},
      items: [
        'usage/the-screen',
        'usage/questions',
        'usage/saved-messages',
        'usage/files-and-diff',
      ],
    },
    {
      type: 'category',
      label: 'Flipper tools for agents',
      collapsed: false,
      link: {type: 'doc', id: 'flipper-tools'},
      items: ['usage/mcp', 'usage/ask-a-question', 'usage/agent-status', 'usage/drive-flipper-apps', 'usage/sense'],
    },
    {
      type: 'category',
      label: 'Launch, infrared and NFC',
      collapsed: false,
      link: {type: 'doc', id: 'launch-infrared-nfc'},
      items: ['usage/launch-and-schedule', 'usage/infrared', 'usage/nfc'],
    },
    {
      type: 'category',
      label: 'Settings',
      collapsed: false,
      link: {type: 'doc', id: 'usage/settings'},
      items: [
        'usage/settings/profiles',
        'usage/settings/silence',
        'usage/settings/alerts',
        'usage/settings/question-reminder',
        'usage/settings/general',
        'usage/settings/terminal',
        'usage/settings/computer',
        'usage/settings/disconnect',
      ],
    },
    'usage/troubleshooting',
    'usage/faq',
    {
      type: 'category',
      label: 'For developers',
      collapsed: true,
      link: {
        type: 'generated-index',
        title: 'For developers',
        description: 'How the bridge is built, and the reference for its commands, tools and messages.',
        slug: '/developers',
      },
      items: [
        {
          type: 'category',
          label: 'Architecture',
          collapsed: false,
          link: {
            type: 'generated-index',
            title: 'Architecture',
            description: 'How the parts of the bridge work: the agent hooks, the MCP server, the daemon and the Flipper app.',
            slug: '/developers/architecture',
          },
          items: [
            'architecture/overview',
            'usage/how-a-turn-runs',
            'architecture/agent-hooks',
            'architecture/mcp',
            'architecture/host',
            'architecture/device',
            'architecture/sessions',
            'architecture/security',
          ],
        },
        {
          type: 'category',
          label: 'Reference',
          collapsed: false,
          link: {
            type: 'generated-index',
            title: 'Reference',
            description: 'Every command, daemon setting, MCP tool, socket request, wire message and alert.',
            slug: '/developers/reference',
          },
          items: [
            'usage/cli',
            'usage/daemon',
            'reference/mcp-tools',
            'reference/daemon-socket',
            'reference/wire-messages',
            'reference/alerts',
            'reference/device-log',
          ],
        },
      ],
    },
    'contributing',
  ],
};

export default sidebars;
