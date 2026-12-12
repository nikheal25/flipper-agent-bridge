import React from 'react';
import useBaseUrl from '@docusaurus/useBaseUrl';

/** A real Flipper screenshot in a device frame, centred, with a caption under it. */
export function Screen({src, alt, caption}) {
  return (
    <figure className="flipperScreen">
      <div className="flipperBezel">
        <img src={useBaseUrl(src)} alt={alt || caption} width="256" height="128" />
      </div>
      {caption && <figcaption>{caption}</figcaption>}
    </figure>
  );
}

/** Two or more screenshots side by side. */
export function ScreenRow({children}) {
  return <div className="flipperScreenRow">{children}</div>;
}
