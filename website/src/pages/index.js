import React from 'react';
import Link from '@docusaurus/Link';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import useBaseUrl from '@docusaurus/useBaseUrl';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';
import styles from './index.module.css';

const needs = [
  'A Flipper Zero on official firmware 1.5.x, with a microSD card.',
  'A Mac with Bluetooth. macOS is tested. Linux and Windows are untested.',
  'uv. It installs Python 3.13 for you.',
  'Claude Code, Cursor, pi, or any MCP client.',
];

const screens = [
  {
    src: '/img/question.png',
    alt: 'A question on the Flipper: Deploy to prod? with the options Ship it, Hold and Rollback',
    name: 'Question',
    text: 'The Flipper buzzes. Up and Down pick an option, OK sends it, Back skips. The terminal can still answer.',
  },
  {
    src: '/img/tab-now.png',
    alt: 'The Feed tab: the running tool, the output token count, and the last calls',
    name: 'Feed',
    text: 'While the agent works: the tool it runs, the output tokens of the turn, and the last four calls.',
  },
  {
    src: '/img/settings-disconnect.png',
    alt: 'Settings, General page: the last row, Disconnect, is selected',
    name: 'Settings',
    text: 'Alerts, the NFC and infrared switches, and Disconnect, which turns the computer link off.',
  },
  {
    src: '/img/disconnect-confirm.png',
    alt: 'The Disconnect? screen: the link stays off until flipper-bridge connect, with Cancel and OK',
    name: 'Disconnect',
    text: 'OK turns the link off. Run flipper-bridge connect to turn it on again.',
  },
];

const features = [
  ['A row per session', 'Claude Code, Cursor, pi, and MCP clients share one screen. The Flipper keeps up to eight rows.'],
  ['Answer on the device', 'An agent question shows on the Flipper and you press a button. Permission prompts show there too, and Allow / Deny on the Flipper is an option you turn on. The terminal prompt always stays.'],
  ['Send a line back', 'The Queue tab sends one of your saved lines. The agent gets it when its turn ends.'],
  ['Files and Diff', 'Read the session folder and its git changes on the device. Both tabs are read-only.'],
  ['Launch and schedule', 'Start a saved agent session from the Flipper, from the command line, or on a schedule.'],
  ['An MCP server', 'The daemon serves 20 flipper_* tools at http://127.0.0.1:8420/mcp, and over stdio.'],
];

function Screen({src, alt, name, text}) {
  return (
    <figure className={styles.screen}>
      <div className={styles.bezel}>
        <img src={useBaseUrl(src)} alt={alt} width="256" height="128" loading="lazy" />
      </div>
      <figcaption>
        <strong>{name}</strong>
        <span>{text}</span>
      </figcaption>
    </figure>
  );
}

export default function Home() {
  const {siteConfig} = useDocusaurusContext();
  return (
    <Layout
      title="Coding agents on a Flipper Zero"
      description="Flipper Agent Bridge shows AI coding agent sessions on a Flipper Zero over Bluetooth LE. Answer their questions with the Flipper buttons.">
      <header className={styles.hero}>
        <div className={`container ${styles.heroGrid}`}>
          <div>
            <Heading as="h1">{siteConfig.title}</Heading>
            <p className={styles.tagline}>See your coding agents on a Flipper Zero. Answer them with its buttons.</p>
            <p className={styles.lead}>
              A small program on your computer holds one Bluetooth LE link to the Flipper. Each agent
              session is a row on the Flipper screen. You see what the agent does, you see its permission
              requests, and you send it a line when its turn ends. The Flipper runs its official firmware
              and one app from the SD card.
            </p>
            <div className={styles.needs}>
              <strong>You need</strong>
              <ul>
                {needs.map((need) => (
                  <li key={need}>{need}</li>
                ))}
              </ul>
            </div>
            <div className={styles.buttons}>
              <Link className="button button--primary button--lg" to="/docs/usage/getting-started">
                Get started
              </Link>
              <Link className={styles.quiet} to="/docs/intro">
                Read the introduction
              </Link>
            </div>
          </div>
          <figure className={styles.heroShot}>
            <div className={styles.bezel}>
              <img
                src={useBaseUrl('/img/home-list.png')}
                alt="The home list on the Flipper: four agent sessions, each with a state badge, the agent mark, the project and the current tool"
                width="256"
                height="128"
              />
            </div>
            <figcaption>The home list: one row per session, with its state and the tool it runs.</figcaption>
          </figure>
        </div>
      </header>

      <main>
        <section className={styles.block}>
          <div className="container">
            <Heading as="h2">What the Flipper shows</Heading>
            <p className={styles.sectionLead}>
              Pick a row and press OK to see its tabs: Feed, Stats, Subs, Queue, Files, Diff and Info.{' '}
              <Link to="/docs/usage/the-screen">Every screen, in detail</Link>.
            </p>
            <div className={styles.gallery}>
              {screens.map((screen) => (
                <Screen key={screen.name} {...screen} />
              ))}
            </div>
          </div>
        </section>

        <section className={styles.blockAlt}>
          <div className="container">
            <Heading as="h2">What you can do</Heading>
            <dl className={styles.features}>
              {features.map(([title, body]) => (
                <div key={title}>
                  <dt>{title}</dt>
                  <dd>{body}</dd>
                </div>
              ))}
            </dl>
            <p className={styles.next}>
              <Link to="/docs/usage/claude-code">Claude Code</Link>
              <Link to="/docs/usage/cursor">Cursor</Link>
              <Link to="/docs/usage/pi">pi</Link>
              <Link to="/docs/usage/mcp">Any MCP client</Link>
              <Link to="/docs/architecture/overview">How it is built</Link>
            </p>
          </div>
        </section>
      </main>
    </Layout>
  );
}
