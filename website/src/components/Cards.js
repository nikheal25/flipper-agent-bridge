import React from 'react';
import Link from '@docusaurus/Link';
import useBaseUrl from '@docusaurus/useBaseUrl';
import {group} from '@site/src/data/features';

const paths = {
  apps: (
    <>
      <rect x="4" y="4" width="16" height="16" rx="3" />
      <rect x="28" y="4" width="16" height="16" rx="3" />
      <rect x="4" y="28" width="16" height="16" rx="3" />
      <path d="M36 28v16M28 36h16" />
    </>
  ),
  radio: (
    <>
      <circle cx="24" cy="26" r="3" />
      <path d="M24 29v15" />
      <path d="M15 35a13 13 0 0 1 0-18M33 17a13 13 0 0 1 0 18" />
      <path d="M8 41a22 22 0 0 1 0-30M40 11a22 22 0 0 1 0 30" />
    </>
  ),
  sd: (
    <>
      <path d="M12 4h17l9 9v31H12z" />
      <path d="M18 4v9M24 4v9M30 6v7" />
      <path d="M18 30h14M18 37h9" />
    </>
  ),
  bell: (
    <>
      <path d="M12 34V22a12 12 0 0 1 24 0v12l4 5H8z" />
      <path d="M20 43a4 4 0 0 0 8 0" />
      <path d="M24 6v4" />
    </>
  ),
  plug: (
    <>
      <path d="M17 4v11M31 4v11" />
      <path d="M11 15h26v7a13 13 0 0 1-26 0z" />
      <path d="M24 35v9" />
    </>
  ),
  launch: (
    <>
      <circle cx="24" cy="24" r="19" />
      <path d="M20 15l13 9-13 9z" />
    </>
  ),
  lamp: (
    <>
      <path d="M15 27a13 13 0 1 1 18 0c-2 2-3 4-3 7H18c0-3-1-5-3-7z" />
      <path d="M19 40h10M21 45h6" />
    </>
  ),
  mute: (
    <>
      <path d="M6 18h8l10-9v30l-10-9H6z" />
      <path d="M32 19l10 10M42 19L32 29" />
    </>
  ),
  terminal: (
    <>
      <rect x="4" y="8" width="40" height="32" rx="4" />
      <path d="M12 19l7 5-7 5M24 30h11" />
    </>
  ),
  computer: (
    <>
      <rect x="5" y="7" width="38" height="26" rx="3" />
      <path d="M17 42h14M24 33v9" />
    </>
  ),
  nfc: (
    <>
      <rect x="5" y="10" width="38" height="28" rx="4" />
      <path d="M18 31a10 10 0 0 0 0-14M24 34a15 15 0 0 0 0-20M30 37a20 20 0 0 0 0-26" />
    </>
  ),
};

function Icon({name}) {
  return (
    <svg viewBox="0 0 48 48" width="56" height="56" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {paths[name]}
    </svg>
  );
}

/** One feature: a real Flipper screen (or an icon), a title and one line. The whole card is a link. */
export function Card({title, href, img, alt, icon, children}) {
  const src = useBaseUrl(img ? `/img/${img.replace(/^\/?img\//, '')}` : '/');
  return (
    <Link className="fcard" to={href}>
      {img && (
        <div className="fcard__stage">
          <div className="flipperBezel">
            <img src={src} alt={alt || title} width="256" height="128" loading="lazy" />
          </div>
        </div>
      )}
      {!img && icon && (
        <div className="fcard__stage fcard__stage--icon">
          <Icon name={icon} />
        </div>
      )}
      <div className="fcard__body">
        <div className="fcard__title">{title}</div>
        <div className="fcard__text">{children}</div>
      </div>
    </Link>
  );
}

/** A grid of cards. */
export function Cards({children, className}) {
  return <div className={['fcards', className].filter(Boolean).join(' ')}>{children}</div>;
}

/** All the cards of one feature group from src/data/features.js. `home` leaves out the cards marked `home: false`. */
export function FeatureCards({group: id, home = false}) {
  const items = group(id).items.filter((f) => !home || f.home !== false);
  return (
    <Cards className={items.length === 3 ? 'fcards--features fcards--three' : 'fcards--features'}>
      {items.map((f) => (
        <Card key={f.title} title={f.title} href={f.to} img={f.img} alt={f.alt} icon={f.icon}>
          {f.text}
        </Card>
      ))}
    </Cards>
  );
}

/** Numbered steps: wrap an ordered list. */
export function Steps({children}) {
  return <div className="steps">{children}</div>;
}
