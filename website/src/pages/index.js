import React from 'react';
import Link from '@docusaurus/Link';
import useBaseUrl from '@docusaurus/useBaseUrl';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';
import CodeBlock from '@theme/CodeBlock';
import Mermaid from '@theme/Mermaid';
import styles from './index.module.css';

const features = [
  ['👀', 'Watch every session', 'One row per agent session, with its state and the tool it runs.'],
  ['✅', 'Allow or deny', 'Claude Code permission questions show on the Flipper and in the terminal. Answer in either place.'],
  ['💬', 'Send a saved line', '"Run the tests" goes to the agent when its turn ends.'],
  ['📂', 'Read the session', 'Browse its folder and its git changes, read-only.'],
  ['🚀', 'Start a session', 'From the Flipper, the command line or a schedule.'],
  ['🔌', 'Any MCP agent', 'Claude Code, Cursor and pi out of the box. Any other agent through MCP.'],
];

const screens = [
  ['permission.png', 'A permission question', 'Allow Bash? with the command, and Allow or Deny'],
  ['tab-now.png', 'Feed: what runs now', 'The tool Bash, the output tokens and the last calls'],
  ['tab-stats.png', 'Stats: context and plan', 'Context, plan usage for 5 hours and the week, and reset times'],
  ['tab-queue.png', 'Queue: send a line', 'Continue, Review your changes, Run the tests and more'],
];

const diagram = `flowchart LR
  CC[Claude Code] -- hooks --> D
  CU[Cursor] -- hooks --> D
  PI[pi] -- extension --> D
  MC[Any MCP agent] -- MCP --> D
  D[Daemon on your Mac] <-- Bluetooth LE --> F[Agent Bridge app on the Flipper]`;

const install = `git clone https://github.com/nikheal25/flipper-agent-bridge.git
cd flipper-agent-bridge
uv tool install .
flipper-bridge setup`;

function Screen({file, title, alt}) {
  return (
    <figure className={styles.screen}>
      <div className={styles.bezel}>
        <img src={useBaseUrl(`/img/${file}`)} alt={alt} width="256" height="128" />
      </div>
      <figcaption>{title}</figcaption>
    </figure>
  );
}

export default function Home() {
  return (
    <Layout
      title="Coding agents on a Flipper Zero"
      description="See your AI coding agents on a Flipper Zero over Bluetooth LE. Answer them with its buttons.">
      <header className={styles.hero}>
        <div className={`container ${styles.heroGrid}`}>
          <div>
            <Heading as="h1">Flipper Agent Bridge</Heading>
            <p className={styles.tagline}>See your coding agents on a Flipper Zero. Answer them with its buttons.</p>
            <div className={styles.buttons}>
              <Link className="button button--primary button--lg" to="/docs/usage/getting-started">
                Install
              </Link>
              <Link className="button button--secondary button--lg" to="/docs/intro">
                Read the docs
              </Link>
              <Link className="button button--outline button--secondary button--lg" href="https://github.com/nikheal25/flipper-agent-bridge">
                GitHub
              </Link>
            </div>
            <p className={styles.works}>Works with <b>Claude Code</b>, <b>Cursor</b>, <b>pi</b> and any <b>MCP</b> agent.</p>
          </div>
          <div className={styles.heroShot}>
            <div className={styles.bezel}>
              <img
                src={useBaseUrl('/img/home-list.png')}
                alt="The home list on the Flipper: Agents 6, with a row per session, its state badge and the tool it runs"
                width="256"
                height="128"
              />
            </div>
          </div>
        </div>
      </header>

      <main>
        <section className={styles.section}>
          <div className="container">
            <Heading as="h2" className={styles.sectionTitle}>What you can do</Heading>
            <div className={styles.cards}>
              {features.map(([icon, title, body]) => (
                <div key={title} className={styles.card}>
                  <span className={styles.icon} aria-hidden="true">{icon}</span>
                  <Heading as="h3">{title}</Heading>
                  <p>{body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className={`${styles.section} ${styles.alt}`}>
          <div className="container">
            <Heading as="h2" className={styles.sectionTitle}>On the Flipper</Heading>
            <p className={styles.lead}>Real screens from real sessions.</p>
            <div className={styles.screens}>
              {screens.map(([file, title, alt]) => (
                <Screen key={file} file={file} title={title} alt={alt} />
              ))}
            </div>
          </div>
        </section>

        <section className={styles.section}>
          <div className="container">
            <Heading as="h2" className={styles.sectionTitle}>How it works</Heading>
            <p className={styles.lead}>
              A small daemon on your Mac holds the one Bluetooth link. Your agents talk to the daemon; the daemon talks
              to the app on the Flipper.
            </p>
            <div className={styles.diagram}>
              <Mermaid value={diagram} />
            </div>
            <Link to="/docs/usage/how-it-works">How it works, in detail →</Link>
          </div>
        </section>

        <section className={`${styles.section} ${styles.alt}`}>
          <div className="container">
            <Heading as="h2" className={styles.sectionTitle}>Install</Heading>
            <p className={styles.lead}>Four commands. <code>setup</code> connects your agents and puts the app on the Flipper.</p>
            <div className={styles.code}>
              <CodeBlock language="sh">{install}</CodeBlock>
            </div>
            <Link className="button button--primary button--lg" to="/docs/usage/getting-started">
              Install guide
            </Link>
          </div>
        </section>
      </main>
    </Layout>
  );
}
