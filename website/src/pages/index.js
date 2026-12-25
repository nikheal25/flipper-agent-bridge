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

/** A closed path through the points [x, y, radius], each corner rounded by its radius. */
function rounded(points) {
  return (
    points
      .map(([x, y, r], i) => {
        const [px, py] = points[(i + points.length - 1) % points.length];
        const [qx, qy] = points[(i + 1) % points.length];
        const a = Math.hypot(px - x, py - y);
        const b = Math.hypot(qx - x, qy - y);
        const from = [x + ((px - x) / a) * r, y + ((py - y) / a) * r];
        const to = [x + ((qx - x) / b) * r, y + ((qy - y) / b) * r];
        return `${i ? 'L' : 'M'}${from[0].toFixed(1)} ${from[1].toFixed(1)}Q${x} ${y} ${to[0].toFixed(1)} ${to[1].toFixed(1)}`;
      })
      .join('') + 'Z'
  );
}

// The Flipper from the front: a pointed left end, a round right end, and a lower lip along the bottom.
const SHELL = rounded([[98, 6, 18], [470, 6, 30], [470, 202, 30], [80, 202, 18], [8, 134, 12], [8, 100, 12]]);
const FACE = rounded([[98, 6, 18], [470, 6, 30], [470, 158, 0], [33.4, 158, 0], [8, 134, 12], [8, 100, 12]]);
const ARROWS = [0, 90, 180, 270];

/** A drawing of the Flipper with a real capture of its screen. */
function Device() {
  return (
    <svg
      className={styles.device}
      viewBox="0 0 478 208"
      role="img"
      aria-label="A Flipper Zero. Its screen shows the home screen: Agents 6, and one row for each session, with its state and tool">
      <defs>
        <linearGradient id="fz-face" x1="0" y1="0" x2="0.25" y2="1">
          <stop offset="0" className={styles.fzFaceA} />
          <stop offset="1" className={styles.fzFaceB} />
        </linearGradient>
        <linearGradient id="fz-lip" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" className={styles.fzLipA} />
          <stop offset="1" className={styles.fzLipB} />
        </linearGradient>
        <radialGradient id="fz-key" cx="0.36" cy="0.3" r="0.8">
          <stop offset="0" stopColor="#ffab47" />
          <stop offset="1" stopColor="#ee7800" />
        </radialGradient>
      </defs>
      <path className={styles.fzShell} d={SHELL} fill="url(#fz-lip)" />
      <path d={FACE} fill="url(#fz-face)" />
      <path className={styles.fzEdge} d="M33.4 158H470" />
      <rect className={styles.fzBezel} x="106" y="26" width="212" height="118" rx="14" />
      <rect x="119" y="39" width="186" height="93" rx="3" fill="#ff8c00" />
      <image href={useBaseUrl('/img/home-list.png')} x="119" y="39" width="186" height="93" style={{imageRendering: 'pixelated'}} />
      <g className={styles.fzKeys}>
        <circle cx="386" cy="82" r="53" fill="url(#fz-key)" />
        {ARROWS.map((turn) => (
          <path key={turn} d="M-8 -31L0 -43L8 -31Z" transform={`translate(386 82) rotate(${turn})`} />
        ))}
        <circle cx="386" cy="82" r="22" />
        <circle cx="386" cy="82" r="17" fill="url(#fz-key)" />
        <circle cx="443" cy="138" r="15" fill="url(#fz-key)" />
        <path d="M437 134h8a4.5 4.5 0 0 1 0 9h-7M437 134l4 -4M437 134l4 4" />
      </g>
      <circle className={styles.fzLed} cx="328" cy="148" r="3.2" />
      <text className={styles.fzName} x="252" y="188" textAnchor="middle">
        AGENT BRIDGE
      </text>
    </svg>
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
                <FeatureCards group={g.id} />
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
