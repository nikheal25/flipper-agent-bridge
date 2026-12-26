import React from 'react';
import Link from '@docusaurus/Link';
import useBaseUrl from '@docusaurus/useBaseUrl';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';
import CodeBlock from '@theme/CodeBlock';
import {FeatureCards} from '@site/src/components/Cards';
import {Architecture} from '@site/src/components/Architecture';
import {groups} from '@site/src/data/features';
import styles from './index.module.css';

const repo = 'https://github.com/nikheal25/flipper-agent-bridge';

const install = `git clone ${repo}.git
cd flipper-agent-bridge
uv tool install .
flipper-bridge setup`;

const steps = [
  ['Your agent sends updates', 'Setup adds hooks to Claude Code and Cursor, and an extension to pi. They report each prompt, tool call and end of turn to the daemon.'],
  ['The daemon updates the Flipper', 'The daemon is a small background program on your computer. It keeps one row for each session and sends each change to the Flipper over Bluetooth.'],
  ['You answer', 'The Flipper buzzes and shows a permission prompt or a question. The daemon sends your answer to the agent. You can also answer a permission prompt in the terminal.'],
];

/** A drawing of the Flipper with a real capture of its screen. */
function Device() {
  return (
    <img
      className={styles.device}
      src={useBaseUrl('/img/flipper-hero.svg')}
      width="684"
      height="336"
      alt="A Flipper Zero. Its screen shows the home screen: Agents 6, and one row for each session, with its state and tool"
    />
  );
}

export default function Home() {
  return (
    <Layout
      title="Coding agents on a Flipper Zero"
      description="See your AI coding agents on a Flipper Zero over Bluetooth LE. Answer them with its buttons. Your agents can also use the Flipper.">
      <header className={styles.hero}>
        <div className={`container ${styles.heroGrid}`}>
          <div>
            <p className={styles.eyebrow}>Open source · MIT · official firmware</p>
            <Heading as="h1">
              Your coding agents, on a <span>Flipper Zero</span>
            </Heading>
            <p className={styles.tagline}>
              See every Claude Code, Cursor and pi session. Answer Claude Code permission prompts with a button. Let your agent use the
              Flipper's radios.
            </p>
            <div className={styles.buttons}>
              <Link className="button button--primary button--lg" to="/docs/usage/install">
                Install
              </Link>
              <Link className="button button--secondary button--lg" to="/docs/quickstart">
                Read the docs
              </Link>
              <Link className="button button--outline button--secondary button--lg" href={repo}>
                GitHub
              </Link>
            </div>
            <ul className={styles.works}>
              <li>Claude Code</li>
              <li>Cursor</li>
              <li>pi</li>
              <li>Any AI agent</li>
            </ul>
          </div>
          <Device />
        </div>
      </header>

      <main>
        <section className={styles.section}>
          <div className="container">
            <Heading as="h2" className={styles.sectionTitle}>
              What you can do
            </Heading>
            <p className={styles.lead}>All screen pictures come from a real Flipper. Select a card to read more.</p>

            {groups.map((g) => (
              <div key={g.id} className={styles.group}>
                <div className={styles.groupHead}>
                  <div>
                    <Heading as="h3">{g.title}</Heading>
                    <p>{g.lead}</p>
                  </div>
                  <Link className={styles.groupLink} to={g.to}>
                    All pages →
                  </Link>
                </div>
                <FeatureCards group={g.id} home />
              </div>
            ))}
          </div>
        </section>

        <section className={`${styles.section} ${styles.alt}`}>
          <div className="container">
            <Heading as="h2" className={styles.sectionTitle}>
              How it works
            </Heading>
            <p className={styles.lead}>
              The bridge has three parts: the hooks or the extension in your agents, the daemon on your computer and the app on the Flipper. The bridge sends your session
              data to the Flipper over Bluetooth. It sends nothing to the internet.
            </p>
            <Architecture />
            <ol className={styles.steps}>
              {steps.map(([title, body], i) => (
                <li key={title}>
                  <span>{i + 1}</span>
                  <div>
                    <b>{title}</b>
                    <p>{body}</p>
                  </div>
                </li>
              ))}
            </ol>
            <Link to="/docs/usage/how-it-works">How it works, in detail →</Link>
          </div>
        </section>

        <section className={styles.section}>
          <div className={`container ${styles.installGrid}`}>
            <div>
              <Heading as="h2" className={styles.sectionTitle}>
                Install
              </Heading>
              <p className={styles.lead}>
                Run four commands. <b>Setup</b> connects your agents and puts the app on the Flipper.
              </p>
              <ul className={styles.needs}>
                <li>A Flipper Zero with a microSD card, official firmware 1.5.x</li>
                <li>A computer with Bluetooth (tested on macOS)</li>
                <li>uv and git</li>
                <li>Claude Code, Cursor, pi or any other AI agent</li>
              </ul>
              <Link className="button button--primary button--lg" to="/docs/usage/install">
                Install
              </Link>
            </div>
            <div className={styles.code}>
              <CodeBlock language="sh">{install}</CodeBlock>
            </div>
          </div>
        </section>
      </main>
    </Layout>
  );
}
