import React from 'react';
import Link from '@docusaurus/Link';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import useBaseUrl from '@docusaurus/useBaseUrl';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';
import styles from './index.module.css';

const features = [
  ['One row per session', 'Claude Code, Cursor, pi and MCP clients share one screen.'],
  ['Approve on the device', 'Allow or Deny a permission with the buttons. The terminal prompt stays.'],
  ['Answer questions', 'Pick an option on the Flipper. Back skips.'],
  ['Reply with a saved line', 'The Queue tab sends one of your saved messages.'],
  ['Launch and schedule', 'Start an agent session from the Flipper, the command line or a schedule.'],
  ['20 MCP tools', 'The daemon serves them at http://127.0.0.1:8420/mcp.'],
];

export default function Home() {
  const {siteConfig} = useDocusaurusContext();
  return (
    <Layout
      title="Coding agents on a Flipper Zero"
      description="See your AI coding agents on a Flipper Zero over Bluetooth LE. Answer them with its buttons.">
      <header className={styles.hero}>
        <div className={`container ${styles.heroGrid}`}>
          <div>
            <Heading as="h1">{siteConfig.title}</Heading>
            <p className={styles.tagline}>See your coding agents on a Flipper Zero. Answer them with its buttons.</p>
            <div className={styles.buttons}>
              <Link className="button button--primary button--lg" to="/docs/usage/getting-started">
                Get started
              </Link>
              <Link className="button button--secondary button--lg" href="https://github.com/nikheal25/flipper-agent-bridge">
                GitHub
              </Link>
            </div>
          </div>
          <figure className={styles.heroShot}>
            <div className={styles.bezel}>
              <img
                src={useBaseUrl('/img/home-list.png')}
                alt="The session list on the Flipper: one Claude row and three Cursor rows, each with a state badge and the current tool"
                width="256"
                height="128"
              />
            </div>
          </figure>
        </div>
      </header>
      <main className={styles.blockAlt}>
        <div className="container">
          <dl className={styles.features}>
            {features.map(([title, body]) => (
              <div key={title}>
                <dt>{title}</dt>
                <dd>{body}</dd>
              </div>
            ))}
          </dl>
        </div>
      </main>
    </Layout>
  );
}
