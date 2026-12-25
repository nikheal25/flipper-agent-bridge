import React, {useEffect, useRef} from 'react';
import './figures/iso.css';
import './figures/howItWorks.css';
import {FIGURE_HTML, FIGURE_DATA} from './figures/howItWorks.generated';
import {startFigure} from './figures/howItWorksLive';

/**
 * The "How it works" figure: a computer, a Flipper and the one Bluetooth link.
 * The drawing is built by figures/how-it-works/build.mjs; this only shows it and starts its motion.
 */
export function Architecture() {
  const root = useRef(null);
  useEffect(() => startFigure(root.current, FIGURE_DATA), []);
  return <div ref={root} className="fab-fig iso" dangerouslySetInnerHTML={{__html: FIGURE_HTML}} />;
}

export default Architecture;
