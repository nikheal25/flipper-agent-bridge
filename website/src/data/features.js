// Every feature, in one place. The home page and the section pages draw their cards from this list.
// A card's `title` is the heading of the page or section that `to` opens, word for word.
// `img` is a real capture from the Flipper (static/img). A feature that has no screen of its own has an `icon`.

export const groups = [
  {
    id: 'agents',
    title: 'Agent sessions',
    lead: 'See your Claude Code, Cursor and pi sessions on the Flipper. Use the Flipper\'s buttons to answer Claude Code permission prompts.',
    to: '/docs/agent-sessions',
    items: [
      {
        title: 'Home screen',
        text: 'Each agent session has one row. The row shows the state, the project and the current tool.',
        img: 'home-list.png',
        alt: 'Home screen on the Flipper: Agents 6, one Claude row and three Cursor rows',
        to: '/docs/usage/the-screen#home-screen',
      },
      {
        title: 'Permission prompts',
        text: 'A Claude Code permission prompt appears on the Flipper and in the terminal. The first answer wins.',
        img: 'permission.png',
        alt: 'Permission prompt on the Flipper: Allow Bash? with the command, and Allow or Deny',
        to: '/docs/usage/questions#permission-prompts',
      },
      {
        title: 'Agent tool calls',
        text: 'The Feed tab shows the tool calls while the agent works, and then the final answer.',
        img: 'tab-now.png',
        alt: 'Feed tab: the tool Bash, 23k output tokens and the last tool calls',
        to: '/docs/usage/the-screen#agent-tool-calls',
      },
      {
        title: 'Context and plan usage',
        text: 'The Stats tab shows how full the context window is, the cost, and how much of your Claude plan limits you used.',
        img: 'tab-stats.png',
        alt: 'Stats tab: Context 30%, Plan 5h 47%, Plan week 13% and the reset times',
        to: '/docs/usage/the-screen#context-and-plan-usage',
      },
      {
        title: 'Subagents',
        text: 'The Subs tab lists the subagents that the agent started, and shows how many still run.',
        img: 'tab-subs.png',
        alt: 'Subs tab: Subs(3), 3 running, three general-purpose subagents, and the heading Finished',
        to: '/docs/usage/the-screen#subagents',
      },
      {
        title: 'Send a saved message',
        text: 'Send a saved message, such as "Run the tests", to the agent from the Queue tab.',
        img: 'tab-queue.png',
        alt: 'Queue tab: Continue, Review your changes, Run the tests and more',
        to: '/docs/usage/saved-messages',
      },
      {
        title: 'Project files',
        text: 'The Files tab shows the folder of the session. You can open the folders in it and read the start of each file.',
        img: 'tab-files.png',
        alt: 'Files tab: the folders bridge, docs, fap, tests and website',
        to: '/docs/usage/files-and-diff#project-files',
      },
      {
        title: 'Git changes',
        text: 'The Diff tab lists the files that git reports as changed, and shows the diff of each file.',
        img: 'diff-file.png',
        alt: 'Diff tab: two added lines inverted, and removed lines that start with a minus',
        to: '/docs/usage/files-and-diff#git-changes',
      },
      {
        title: 'Session details',
        text: 'The Info tab shows the agent, the model and the folder of the session.',
        img: 'tab-info.png',
        alt: 'Info tab on the Flipper with the Keep switch and the details of the session',
        to: '/docs/usage/the-screen#session-details',
      },
      {
        title: 'Settings',
        text: 'Set the light, buzz and sound for each event. You can also turn off the connection.',
        img: 'settings-alerts.png',
        alt: 'Alerts on the Flipper: Question, Done, Failed and Needs you, each set to all',
        to: '/docs/usage/settings',
      },
    ],
  },
  {
    id: 'tools',
    title: 'Flipper tools for agents',
    lead: 'Your agent can ask you a question on the Flipper, open the Flipper\'s apps, and read and write files on the SD card.',
    to: '/docs/flipper-tools',
    items: [
      {
        title: 'Let an agent ask you a question',
        text: 'The agent shows a question with up to four options on the Flipper. The agent receives the option that you select.',
        img: 'question.png',
        alt: 'A question on the Flipper: Commit the screen.., with Commit and push, Commit only and Not yet',
        to: '/docs/usage/ask-a-question',
      },
      {
        title: 'Let an agent show its status',
        text: 'Codex and other AI agents can show their own row. The Flipper buzzes when the agent finishes.',
        icon: 'bell',
        to: '/docs/usage/agent-status',
      },
      {
        title: 'Let an agent control Flipper apps',
        text: 'The agent opens an app such as Sub-GHz or Infrared, presses buttons and reads the screen.',
        img: 'app-subghz.png',
        alt: 'The Sub-GHz app, opened by an agent: Read, Read RAW, Saved, Add Manually',
        to: '/docs/usage/drive-flipper-apps',
      },
      {
        title: 'SD card files',
        text: 'The agent lists, reads and writes files on the SD card, such as saved remotes.',
        icon: 'sd',
        to: '/docs/usage/drive-flipper-apps#sd-card-files',
      },
      {
        title: 'Scan for radio signals',
        text: 'Claude Code listens with the Flipper for one to two minutes and reports the frequencies that had a signal.',
        img: 'app-subghz-read.png',
        alt: 'The Sub-GHz app in Read: Scanning, 433.92 AM, 00/50',
        to: '/docs/usage/sense#scan-for-radio-signals',
      },
      {
        title: 'Find a radio remote\'s frequency',
        text: 'Hold a radio remote close to the Flipper and press a button on the remote. Claude Code reads the frequency.',
        img: 'app-subghz-analyzer.png',
        alt: 'The Frequency Analyzer on the Flipper, waiting for a signal: 000.000 MHz',
        to: '/docs/usage/sense#find-a-radio-remotes-frequency',
      },
      {
        title: 'Identify an infrared remote',
        text: 'Point a remote at the Flipper and press one button. Claude Code reads the protocol and the command.',
        img: 'app-infrared-learn.png',
        alt: 'The Infrared app: Point the remote at IR port and push the button',
        to: '/docs/usage/sense#identify-an-infrared-remote',
      },
      {
        title: 'Identify a card or fob',
        text: 'Hold a card against the back of the Flipper. Claude Code tells you what kind of card it is.',
        img: 'app-rfid-read.png',
        alt: 'The 125 kHz RFID app reading: Reading 1/2, ASK, PSK, Don\'t move card',
        to: '/docs/usage/sense#identify-a-card-or-fob',
      },
      {
        title: 'Monitor radio signals',
        text: 'Claude Code listens with the Flipper for five minutes and lists the signals that it hears.',
        icon: 'radio',
        to: '/docs/usage/sense#monitor-radio-signals',
      },
      {
        title: 'MCP server',
        text: 'Setup adds the server to Claude Code and pi. For Cursor, Codex or any other AI agent, you add one server address.',
        icon: 'plug',
        to: '/docs/usage/mcp',
      },
    ],
  },
  {
    id: 'extras',
    title: 'Launch, infrared and NFC',
    lead: 'These three features are optional. Set up each feature before you use it.',
    to: '/docs/launch-infrared-nfc',
    items: [
      {
        title: 'Launch and schedule agents',
        text: 'Start a launch template (a saved agent, folder and prompt) from the Flipper, from the command line, or on a schedule.',
        icon: 'launch',
        to: '/docs/usage/launch-and-schedule',
      },
      {
        title: 'Infrared status light and TV remote',
        text: 'A lamp with an infrared remote shows the state of your agents. You can also answer questions with a TV remote.',
        img: 'settings-ir.png',
        alt: 'Settings, General on the Flipper with the IR remote row selected',
        to: '/docs/usage/infrared',
      },
      {
        title: 'NFC tags and badge',
        text: 'Tap a tag to start a launch template. You can also make the Flipper ask for your badge, an NFC tag, before it approves a risky command.',
        img: 'settings-nfc.png',
        alt: 'Settings, General on the Flipper with the NFC row selected: Read tags, home and Launch',
        to: '/docs/usage/nfc',
      },
    ],
  },
];

export const group = (id) => groups.find((g) => g.id === id);
